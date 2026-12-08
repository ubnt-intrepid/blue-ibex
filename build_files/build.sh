#!/bin/bash

set -euo pipefail

### Build a blue-ibex profile
#
# The build context is mounted at /ctx. PROFILE selects which directory under
# profiles/ supplies the profile-specific packages and system files.

PROFILE="${PROFILE:-sway}"
readonly REPO_ROOT="/ctx"
readonly COMMON_PACKAGES="${REPO_ROOT}/build_files/packages-common.txt"
readonly REMOVE_PACKAGES="${REPO_ROOT}/build_files/packages-remove.txt"
readonly PROFILE_DIR="${REPO_ROOT}/profiles/${PROFILE}"

if [[ ! -d "${PROFILE_DIR}" ]]; then
    echo "Unknown profile '${PROFILE}'. Available profiles:" >&2
    find "${REPO_ROOT}/profiles" -mindepth 1 -maxdepth 1 -type d -printf '  %f\n' >&2
    exit 1
fi

# Install every non-comment line in a package list as one dnf5 transaction.
install_packages_from() {
    local file="$1"
    local packages=()
    local preinstalled=()
    local line
    local pkg

    if [[ ! -f "${file}" ]]; then
        echo "Package list not found: ${file}" >&2
        exit 1
    fi

    while IFS= read -r line || [[ -n "${line}" ]]; do
        # Strip comments and surrounding whitespace.
        line="${line%%#*}"
        line="${line#"${line%%[![:space:]]*}"}"
        line="${line%"${line##*[![:space:]]}"}"
        [[ -z "${line}" ]] && continue
        packages+=("${line}")
    done < "${file}"

    if (( ${#packages[@]} > 0 )); then
        # Remember which listed packages the base image already ships:
        # installing those is a no-op that keeps their original install
        # reason (typically "dependency" or "weak dependency").
        for pkg in "${packages[@]}"; do
            rpm -q --quiet "${pkg}" && preinstalled+=("${pkg}")
        done

        dnf5 install -y "${packages[@]}"

        # Pin the pre-existing ones as user-installed. Without this,
        # dependency cleanup during the removal step below could sweep a
        # recipe package that the base image happened to ship as a
        # dependency of something we remove (e.g. fzf, a weak dependency
        # of `just`). User-installed packages are never auto-removed.
        for pkg in "${preinstalled[@]}"; do
            dnf5 mark -y user "${pkg}" >/dev/null 2>&1 \
                || echo "Note: ${pkg} already user-installed or not markable"
        done
    fi
}

# Remove every non-comment line in a package list that is actually
# installed, as one dnf5 transaction. Names the base image no longer ships
# are skipped so an upstream change cannot fail the build.
remove_packages_from() {
    local file="$1"
    local candidates=()
    local packages=()
    local line
    local pkg

    if [[ ! -f "${file}" ]]; then
        echo "Package list not found: ${file}; skipping removals" >&2
        return 0
    fi

    while IFS= read -r line || [[ -n "${line}" ]]; do
        # Strip comments and surrounding whitespace.
        line="${line%%#*}"
        line="${line#"${line%%[![:space:]]*}"}"
        line="${line%"${line##*[![:space:]]}"}"
        [[ -z "${line}" ]] && continue
        candidates+=("${line}")
    done < "${file}"

    # Only pass names that are currently installed.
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

echo "Building profile: ${PROFILE}"

install_packages_from "${COMMON_PACKAGES}"
install_packages_from "${PROFILE_DIR}/packages.txt"

# Trim base-image packages we do not use (see packages-remove.txt). This
# runs after the installs so the removal transaction matches the verified
# end state (base image plus this recipe's packages).
remove_packages_from "${REMOVE_PACKAGES}"

# Vendor the Moralerspace Argon HW font (SIL OFL 1.1) into /usr/share/fonts.
# The Sway shell references it (sway, waybar, rofi, dunst, swaynag, foot);
# no Fedora package ships Moralerspace. The upstream release zip bundles
# all five families (~102 MB), so only the Argon HW weights the shell uses
# are kept. Both downloads are pinned with sha256 so an upstream change
# breaks the build loudly instead of shipping an unverified binary.
# curl and unzip are pinned in packages-common.txt for the same reason.
# No fontconfig cache is baked: the /var/cache build mount discards it,
# and fontconfig rebuilds the per-user cache on first use.
install_moralerspace_font() {
    local version="2.0.0"
    local zip_url="https://github.com/yuru7/moralerspace/releases/download/v${version}/MoralerspaceHW_v${version}.zip"
    local zip_sha256="500a7774297c829265ebd472b6d8c1159cfb3e9daa4ca0570170af541b991b7d"
    local license_url="https://raw.githubusercontent.com/yuru7/moralerspace/main/LICENSE"
    local license_sha256="9d23767271951afeaddbe5de4dec5d1cb60456c06f45e4d04fbb9ab517d79e30"
    local tmpdir
    tmpdir="$(mktemp -d)"

    curl -fsSL --retry 3 -o "${tmpdir}/moralerspace.zip" "${zip_url}"
    echo "${zip_sha256}  ${tmpdir}/moralerspace.zip" | sha256sum -c -

    curl -fsSL --retry 3 -o "${tmpdir}/LICENSE" "${license_url}"
    echo "${license_sha256}  ${tmpdir}/LICENSE" | sha256sum -c -

    unzip -j -o "${tmpdir}/moralerspace.zip" \
        "MoralerspaceHW_v${version}/MoralerspaceArgonHW-*.ttf" \
        -d "${tmpdir}/fonts"
    install -Dm644 -t /usr/share/fonts/moralerspace-argon-hw "${tmpdir}/fonts"/*.ttf
    install -Dm644 "${tmpdir}/LICENSE" \
        /usr/share/fonts/moralerspace-argon-hw/LICENSE

    rm -rf "${tmpdir}"
}

install_moralerspace_font

# Copy common files first, then the profile overlay so profile-specific files
# win over both package defaults and the common system_files tree.
cp -avf "${REPO_ROOT}/system_files"/. /
if [[ -d "${PROFILE_DIR}/system_files" ]]; then
    cp -avf "${PROFILE_DIR}/system_files"/. /
fi

# Compile the system dconf database from /etc/dconf/db/local.d. The dconf
# RPM ships /etc/dconf/profile/user with system-db:local, so gsettings on
# the host and the xdg-desktop-portal-gtk settings backend (Flatpak apps)
# read the compiled result at runtime.
dconf update

# Ship the cosign public key next to the signature enforcement policy in
# system_files/etc/containers/policy.json. The Containerfile guarantees the
# key is part of the build context; without it the image would carry a
# policy that rejects every future upgrade, so fail loudly, not silently.
if [[ ! -f "${REPO_ROOT}/cosign.pub" ]]; then
    echo "cosign.pub is missing from the build context; refusing to build" \
         "an image whose policy requires signature verification." >&2
    exit 1
fi
install -Dm644 "${REPO_ROOT}/cosign.pub" /etc/pki/containers/blue-ibex.pub

# GRUB/BLS builds the boot menu title from PRETTY_NAME in os-release. The base
# image ships Fedora's generic branding (for example, "Fedora Linux 45...
# (Forty Five)"), so replace it with the image and profile name. Keep
# ID=fedora: changing it affects dnf and GRUB's EFI directory.
rebrand_os_release() {
    local image_name="blue-ibex"
    local profile_display="${PROFILE^}"
    local os_version

    os_version="$(. /usr/lib/os-release && printf '%s' "${OSTREE_VERSION:-${VERSION_ID:-}}")"
    if [[ -z "${os_version}" ]]; then
        echo "Could not determine OS version from /usr/lib/os-release" >&2
        exit 1
    fi

    sed -i \
        -e "s|^NAME=.*|NAME=\"${image_name}\"|" \
        -e "s|^VERSION=.*|VERSION=\"${os_version} (${profile_display})\"|" \
        -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"${image_name} ${os_version} (${profile_display})\"|" \
        -e "s|^VARIANT=.*|VARIANT=\"${profile_display}\"|" \
        -e "s|^VARIANT_ID=.*|VARIANT_ID=\"${PROFILE}\"|" \
        -e "s|^IMAGE_ID=.*|IMAGE_ID=\"${image_name}\"|" \
        -e "s|^IMAGE_VERSION=.*|IMAGE_VERSION=\"${os_version}\"|" \
        /usr/lib/os-release

    # Some of these keys do not exist in Fedora's generic os-release.
    grep -q '^VARIANT=' /usr/lib/os-release || \
        printf 'VARIANT="%s"\n' "${profile_display}" >> /usr/lib/os-release
    grep -q '^VARIANT_ID=' /usr/lib/os-release || \
        printf 'VARIANT_ID="%s"\n' "${PROFILE}" >> /usr/lib/os-release
    grep -q '^IMAGE_ID=' /usr/lib/os-release || \
        printf 'IMAGE_ID="%s"\n' "${image_name}" >> /usr/lib/os-release
    grep -q '^IMAGE_VERSION=' /usr/lib/os-release || \
        printf 'IMAGE_VERSION="%s"\n' "${os_version}" >> /usr/lib/os-release

    # /etc/system-release is a symlink to this file. Keep the legacy release
    # file in sync so tools that still read it do not report Fedora's codename.
    printf '%s release %s (%s)\n' \
        "${image_name}" "${os_version%%.*}" "${profile_display}" \
        > /usr/lib/fedora-release
}

rebrand_os_release

# Boot into the graphical session; the profile's greetd configuration decides
# which session command is launched.
systemctl enable greetd.service
systemctl set-default graphical.target
