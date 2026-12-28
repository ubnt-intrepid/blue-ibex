# What this image changes

The map of what the blue-ibex layer changes on top of the Fedora bootc
base, and where each decision is recorded. Areas with a document link
to the deep dive under `docs/` that owns them; the rest are recorded
as comments in `build_files/` (package pins, removals, build steps).
The full package manifest is `build_files/packages.txt`.

| Area | Change | Recorded in |
|---|---|---|
| Desktop | Sway built on Fedora's `sway-config-fedora` defaults (waybar, foot, rofi, dunst) | `build_files/packages.txt` |
| Display profiles | `kanshi` shipped; profiles and the user unit are an explicit day-2 host operation, nothing wired system-side | [kanshi.md](kanshi.md) |
| Login | greetd + tuigreet on VT 1 with the session picker over `/usr/share/wayland-sessions`; YubiKey login via pam-u2f — PIN at the greeter, swaylock and the console fallback, touch for sudo; oo7 keyring unlocks from a TPM-sealed user credential, not from PAM; kmscon console on VT 2+ as the fallback | [login.md](login.md) |
| User management | classic `useradd` accounts; YubiKey login factor via pam-u2f with a central key mapping — PIN at the console, touch for sudo; the image ships the tools and the login substack, the authselect wiring is day-2 host state | [users.md](users.md) |
| Japanese input | `fcitx5` + `fcitx5-skk`, autostarted; new users get SKK as the default | [fcitx.md](fcitx.md) |
| Keyboard | `jp106` with Caps Lock remapped to Control, console and X11/Wayland alike | [japanese-keyboard.md](japanese-keyboard.md) |
| Theming | Breeze Dark for applications, Ayu Mirage for the compositor shell | [theming.md](theming.md) |
| Fonts | Noto Sans CJK as the UI font; Moralerspace Argon HW for the shell, vendored and sha256-pinned by the build | [theming.md](theming.md) |
| User tools | `zsh`, `chezmoi`, `git`, `ripgrep`, `podman-compose`, the console rescue kit (`rsync`, `zip`, `strace`, `lm_sensors`), `nmtui`, minimal GUI helpers; convenience TUIs (lazygit, pamixer, gdu…) are day-2 nix installs, not image content | `build_files/packages.txt` |
| Dev baseline | Host-side native build stack for mise-managed runtimes and prebuilt toolchains: `libatomic`, gcc / gcc-c++ / make / patch, `glibc-devel` (kernel-headers rides), and CPython's link set (openssl, zlib-ng-compat, readline, sqlite, bzip2, xz, libffi, gdbm, libuuid, ncurses devel); language runtimes themselves stay mise/nix-owned | `build_files/packages.txt` |
| Package manager | Nix (multi-user daemon, Fedora RPM): flake devshells and per-user profile packages for every user; store on a `/var/nix` bind mount, daemon service enabled (socket activation rejected under enforcing SELinux) | [nix.md](nix.md) |
| OS identity | `os-release` rebranded so GRUB/BLS shows `blue-ibex <version>` | `build_files/build.sh` |
| Signature enforcement | cosign key and a scoped policy shipped in the image; unsigned updates rejected | [deploy.md](deploy.md) |
| Base trimming | fedora-bootc's server/cloud baggage dropped: clevis, kdump, the sssd stack, sshd (outbound ssh stays), cloud agents, and the qemu-user-static family (cross-arch container use never materialized) | `build_files/packages-remove.txt` |
| Distribution | Published image rechunked into per-package layers (plain bootc format) and pushed as zstd:chunked to quay.io, so upgrades fetch only what changed | [deploy.md](deploy.md) |

The rest of the documentation set:

- [AGENTS.md](../AGENTS.md) — the working rules for this repository:
  where each kind of change goes and the documentation conventions.
- [verification.md](verification.md) — the local build and the
  container/host checklists that verify a change before pushing.
