#!/bin/bash

set -euo pipefail

### Build a blue-ibex profile
#
# The build context is mounted at /ctx. PROFILE selects which directory under
# profiles/ supplies the profile-specific packages and system files.

PROFILE="${PROFILE:-sway}"
readonly REPO_ROOT="/ctx"
readonly COMMON_PACKAGES="${REPO_ROOT}/build_files/packages-common.txt"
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
    local line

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
        dnf5 install -y "${packages[@]}"
    fi
}

# Extract every archive named in a source package list over /. The archives
# are built by packaging/<name>/build.sh and staged under artifacts/<name>/ by
# the workflow, with paths relative to /.
install_archives_from() {
    local file="$1"
    local name
    local archives

    # Not every profile has packages built from source.
    if [[ ! -f "${file}" ]]; then
        return 0
    fi

    while IFS= read -r name || [[ -n "${name}" ]]; do
        # Strip comments and surrounding whitespace.
        name="${name%%#*}"
        name="${name#"${name%%[![:space:]]*}"}"
        name="${name%"${name##*[![:space:]]}"}"
        [[ -z "${name}" ]] && continue

        # The glob must stay unquoted for it to expand; the -f check below
        # catches a non-matching pattern, which then stays literal.
        archives=("${REPO_ROOT}/artifacts/${name}/"${name}-*.tar.gz)
        if [[ ! -f "${archives[0]}" ]]; then
            echo "No archive for source package '${name}' in artifacts/${name}/." >&2
            echo "Build it by running packaging/${name}/build.sh inside a Fedora" >&2
            echo "container (the exact command is in .github/workflows/build.yml" >&2
            echo "and README.md), or take the archive from a workflow run." >&2
            exit 1
        fi

        tar -xzf "${archives[0]}" -C /
    done < "${file}"
}

echo "Building profile: ${PROFILE}"

install_packages_from "${COMMON_PACKAGES}"
install_packages_from "${PROFILE_DIR}/packages.txt"
install_archives_from "${PROFILE_DIR}/packages-source.txt"

# Copy common files first, then the profile overlay so profile-specific files
# win over both package defaults and the common system_files tree.
cp -avf "${REPO_ROOT}/system_files"/. /
if [[ -d "${PROFILE_DIR}/system_files" ]]; then
    cp -avf "${PROFILE_DIR}/system_files"/. /
fi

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
