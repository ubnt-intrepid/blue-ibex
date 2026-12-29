# Native build baseline

The host-side toolchain mise-managed runtimes and vendored prebuilt
binaries assume. bootc has no ad-hoc `dnf install`, so a missing piece
stays invisible until a native build or a prebuilt binary fails — and
the only fix then is a new image build.

The target set is Python (mise/pyenv-style CPython builds), chosen in
the 2026-12 review: the full prerequisite list those builds need on
Fedora, plus ncurses-devel for CPython's curses module. The
per-package rationale — libatomic's role for prebuilt vendor toolchains,
the zlib-ng compat-name note, everything deliberately left out
(tkinter, libyaml, perl, the language RPMs themselves, gdb) — lives as
the comment block in `packages.txt`.

Change-specific checks (the cc smoke test and the rpm inventory) are in
[verify.md](verify.md).
