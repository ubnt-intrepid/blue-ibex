#!/bin/bash

set -euo pipefail

### Build ghostty from source, following https://ghostty.org/docs/install/build
#
# Runs inside a Fedora container (see build.yml in .github/workflows) and
# writes /out/ghostty-<arch>.tar.gz with the files that go under /usr.
# build_files/build.sh extracts that archive into the image.
#
# Each ghostty release builds with one specific Zig release, so the two
# versions move together (the required Zig version is the minimum_zig_version
# in ghostty's build.zig.zon).

GHOSTTY_VERSION="${GHOSTTY_VERSION:-1.4.0}"
ZIG_VERSION="${ZIG_VERSION:-0.17.0}"

workdir="$(mktemp -d)"
cd "${workdir}"

arch="$(uname -m)"

fetch_verified() {
    local url="$1" pubkey="$2"

    curl -fsSLO "${url}"
    curl -fsSLO "${url}.minisig"
    minisign -Vm "${url##*/}" -P "${pubkey}"
}

# Download and unpack tools, then ghostty's build dependencies. libglvnd-devel
# provides the EGL development files the docs' Fedora list assumes a desktop
# install already has.
dnf5 install -y \
    curl \
    gettext \
    gtk4-devel \
    gtk4-layer-shell-devel \
    libadwaita-devel \
    libglvnd-devel \
    minisign \
    tar \
    xz

# 1. Zig: Fedora's zig package is older than the version ghostty requires.
zig_tarball="zig-${arch}-linux-${ZIG_VERSION}.tar.xz"
fetch_verified \
    "https://ziglang.org/download/${ZIG_VERSION}/${zig_tarball}" \
    "RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U"
tar -xf "${zig_tarball}"
export PATH="${workdir}/${zig_tarball%.tar.xz}:${PATH}"

# 2. Ghostty source archive.
ghostty_tarball="ghostty-${GHOSTTY_VERSION}.tar.gz"
fetch_verified \
    "https://release.files.ghostty.org/${GHOSTTY_VERSION}/${ghostty_tarball}" \
    "RWQlAjJC23149WL2sEpT/l0QKy7hMIFhYdQOFy0Z7z7PbneUgvlsnYcV"
tar -xf "${ghostty_tarball}"

# 3. Build. The baseline CPU model keeps the binary runnable on machines
# without the build host's newer instructions, and the version string replaces
# the git-based one (which reports a dev version outside a git checkout).
cd "ghostty-${GHOSTTY_VERSION}"
DESTDIR="${workdir}/stage" zig build \
    --prefix /usr \
    -Doptimize=ReleaseFast \
    -Dcpu=baseline \
    -Dversion-string="${GHOSTTY_VERSION}"

# 4. Archive the staged files.
tar -C "${workdir}/stage" -czf "/out/ghostty-${arch}.tar.gz" usr
# Match the owner of the mount point so the file is not left owned by root.
chown --reference=/out "/out/ghostty-${arch}.tar.gz"
