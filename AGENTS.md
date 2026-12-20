# Working in this repository

Procedures for changing the blue-ibex image. The project concept and
deployment instructions live in [README.md](README.md); deep dives live
in [docs/](docs/). This file is the operational layer: how to make a
change, verify it locally, and what CI does with the result.

## Build model

- CI (`.github/workflows/build.yml`) is the canonical build path; local
  builds exist for verification only.
- Pull requests build and rechunk but push and sign nothing. Pushes to
  `main` and the weekly schedule build, rechunk, publish, and sign;
  hosts pick the result up with `bootc upgrade`.
- Runners are `x86_64`; build on the architecture you will boot.

## Repository map

| Path | Role |
|---|---|
| `Containerfile` | Build entrypoint. The `FROM` line is the base image; the `RUN` invokes `build_files/build.sh`. |
| `build_files/build.sh` | Everything the build does beyond package lists: font vendoring, fontconfig cache baking, the `system_files/` copy, os-release rebrand, service enablement. Heavily commented — read it before changing build behavior. |
| `build_files/packages.txt` | Packages to install, one per line. Comments carry the rationale for non-obvious pins; keep that convention. |
| `build_files/packages-remove.txt` | Base-image packages to remove. Names the base no longer ships are skipped, not fatal. |
| `system_files/` | Files copied over the package defaults by absolute path (`system_files/etc/foo.conf` → `/etc/foo.conf`). Most files open with a header comment explaining their mechanism and user-override path. |
| `cosign.pub` | Signature verification key, shipped in the image; the build fails without it. |
| `.github/workflows/` | Build, registry cleanup, lockfile verification. |

## Documentation rules

- The authoritative explanation of a mechanism lives with the code: a
  comment in `build.sh`, a package-list comment, or the header of a
  config file under `system_files/`. When changing behavior, update
  that comment first.
- `docs/` holds deep dives too large for a comment.
- `README.md` stays conceptual: what the image is, what it changes, how
  to deploy. Do not move procedure-level detail into it.
- Prefer a one-line pointer to a document over duplicating its summary
  in another file.

## Common changes

- **Add a package**: append it to `build_files/packages.txt`; if it is
  non-obvious (a pin against a base-image change, a weak dependency, an
  optional helper), say so in a comment on the spot. Optional GUI
  helpers are grouped at the end of the list.
- **Change a config file**: edit or add under `system_files/` at the
  absolute path. Packages install before the copy, so our files always
  win.
- **Sway defaults**: `system_files/etc/sway/config.d/*.conf`, loaded
  via Fedora's layered include. Per-user overrides belong in
  `~/.config/sway/config.d/` and win on file-name collision.
- **Login manager**: `system_files/etc/greetd/config.toml`.
- **Enable a service**: add `systemctl enable <unit>` to
  `build_files/build.sh` (see the `greetd` example at the end).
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
  3. Ship a `system_files/usr/share/wayland-sessions/<name>.desktop`
     entry whose `Exec=` runs a launcher that applies
     `/etc/environment.d/` the way `start-sway` does for Sway —
     tuigreet then lists it automatically.
  4. Make sure `fcitx5` still autostarts in that session; the Sway path
     relies on sway-systemd's XDG autostart handling, and without the
     environment.d import theming and fcitx5 silently break in the new
     session.

After editing a workflow's `uses:` line, regenerate
`.github/workflows/actions.lock` with `gh actions-lock` and commit it
together with the change; CI verifies the lockfile on every pull
request. Allowlist policy and details: [docs/ci.md](docs/ci.md).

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
rpm -q sway greetd tuigreet fcitx5 fcitx5-skk zsh chezmoi git nautilus
rpm -q NetworkManager-tui podman-tui lazygit gdu pamixer nload iftop nvtop   # curated TUI management set
rpm -q breeze-gtk-gtk3 breeze-gtk-gtk4 breeze-cursor-theme papirus-icon-theme qt6ct
rpm -q fontawesome-7-free-fonts
ls -l /usr/share/fonts/moralerspace-argon-hw/
# Regression check for the baked fontconfig caches (the long comment in
# build_files/build.sh explains why they exist): simulate the epoch
# mtimes of an ostree checkout, then confirm that a user with an empty
# HOME still enumerates the vendored font through the shipped caches.
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
cat /etc/greetd/config.toml
# Regression check for tuigreet's remember cache (see
# usr/lib/tmpfiles.d/tuigreet.conf): the rule must create the directory
# greetd-owned in a plain container too.
systemd-tmpfiles --create /usr/lib/tmpfiles.d/tuigreet.conf
ls -ld /var/cache/tuigreet
# The remember cache also needs a boot-time SELinux relabel (see
# blue-ibex-tuigreet-cache.service); the container loads no policy, so
# only assert the unit is enabled and its tools present here.
rpm -q policycoreutils-python-utils libselinux-utils
systemctl is-enabled blue-ibex-tuigreet-cache.service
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
rpm -q clevis kdump-utils realmd                       # -> all "not installed"
# qemu-user-static is kept on purpose — cross-arch container dev via
# systemd-binfmt; the note in build_files/packages-remove.txt explains.
rpm -q qemu-user-static qemu-user-static-aarch64
```

SELinux only engages on a booted system — the container above loads no
policy — so finish the tuigreet cache checks on the host:

```bash
systemctl status blue-ibex-tuigreet-cache.service   # ran, exit 0
matchpathcon /var/cache/tuigreet                    # -> xdm_var_lib_t
# after one login through the greeter, the remembered state exists:
ls -lZ /var/cache/tuigreet/                        # lastuser, xdm_var_lib_t
```

A local build differs from CI output in format: CI rechunks and prunes
`/sysroot`, producing a plain bootc image that no longer ships the
bytes of packages removed from the base; a local build keeps the base
image's OSTree layering (rpm-ostree-compatible, but those bytes keep
shipping). Both deploy and update fine via `bootc` —
[docs/rechunking.md](docs/rechunking.md).

## Emergency deploy without registry access

`bootc` can switch to an image already present in `containers-storage`,
so no registry is needed. `bootc` runs as root and reads **root's**
container storage, so either build as root or copy the image over
first:

```bash
# Copy the image from your user's storage into root's storage
podman image scp localhost/blue-ibex:latest root@localhost::

# Or simply build as root: sudo podman build -t localhost/blue-ibex:latest .

sudo bootc switch --transport containers-storage localhost/blue-ibex:latest
sudo systemctl reboot
```
