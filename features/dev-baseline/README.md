# Native build baseline

The host-side toolchain mise-managed runtimes and vendored prebuilt
binaries assume. bootc has no ad-hoc `dnf install`, so a missing piece
stays invisible until a native build or a prebuilt binary fails — and
the only fix then is a new image build.

The target set is Python (mise/pyenv-style CPython builds), chosen in
the 2026-12 review. Measured against F45: ~97 MiB download, ~303 MiB
installed, dependencies included.

## The set

- `libatomic` — libatomic.so.1, the GCC atomic-operations runtime that
  prebuilt vendor toolchains (cross SDKs) and other-distro binaries
  link against. A proactive pin: nothing in the image requires it
  today, and nix, Flatpak and container tooling is self-contained, so
  only host-side prebuilt binaries ever need it from the image.
- `gcc`, `gcc-c++`, `make`, `patch` — the host C/C++ toolchain;
  binutils, cpp and libmpc ride with gcc, libstdc++-devel with gcc-c++,
  and nothing service-shaped rides in. rustc and node-gyp link through
  `cc`; mise python builds compile native extensions against this.
- `glibc-devel` — the userspace include set; pulls kernel-headers
  transitively. `kernel-devel` is deliberately not shipped — this host
  builds no out-of-tree kernel modules.
- `zlib-ng-compat-devel` — F45's zlib-ng carries the headers under the
  compat name (the virtual provide is zlib-devel, the name pyenv's
  docs use); noted so a future rename fails here first.
- CPython's link set: `openssl-devel` (ssl/hashlib), `readline-devel`,
  `sqlite-devel`, `bzip2-devel`, `xz-devel` (lzma), `libffi-devel`
  (ctypes), `gdbm-devel` (dbm), `libuuid-devel` (uuid), and
  `ncurses-devel` (curses; readline-devel would pull it, pinned anyway
  so a readline dep change cannot drop it).

## Deliberately out

tk-devel (tkinter), libyaml-devel (Ruby's psych — add it alongside a
Ruby set if that ever lands), the full `perl` meta (openssl-devel lets
builds link the system copy instead of compiling their own OpenSSL),
python3-pip/-devel for the system python (mise pythons carry their
own), the language RPMs themselves (mise owns runtime versions; nix
devshells stay self-contained), and gdb (day-2 nix install).

Change-specific checks (the cc smoke test and the rpm inventory) are in
[verify.md](verify.md).
