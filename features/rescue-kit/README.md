# Console rescue kit

The minimal CLI swiss-army knife for troubleshooting, added after the
2026-12 inventory found the base ships none of it — rsync's absence bit
during operations. The rule: ship the tools an incident at the kmscon
console actually needs; tools that only make an already-shipped CLI
nicer (lazygit, pamixer, podman-tui, gdu, nload, iftop, fzf) are day-2
nix installs, not image content — [nix](../nix/README.md) is one
`nix profile add` away.

The inventory: rsync (delta sync, backups), zip (the creation side —
fonts' unzip pin only reads), strace, lm_sensors, htop (the one TUI
kept on purpose — the process viewer you actually want during an
incident; top/ps remain the fallbacks), tmux, smartmontools, usbutils,
pciutils, ripgrep (content search over logs and configs), NetworkManager
-tui (the rescue path for editing Wi-Fi from the console when the GUI
is down — the base already ships it; the pin keeps it user-installed
against base-trim's sweep), and the SELinux tooling
(policycoreutils-python-utils, libselinux-utils) for host-side semanage
and AVC triage. sysstat was in the first cut and dropped again:
Fedora's presets enable its sampling timers, and a standing collector
is too much for the occasional iostat — a nix install away.
