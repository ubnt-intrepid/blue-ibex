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

echo "Building profile: ${PROFILE}"

install_packages_from "${COMMON_PACKAGES}"
install_packages_from "${PROFILE_DIR}/packages.txt"

# Copy common files first, then the profile overlay so profile-specific files
# win over both package defaults and the common system_files tree.
cp -avf "${REPO_ROOT}/system_files"/. /
if [[ -d "${PROFILE_DIR}/system_files" ]]; then
    cp -avf "${PROFILE_DIR}/system_files"/. /
fi

# Boot into the graphical session; the profile's greetd configuration decides
# which session command is launched.
systemctl enable greetd.service
systemctl set-default graphical.target
