# Working in this repository

Procedures for changing the blue-ibex image. The project concept and
deployment instructions live in [README.md](README.md); deep dives live
in [docs/](docs/). This file is the operational layer: how to make a
change, verify it locally, and what CI does with the result.

## Build model

- CI (`.github/workflows/build.yml`) is the canonical build path; local
  builds exist for verification only.
- Pull requests build but rechunk, push, and sign nothing. Pushes to
  `main` and the weekly schedule build, rechunk, publish, and sign;
  hosts pick the result up with `bootc upgrade`.
- Runners are `x86_64`; build on the architecture you will boot.

## Repository map

| Path | Role |
|---|---|
| `Containerfile` | Build entrypoint. The `FROM` line is the base image; the `RUN` invokes `build_files/build.sh`. |
| `build_files/build.sh` | Everything the build does beyond package lists: font vendoring, fontconfig cache baking, the `system_files/` copy, initramfs regeneration with content assertions, os-release rebrand, default-target and service state. Heavily commented — read it before changing build behavior. |
| `build_files/packages.txt` | Packages to install, one per line. Comments carry the rationale for non-obvious pins; keep that convention. |
| `build_files/packages-remove.txt` | Base-image packages to remove. Names the base no longer ships are skipped, not fatal. |
| `system_files/` | Files copied over the package defaults by absolute path (`system_files/etc/foo.conf` → `/etc/foo.conf`). Shipped without comments; the decisions behind them live in `docs/` (docs/changes.md maps each area to its record). |
| `cosign.pub` | Signature verification key, shipped in the image; the build fails without it. |
| `.github/workflows/` | Build and lockfile verification. |

## Documentation rules

- Rationale for packages and build steps lives with the code: a comment
  in `build_files/packages.txt` or `build_files/build.sh`. Keep that
  convention.
- Files under `system_files/` ship without comments. Accumulated
  comment blocks make three-way merges against the distribution files
  they shadow fragile, so the decisions behind a config file — its
  mechanism, rationale, and override paths — live in the document
  under `docs/` that owns that area.
- `README.md` stays conceptual: what the image is and how to deploy. The
  change map and documentation index live in
  [docs/changes.md](docs/changes.md); do not move procedure-level detail
  into either.
- Prefer a one-line pointer to a document over duplicating its summary
  in another file.

## Common changes

- **Add a package**: append it to `build_files/packages.txt`; if it is
  non-obvious (a pin against a base-image change, a weak dependency, an
  optional helper), say so in a comment on the spot. Optional GUI
  helpers are grouped at the end of the list.
- **Change a config file**: edit or add under `system_files/` at the
  absolute path. Packages install before the copy, so our files always
  win. Keep the file comment-free; the rationale and override paths
  belong in the owning document under `docs/`.
- **Sway defaults**: `system_files/etc/sway/config.d/*.conf`, loaded
  via Fedora's layered include. Per-user overrides belong in
  `~/.config/sway/config.d/` and win on file-name collision.
- **Console login**: [docs/console.md](docs/console.md) covers the
  stack — the base-enabled `kmsconvt@tty1` with its `getty@tty1`
  fallback, the `pam_oo7` keyring lines in `/etc/pam.d/login`, and the
  `kmscon-launch-gui start-sway` handoff (provisional until a session
  picker exists).
- **Enable a service**: add `systemctl enable <unit>` to
  `build_files/build.sh` (the same offline mechanism the
  `bootc-fetch-apply-updates.timer` disable at the end uses).
- **Change initramfs content**: the regeneration and its assertions live
  in `build_files/build.sh`. Three levers: package state (plymouth in;
  clevis and dracut-network out), the base's dracut configuration at
  `/usr/lib/dracut/dracut.conf.d/*-bootc-*.conf` (hostonly=no; add
  ostree, bootc, crypt, lvm, fips, tpm2-tss), and
  `system_files/usr/share/plymouth/plymouthd.defaults` (`UseSimpledrm=1`
  keeps the splash on the kernel's built-in simpledrm framebuffer instead
  of letting the generic drm module ship ~140 MB of GPU drivers and
  firmware). That file is the plymouth package's defaults plus the one
  override: keep its other values in sync with the package file when
  rebasing. At runtime plymouthd also renders the LUKS prompt on
  simpledrm — safe here because the TPM2 token unlocks unattended and
  the prompt only appears as a fallback (the package default avoids
  simpledrm whenever a prompt may appear). The assertions pin the
  boot-critical set: the systemd TPM2 token LUKS unlock, the bootc/ostree
  boot flow, btrfs, and plymouth.
- **Rebase onto a new base**: change the `FROM` line in the
  `Containerfile`, and keep the `BASE_IMAGE` env in
  `.github/workflows/build.yml` in sync (CI reads the base's version
  label from it). The tag is pinned to a Fedora major release
  (`quay.io/fedora/fedora-bootc:45`), so rebuilds track that release's
  point updates; bump the major only after the new Fedora release goes
  GA — until then its tag tracks rawhide composes. A major bump crosses a
  Fedora release boundary, so build locally and verify before pushing.
- **Add another window manager** (same image, no variant):
  1. Append its packages to `build_files/packages.txt`.
  2. Ship its config under `system_files/`.
  3. Give it a launcher that applies `/etc/environment.d/` the way
     Fedora's `start-sway` does for Sway, and start it from the console
     login as `kmscon-launch-gui <launcher>` — the handoff that asks
     kmscon to release the GPU is mandatory; starting the compositor
     directly dies with `Device or resource busy` on the DRM node. A
     `system_files/usr/share/wayland-sessions/<name>.desktop` entry is
     inert today (no greeter reads it) but is the natural metadata for
     the future picker; ship it anyway.
  4. Make sure `fcitx5` still autostarts in that session; the Sway path
     relies on sway-systemd's XDG autostart handling, and without the
     environment.d import theming and fcitx5 silently break in the new
     session. A login-time picker over these launchers is future work;
     `kmscon-launch-gui start-sway` is the documented interim.

After editing a workflow's `uses:` line, regenerate
`.github/workflows/actions.lock` with `gh actions-lock` and commit it
together with the change; CI verifies the lockfile on every pull
request. Allowlist policy and details: [docs/deploy.md](docs/deploy.md).

## Local verification build

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash

# inside the container:
rpm -q sway fcitx5 fcitx5-skk zsh chezmoi git nautilus
rpm -q kmscon kmscon-freetype   # console stack: kmscon rides in the base, freetype is our pin
rpm -q NetworkManager-tui podman-tui lazygit gdu pamixer nload iftop   # curated TUI management set
rpm -q breeze-gtk-gtk3 breeze-gtk-gtk4 breeze-cursor-theme papirus-icon-theme qt6ct
rpm -q fontawesome-7-free-fonts
ls -l /usr/share/fonts/moralerspace-argon-hw/
# Regression check for the baked fontconfig caches (the long comment in
# build_files/build.sh explains why they exist): simulate the epoch
# mtimes of an ostree checkout, then confirm that a user with an empty
# HOME still enumerates the vendored font through the shipped caches.
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
# Console-login wiring: the keyring secret must ride the login stack
# now that the greeter's PAM file is gone (two pam_oo7 lines: auth
# stash + session auto_start), and the console appearance is ours.
grep pam_oo7 /etc/pam.d/login
cat /etc/kmscon/kmscon.conf
# SELinux tools for host-side policy state (docs/homed.md, docs/nix.md).
rpm -q policycoreutils-python-utils libselinux-utils
# Multi-user Nix (docs/nix.md): the daemon set rides in, and the
# /var/nix bind mount and the daemon service are enabled.
rpm -q nix nix-daemon nix-legacy
systemctl is-enabled nix.mount var-nix.service nix-daemon.service
cat /etc/vconsole.conf
# Regression check: the custom TTY keymap must actually load. Its include
# directive resolves against kbd-misc's jp106.map.gz in the same
# directory, so a kbd data relocation fails here loudly instead of the
# console silently reverting to the default layout.
loadkeys -b jp106-nocaps >/dev/null && echo keymap-ok
cat /etc/gtk-3.0/settings.ini
cat /etc/dconf/db/local.d/00-theme
ls -l /etc/dconf/db/local   # compiled by `dconf update` during the build
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/foot/foot.ini
# Migration sanity (fedora-bootc base): the desktop essentials the old
# uBlue base used to carry are explicit pins now, and the new base's
# server/cloud baggage is gone.
rpm -q flatpak pipewire wireplumber pipewire-pulseaudio NetworkManager-wifi wpa_supplicant
rpm -q kernel-modules-extra glibc-langpack-ja glibc-langpack-en google-noto-color-emoji-fonts zram-generator-defaults
systemctl is-enabled firewalld
systemctl is-enabled bootc-fetch-apply-updates.timer   # -> disabled: updates stay manual
rpm -q clevis kdump-utils realmd openssh-server sssd-common   # -> all "not installed"
rpm -q openssh openssh-clients   # -> installed: outbound ssh stays
# The initramfs is regenerated by the build (build_files/build.sh) and
# its assertions ran there; this re-checks the shipped artifact. Expect
# all eight modules, all three files, both directory entries, and no
# clevis or GPU firmware output.
IMG=/usr/lib/modules/*/initramfs.img
lsinitrd $IMG usr/lib/dracut/modules.txt | grep -xE 'crypt|systemd-cryptsetup|tpm2-tss|ostree|bootc|btrfs|plymouth|simpledrm'
lsinitrd $IMG | grep -E 'usr/bin/(systemd-cryptsetup|plymouthd)$|libcryptsetup-token-systemd-tpm2.so$'
lsinitrd $IMG | grep -E '^d.* (root|sysroot)$'
! lsinitrd $IMG | grep -qi clevis
! lsinitrd $IMG | grep -E 'firmware/(nvidia|amdgpu)/'
# The qemu-user-static family is removed as well (the cross-arch
# container dev it was kept for at the migration never happened); the
# note in build_files/packages-remove.txt records the decision.
rpm -q qemu-user-static qemu-user-static-aarch64       # -> "not installed"
```

The console login only engages on a booted host — a container has no
DRM device and no logind sessions — so finish on the host after one
console login:

```bash
systemctl status kmsconvt@tty1.service             # active, rendering on the panel
journalctl -b | grep 'sent secret to oo7'         # pam_oo7 delivered the keyring secret
# The console must render the Ayu Mirage background (#242936, not
# black): palette=custom in kmscon.conf silently falling back to the
# legacy palette is the failure mode to catch by eye.
# kmscon owns the GPU while it runs: start sway with
#   kmscon-launch-gui start-sway
# and expect a lid-close suspend to land on swaylock (swayidle's
# before-sleep hook) after resume.
# Boot-console noise, expected and harmless: dracut's 90crypt module
# logs one "Failed to start systemd-cryptsetup@luks\\x2d…" per boot
# (a double-escaped unit name in the udev rule it generates; dracut
# issue #723). The unlock itself succeeds, and plymouth in the
# regenerated initramfs keeps the console copy off the panel; only the
# journal line remains.
journalctl -b | grep 'Failed to start systemd-cryptsetup'
# Nix daemon: running since boot, and any user reaches the store
# through its socket (docs/nix.md).
systemctl status nix-daemon.service
nix store info                                    # as any user: "Store URL: daemon"
```

CI publishes a different format from a local build: the rechunk step
prunes `/sysroot` and re-splits the rootfs into per-package layers, so
the published image is plain (non-OSTree) — deployable with `bootc`
1.1+ and consumable by `rpm-ostree`, but not byte-comparable to a
local layered build. Unchanged packages reuse identical layers across
builds, and removed-package bytes stop shipping in the published
image. The mechanics and measured effect live in
[docs/deploy.md](docs/deploy.md).

## Emergency deploy without registry access

`bootc` can switch to an image already present in `containers-storage`,
so no registry is needed. `bootc` runs as root and reads **root's**
container storage, so either build as root or move the image over
first. There is no sshd on this host (openssh-server is removed), so
the move is an archive piped into root's podman:

```bash
# Move the image from your user's storage into root's storage
podman save localhost/blue-ibex:latest | sudo podman load

# Or simply build as root: sudo podman build -t localhost/blue-ibex:latest .

sudo bootc switch --transport containers-storage localhost/blue-ibex:latest
sudo systemctl reboot
```
