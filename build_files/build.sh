#!/bin/bash

set -euo pipefail

### Build the blue-ibex image
#
# Phase runner over features/. The build context is mounted at /ctx and
# every directory under /ctx/features/ is one feature: its package
# lists, files tree, service actions and (rarely) a build step. The
# phases below run in a fixed order, and each consumes every feature
# before the next phase starts, so features are order-independent by
# construction — no feature may depend on another feature's position:
#
#   1 install          all features' packages.txt, one dnf5 transaction
#   2 remove           all features' packages-remove.txt, one transaction
#   3 feature scripts  features/*/build.sh
#   4 files            features/*/files trees, conflict-checked
#   5 dconf update     compile the system dconf database
#   6 fontconfig bake  regenerate the caches (last step touching fonts)
#   7 initramfs        regeneration + content assertions
#   8 signing key      cosign.pub check + install
#   9 os-release       rebrand
#  10 services         all features' services.txt
#
# The ordering contracts that span features live here, not in them:
# removals run after installs so the removal transaction matches the
# verified end state (base plus this recipe's packages); the files phase
# precedes dconf update (it compiles what theming ships), precedes the
# initramfs regeneration (dracut must see plymouthd.defaults and the
# post-removal package set) and precedes the fontconfig bake (the bake
# must be the last step that touches fonts, and it runs after every
# feature's files tree — no feature ships font files today, and the
# phase order keeps a future one that does on the safe side of the
# bake).
#
# Image-level work with no feature owner — the initramfs regeneration
# and its assertions, the os-release rebrand, the signing-key install,
# the fontconfig bake — stays in this runner because it is a contract
# spanning features; host-base/ owns boot inputs and build_files/signing/
# owns distribution trust policy and documentation.
# for the parts that have content.
#
# The last build step, `bootc container lint`, is a separate RUN in the
# Containerfile and runs after this script.

readonly REPO_ROOT="/ctx"
readonly FEATURES_DIR="${REPO_ROOT}/features"

# Feature directories, alphabetically. No phase may depend on this
# order; it exists so build logs are stable.
feature_dirs() {
    local feature
    for feature in "${FEATURES_DIR}"/*/; do
        [[ -d "${feature}" ]] || continue
        printf '%s\n' "${feature%/}"
    done
}

# Strip comments and surrounding whitespace from one line of a feature
# input file. Empty results are skipped by the callers.
strip_line() {
    local line="$1"
    line="${line%%#*}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    printf '%s' "${line}"
}

# Collect a package list across every feature: each
# features/*/<name> file (packages.txt or packages-remove.txt)
# contributes its non-comment lines. The result is sorted: the dnf5
# transaction's input must be a pure function of the package SET, so
# feature order, feature names and list ordering inside a feature
# cannot influence the image (dnf5's transaction order — and with it
# sysusers UID allocation — is sensitive to the argument sequence).
# Duplicates are dropped with a note — a package pinned by two
# features is legal, but worth seeing in the log.
collect_packages() {
    local name="$1"
    local feature file line pkg
    local -A seen=()

    for feature in $(feature_dirs); do
        file="${feature}/${name}"
        [[ -f "${file}" ]] || continue
        while IFS= read -r line || [[ -n "${line}" ]]; do
            pkg="$(strip_line "${line}")"
            [[ -z "${pkg}" ]] && continue
            if [[ -n "${seen["${pkg}"]+x}" ]]; then
                echo "Note: ${pkg} is listed more than once; keeping one listing." >&2
                continue
            fi
            seen["${pkg}"]=1
            printf '%s\n' "${pkg}"
        done < "${file}"
    done | LC_ALL=C sort -u
}

# Install every collected package as one dnf5 transaction. Remember
# which listed packages the base image already ships: installing those
# is a no-op that keeps their original install reason (typically
# "dependency" or "weak dependency"), and pinning them as user-installed
# keeps the removal transaction's dependency cleanup from sweeping a
# recipe package the base happened to ship as a dependency (in the
# retired uBlue base, fzf was such a case: a weak dependency of `just`).
# User-installed packages are never auto-removed.
install_packages() {
    local packages=()
    local preinstalled=()
    local pkg

    mapfile -t packages < <(collect_packages "packages.txt")

    if (( ${#packages[@]} == 0 )); then
        return 0
    fi

    for pkg in "${packages[@]}"; do
        rpm -q --quiet "${pkg}" && preinstalled+=("${pkg}")
    done

    dnf5 install -y "${packages[@]}"

    for pkg in "${preinstalled[@]}"; do
        dnf5 mark -y user "${pkg}" >/dev/null 2>&1 \
            || echo "Note: ${pkg} already user-installed or not markable"
    done
}

# Remove every collected removal candidate as one dnf5 transaction.
# Names the base image no longer ships are skipped, not fatal, so an
# upstream change cannot fail the build. This runs after the installs so
# the removal transaction matches the verified end state (base image
# plus this recipe's packages).
remove_packages() {
    local candidates=()
    local packages=()
    local pkg

    mapfile -t candidates < <(collect_packages "packages-remove.txt")

    for pkg in "${candidates[@]}"; do
        if rpm -q --quiet "${pkg}"; then
            packages+=("${pkg}")
        else
            echo "Skipping ${pkg}: not installed"
        fi
    done

    if (( ${#packages[@]} > 0 )); then
        dnf5 remove -y "${packages[@]}"
    fi
}

# Feature-specific build steps. A feature ships build.sh only when it
# needs work beyond packages, files and services (desktop/ font vendoring is
# the one today). They run after the package transactions and before the
# files phase, with FEATURE_DIR pointing at the feature's directory in
# the build context.
run_feature_scripts() {
    local feature script

    for feature in $(feature_dirs); do
        script="${feature}/build.sh"
        [[ -f "${script}" ]] || continue
        echo "[feature: $(basename "${feature}")] build.sh"
        FEATURE_DIR="${feature}" bash "${script}"
    done
}

# Copy every feature's files tree over the package defaults, in feature
# order. Packages are installed first, so our files always win.
#
# The pre-pass turns the multi-tree layout's new failure mode into a
# build failure: two features shipping the same path is only legal when
# the content is byte-identical (logged, copied once), never a silent
# shadow. Only regular files and directories may ship — a symlink or
# device would dodge the content check.
copy_feature_files() {
    local feature src rel file odd
    local -A source=()
    local -A owner=()

    for feature in $(feature_dirs); do
        src="${feature}/files"
        [[ -d "${src}" ]] || continue

        odd="$(find "${src}" \( ! -type f ! -type d \) -print -quit)"
        if [[ -n "${odd}" ]]; then
            echo "Refusing to ship non-regular file: ${odd}" >&2
            exit 1
        fi

        while IFS= read -r -d '' file; do
            rel="${file#"${src}/"}"
            if [[ -n "${owner["${rel}"]+x}" ]]; then
                if cmp -s "${file}" "${source["${rel}"]}"; then
                    echo "Note: ${rel} ships identically from ${owner["${rel}"]} and $(basename "${feature}"); copying once." >&2
                else
                    echo "${rel} is shipped by both ${owner["${rel}"]} and $(basename "${feature}") with different content;" >&2
                    echo "refusing to shadow silently; give the file a single owner." >&2
                    exit 1
                fi
            else
                owner["${rel}"]="$(basename "${feature}")"
                source["${rel}"]="${file}"
            fi
        done < <(find "${src}" -type f -print0)
    done

    for feature in $(feature_dirs); do
        src="${feature}/files"
        [[ -d "${src}" ]] || continue
        echo "[feature: $(basename "${feature}")] copying files"
        cp -avf "${src}"/. /
    done
}

# Apply every feature's service actions. One action per line, # comments
# ignored:
#   enable|disable|global-enable|global-disable <unit>
#   set-default <target>
# `global-*` maps to `systemctl --global` (the user-manager
# counterpart, which links units into every user's default.target).
# The same offline mechanism as the base image's own preset handling;
# features own the lines, the runner owns the invocation.
apply_services() {
    local feature file line action unit

    for feature in $(feature_dirs); do
        file="${feature}/services.txt"
        [[ -f "${file}" ]] || continue
        while IFS= read -r line || [[ -n "${line}" ]]; do
            line="$(strip_line "${line}")"
            [[ -z "${line}" ]] && continue
            read -r action unit <<<"${line}"
            if [[ -z "${unit}" ]]; then
                echo "Malformed line in ${file}: '${line}' (expected '<action> <unit>')" >&2
                exit 1
            fi
            echo "[feature: $(basename "${feature}")] systemctl ${action} ${unit}"
            case "${action}" in
                enable)         systemctl enable "${unit}" ;;
                disable)        systemctl disable "${unit}" ;;
                global-enable)  systemctl --global enable "${unit}" ;;
                global-disable) systemctl --global disable "${unit}" ;;
                set-default)    systemctl set-default "${unit}" ;;
                *)
                    echo "Unknown action '${action}' in ${file}: expected enable, disable, global-enable, global-disable or set-default." >&2
                    exit 1
                    ;;
            esac
        done < "${file}"
    done
}

echo "Building blue-ibex"

if [[ ! -d "${FEATURES_DIR}" ]] || [[ -z "$(feature_dirs)" ]]; then
    echo "No features found under ${FEATURES_DIR}; refusing to build an empty image." >&2
    exit 1
fi

install_packages
remove_packages
run_feature_scripts
copy_feature_files

# Distribution and signature policy is image infrastructure, not a feature:
# it is owned by the build/distribution pipeline and copied independently of
# the feature runner. This keeps rechunking, signing and host trust policy
# together as release contracts instead of treating signing as an image
# application concern.
if [[ -d "${REPO_ROOT}/build_files/signing/files" ]]; then
    cp -avf "${REPO_ROOT}/build_files/signing/files"/. /
fi

# Compile the system dconf database from /etc/dconf/db/local.d. The dconf
# RPM ships /etc/dconf/profile/user with system-db:local, so gsettings on
# the host and the xdg-desktop-portal-gtk settings backend (Flatpak apps)
# read the compiled result at runtime.
dconf update

# Bake fontconfig caches that stay valid once the image is deployed.
#
# fontconfig decides whether a directory's cache is fresh by comparing the
# mtime recorded inside the cache with the directory's mtime on disk. A
# bootc/ostree deployment checks /usr out with every mtime normalized to 0,
# while the container build leaves directories created by this script at
# the build timestamp. The dnf transactions regenerate the caches under
# /usr/lib/fontconfig/cache (the first <cachedir> in /etc/fonts/fonts.conf;
# it lives in /usr, ships with the image and is not discarded by the
# /var/cache build mount) — but only up to the state of that moment, so a
# font directory vendored afterwards is missing from them. On the deployed
# host the shipped caches still validate (both sides read mtime 0),
# fontconfig never rescans /usr/share/fonts, and any directory added after
# the last dnf transaction is invisible to every user; applications then
# silently fall back to other fonts. Exactly this hid the Moralerspace
# font from foot, waybar and rofi for freshly created users, while homes
# with a user-installed copy under ~/.local/share/fonts masked the
# breakage.
#
# Resetting the font directories to the epoch mtime the checkout will use
# and regenerating the caches afterwards ships caches that both list the
# new directory and validate on the host. This must stay the last step
# that touches fonts: package installs, removals, vendored files and
# every feature's files tree all happen above. Baking the caches also
# removes the first-login penalty of every user rebuilding a private
# cache: the shipped caches are trusted as-is, so a fresh session does
# not scan the font tree at all.
bake_fontconfig_caches() {
    find /usr/share/fonts -type d -exec touch -d @0 {} +
    fc-cache -f
}

bake_fontconfig_caches

# Regenerate the initramfs on top of this image's own package set.
#
# The fedora-bootc base bakes an initramfs during its own compose and
# ships it as /usr/lib/modules/<kver>/initramfs.img. That image reflects
# the base's package set, not ours: it carries the clevis stack (the base
# ships clevis for server/cloud automated unlocking) even though
# host-base removes it from the root filesystem, and it cannot carry
# plymouth (the base installs no plymouth), so `rhgb` on the kernel
# command line only brought the splash up after switch_root — the whole
# initrd phase ran on the raw console. Regenerating here closes both gaps
# and, more importantly, makes the boot-critical content deliberate: this
# host unlocks its LUKS root with a systemd TPM2 token, which needs
# systemd-cryptsetup, the libcryptsetup TPM2 token plugin and tpm2-tss
# inside the initramfs — until now present only because the base's dracut
# configuration happened to request them.
#
# Module selection stays with the base's own dracut configuration in
# /usr/lib/dracut/dracut.conf.d/*-bootc-*.conf (hostonly=no; add_dracutmodules
# for ostree, bootc, crypt, lvm, fips and tpm2-tss), and the flags below
# mirror the arguments the base itself recorded into its shipped initramfs
# (--reproducible --no-hostonly --add ostree), so this step keeps working
# even if those conf files change shape. Three deltas are ours and
# intended: plymouth rides along automatically (it is installed in the
# root filesystem, so the splash covers the initrd phase too) but renders
# through simpledrm — host-base's plymouthd.defaults
# (features/host-base/files/usr/share/plymouth/plymouthd.defaults) sets
# UseSimpledrm=1, which flips dracut's 45plymouth dependency from the drm
# module to simpledrm; without it the generic drm module would ship every
# KMS driver and ~140 MB of GPU firmware (three quarters of it NVIDIA GSP
# firmware for nouveau) for no visual gain on this host, since native
# amdgpu KMS takes over in the real root anyway. At runtime plymouthd also
# renders the LUKS prompt on simpledrm — safe here because the TPM2 token
# unlocks unattended and the prompt only appears as a fallback (the
# plymouth package's default is to avoid simpledrm whenever a prompt may
# appear). The files phase above must therefore precede this step.
# Network-root support is absent because host-base removes dracut-network
# before this phase (local NVMe root only). 50-bootc-clevis.conf goes the
# same way: it requests the clevis dracut modules whose packages this
# image removes.
rm -f /usr/lib/dracut/dracut.conf.d/50-bootc-clevis.conf

kernel_version="$(rpm -q --queryformat '%{version}-%{release}.%{arch}' kernel-core)"
if [[ "$(rpm -q kernel-core | wc -l)" -ne 1 ]]; then
    echo "Expected exactly one installed kernel-core; refusing to pick one blindly." >&2
    exit 1
fi
# DRACUT_NO_XATTR=1 skips setting security.selinux xattrs, which fails in
# container builds (dracut-ng#1561). The base's conf exports it too; this
# is insurance for a base that stops doing so.
export DRACUT_NO_XATTR=1

# The ostree container layout makes /root a symlink to var/roothome.
# dracut's create_directories sees that and tries to install the symlink,
# and with the fips module active (the base's conf requests it) every
# dracut-install call runs in --fips mode, which cannot install a symlink
# pointing at a directory: the initramfs then ships without the /root
# directory entry and every build log carries a confusing non-fatal
# "FAILED" error line. Swap the symlink for a real directory around the
# dracut run and restore the layout afterwards; the assert below pins
# the directory entry this produces. If dracut fails, set -e aborts the
# layer and no half-swapped state is ever committed.
mv /root /root.blue-ibex-dracut-swap
mkdir -m 0700 /root
dracut --reproducible --no-hostonly --add ostree \
    --kver "${kernel_version}" \
    -f "/usr/lib/modules/${kernel_version}/initramfs.img"
rmdir /root
mv /root.blue-ibex-dracut-swap /root
chmod 0644 "/usr/lib/modules/${kernel_version}/initramfs.img"

# Assert the regenerated initramfs carries what booting this host needs.
# These checks turn implicit base-image assumptions into a build
# contract: a base that trims its dracut configuration, or a package
# rename that drops a piece, fails the build here instead of the machine
# quietly losing unattended unlock (or the splash) on the next deploy.
assert_initramfs_content() {
    local img="/usr/lib/modules/${kernel_version}/initramfs.img"
    local listing modules module file

    listing="$(lsinitrd "${img}")"
    # modules.txt inside the image: the included dracut modules, one per
    # line.
    modules="$(lsinitrd "${img}" usr/lib/dracut/modules.txt)"

    # The LUKS unlock stack (crypt + systemd-cryptsetup + tpm2-tss for the
    # token), the bootc/ostree boot flow, the root filesystem, and the
    # splash that keeps the initrd phase off the raw console — rendered by
    # plymouth on the kernel's built-in simpledrm framebuffer (see
    # plymouthd.defaults in host-base's files).
    local required_modules=(
        crypt
        systemd-cryptsetup
        tpm2-tss
        ostree
        bootc
        btrfs
        plymouth
        simpledrm
    )
    for module in "${required_modules[@]}"; do
        grep -qx "${module}" <<<"${modules}" || {
            echo "initramfs is missing dracut module '${module}'" >&2
            exit 1
        }
    done

    # The unlock tool itself, the TPM2 token plugin that keeps the unlock
    # unattended, and the splash daemon.
    local required_files=(
        usr/bin/systemd-cryptsetup
        usr/lib64/cryptsetup/libcryptsetup-token-systemd-tpm2.so
        usr/bin/plymouthd
    )
    for file in "${required_files[@]}"; do
        grep -qE " ${file}\$" <<<"${listing}" || {
            echo "initramfs is missing '${file}'" >&2
            exit 1
        }
    done

    # The root-level skeleton dracut lays down. root is here because the
    # ostree /root symlink needs the swap above; sysroot guards the same
    # create_directories pass.
    local required_dirs=(root sysroot)
    for dir in "${required_dirs[@]}"; do
        grep -qE "^d.* ${dir}\$" <<<"${listing}" || {
            echo "initramfs is missing the '${dir}' directory entry" >&2
            exit 1
        }
    done

    # And clevis must not ride along: host-base removes its packages from
    # this image, so the initramfs and the root filesystem should agree on
    # its absence.
    if grep -qi clevis <<<"${listing}"; then
        echo "initramfs unexpectedly contains clevis; it must track the root filesystem (removed)" >&2
        exit 1
    fi

    # The GPU driver stack must stay out too: plymouth renders on the
    # built-in simpledrm framebuffer (plymouthd.defaults, UseSimpledrm=1),
    # so any KMS driver or GPU firmware riding along means the override
    # stopped reaching dracut and the generic drm module is back — fail
    # loudly instead of shipping a ~140 MB regression.
    if grep -qE 'usr/lib/firmware/(nvidia|amdgpu)/|drivers/gpu/drm/(amd|nouveau|i915|xe)/' <<<"${listing}"; then
        echo "initramfs unexpectedly contains GPU drivers or firmware; the UseSimpledrm=1 override in plymouthd.defaults must have stopped reaching dracut" >&2
        exit 1
    fi
}

assert_initramfs_content

# Ship the cosign public key next to the signature enforcement policy in
# build_files/signing/files/etc/containers/policy.json.
# The Containerfile guarantees the key is part of the build context;
# without it the image would carry a policy that rejects every future
# upgrade, so fail loudly, not silently.
if [[ ! -f "${REPO_ROOT}/cosign.pub" ]]; then
    echo "cosign.pub is missing from the build context; refusing to build" \
         "an image whose policy requires signature verification." >&2
    exit 1
fi
install -Dm644 "${REPO_ROOT}/cosign.pub" /etc/pki/containers/blue-ibex.pub

# GRUB/BLS builds the boot menu title from PRETTY_NAME in os-release. The base
# image ships Fedora's generic branding (for example, "Fedora Linux 45...
# (Forty Five)"), so replace it with the image name. The window manager is a
# login-time choice, so no variant/profile suffix is claimed. Keep ID=fedora:
# changing it affects dnf and GRUB's EFI directory.
#
# The version string: CI passes the base image's version label (e.g.
# "45.20261217.0") as BASE_VERSION, because fedora-bootc's os-release has no
# OSTREE_VERSION — only VERSION_ID. Local builds without the build arg fall
# back to OSTREE_VERSION (the old ostree bases carried it) and then to
# VERSION_ID, so the menu title degrades to "blue-ibex 45" instead of
# failing the build.
rebrand_os_release() {
    local image_name="blue-ibex"
    local os_version

    os_version="${BASE_VERSION:-}"
    if [[ -z "${os_version}" ]]; then
        os_version="$(. /usr/lib/os-release && printf '%s' "${OSTREE_VERSION:-${VERSION_ID:-}}")"
    fi
    if [[ -z "${os_version}" ]]; then
        echo "Could not determine OS version (BASE_VERSION unset and os-release carries none)" >&2
        exit 1
    fi

    sed -i \
        -e "s|^NAME=.*|NAME=\"${image_name}\"|" \
        -e "s|^VERSION=.*|VERSION=\"${os_version}\"|" \
        -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"${image_name} ${os_version}\"|" \
        -e "s|^IMAGE_ID=.*|IMAGE_ID=\"${image_name}\"|" \
        -e "s|^IMAGE_VERSION=.*|IMAGE_VERSION=\"${os_version}\"|" \
        -e "/^VARIANT=/d" \
        -e "/^VARIANT_ID=/d" \
        /usr/lib/os-release

    # Some of these keys do not exist in Fedora's generic os-release.
    grep -q '^IMAGE_ID=' /usr/lib/os-release || \
        printf 'IMAGE_ID="%s"\n' "${image_name}" >> /usr/lib/os-release
    grep -q '^IMAGE_VERSION=' /usr/lib/os-release || \
        printf 'IMAGE_VERSION="%s"\n' "${os_version}" >> /usr/lib/os-release

    # /etc/system-release is a symlink to this file. Keep the legacy release
    # file in sync so tools that still read it do not report Fedora's codename.
    printf '%s release %s\n' \
        "${image_name}" "${os_version%%.*}" \
        > /usr/lib/fedora-release
}

rebrand_os_release

apply_services
