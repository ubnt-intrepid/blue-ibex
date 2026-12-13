# blue-ibex

A personal [Universal Blue](https://universal-blue.org/) / bootc OS image,
built with GitHub Actions and deployed to the host with `bootc`.

The image is a thin customization layer on top of
`ghcr.io/ublue-os/base-main:latest` (Fedora + Universal Blue defaults, no
desktop environment): the whole OS is defined in this repository instead
of being tweaked on the machine by hand. Sway is the window manager
shipped today; the greeter offers a login-time session menu, so more
window managers can be added to the same image rather than built as
separate variants.

## What this image changes

| Area | Change |
|---|---|
| Desktop | Sway built on Fedora's `sway-config-fedora` defaults (Waybar, foot, rofi, dunst); the window manager is picked in the greetd session menu, so a second WM could ship in the same image |
| OS identity | `/usr/lib/os-release` rebranded so GRUB/BLS shows `blue-ibex <version>` instead of Fedora's release name |
| Login manager | `greetd` + `tuigreet` on VT 1 (instead of SDDM), with a login-time session menu |
| Japanese input | `fcitx5` + `fcitx5-skk`, autostarted; new users get SKK as the default input method |
| Fonts | Noto Sans CJK (`google-noto-sans-cjk-fonts`) as the GTK/Qt UI font; Moralerspace Argon HW (SIL OFL, sha256-pinned download at build time) for the Sway shell and foot; fontconfig caches baked with epoch-normalized directory mtimes so they keep working on ostree checkouts (details in `build_files/build.sh`) |
| Theming | Breeze Dark for GTK3/4, qt6ct (Fusion + Breeze Dark palette) for Qt 6, Papirus icons, Breeze cursors, dark color-scheme for libadwaita; system dconf defaults extend the theme to Flatpak apps via the settings portal. The compositor shell itself (waybar, rofi, dunst, swaylock, swaynag, foot) is themed Ayu Mirage to match foot's ayu-mirage terminal |
| Keyboard (console) | Japanese `jp106` keymap with Caps Lock remapped to Control (`jp106-nocaps`) |
| Keyboard (X11 / Wayland) | `jp` layout, `jp106` model, `ctrl:nocaps` |
| Security keys | `pam-u2f`, `pamu2fcfg`, `yubikey-manager` installed for U2F/FIDO2 login |
| User tools | `zsh` + `chezmoi` (with `git`) for dotfiles, `ripgrep`, `podman-compose`, plus minimal GUI helpers (`nautilus`, `nm-connection-editor`, `zathura`) |
| Signature enforcement | cosign public key, sigstore attachment discovery, and a scoped containers/image policy shipped in the image; `bootc upgrade` rejects unsigned images after the first deployment |
| Base trimming | Unused base-image packages removed: ujust integration, Firefox RPMs, the ibus stack (fcitx5-skk is the only IME), and VM guest agents (bare-metal only) — see `build_files/packages-remove.txt` |

## Repository layout

Everything lives under `build_files/` and `system_files/`:

```text
build_files/
  build.sh                  # build entrypoint
  packages.txt               # every package in the image
  packages-remove.txt       # base-image packages to drop
system_files/               # files copied over the package defaults
docs/                       # deep dives: rechunking, CI mechanics, signing
```

Images are published with a single tag set:

| Tag | Meaning |
|---|---|
| `:latest` | Moving tag. Use this for `bootc switch` / `bootc upgrade`. |
| `:YYYYMMDD` / `:<sha>` | Immutable tags, created on manual workflow runs. |

The `:sway` tag of the earlier per-profile layout is retired (it last
pointed at an unsigned manifest and is superseded by `:latest`). Selecting
a window manager is a **login-time choice** — the greetd session menu —
not a deployment-time choice.

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback entry
> is kept automatically.

The published image is a **plain** bootc image, so the host needs `bootc`
1.1 or later (every Fedora Atomic release since F41). See
[docs/rechunking.md](docs/rechunking.md) for the format details.

```bash
# On the target machine
sudo bootc switch ghcr.io/ubnt-intrepid/blue-ibex:latest
sudo systemctl reboot
```

Default-branch images are cosign-signed, and the image itself ships the
verification key and a scoped policy, so **after the first deployment**
`bootc upgrade` rejects unsigned images before downloading them. Only the
initial switch happens before the policy exists on the host. Details:
[docs/signing.md](docs/signing.md).

### Updating and rolling back

```bash
sudo bootc upgrade            # apply a newer build of the same tag
sudo bootc rollback           # go back to the previous deployment
sudo systemctl reboot
```

`rpm-ostree upgrade` also works against the published image: the host of
this image was deployed through `rpm-ostree rebase` and has been staging
updates with `rpm-ostreed-automatic` since. `bootc upgrade` remains the
canonical path; `rpm-ostree status` displays either kind of deployment.

### Without registry access (emergency)

`bootc` can switch to an image already present in `containers-storage`,
so no registry is needed. Note that `bootc` runs as root and reads
**root's** container storage, so either build as root or copy the image
over first:

```bash
# Copy the image from your user's storage into root's storage
podman image scp localhost/blue-ibex:latest root@localhost::

# Or simply build as root: sudo podman build -t localhost/blue-ibex:latest .

sudo bootc switch --transport containers-storage localhost/blue-ibex:latest
sudo systemctl reboot
```

## Making changes

- **Add a package**: append it to `build_files/packages.txt`. Optional
  GUI helpers are grouped at the end and can be removed freely.
- **Change files/config**: drop them under `system_files/` using
  their absolute path (e.g. `system_files/etc/foo.conf` → `/etc/foo.conf`);
  the build copies them over the package defaults.
- **Change the theme**: GTK/Qt/cursor/dconf theme files live under
  `system_files/` (see "Theming" below). Theme packages are in
  `build_files/packages.txt`.
- **Sway defaults**: add `system_files/etc/sway/config.d/*.conf`.
  Per-user overrides belong in `~/.config/sway/config.d/`.
- **Login manager**: edit `system_files/etc/greetd/config.toml`.
- **Add another window manager** (same image, no variant needed):
  1. Append its packages to `build_files/packages.txt`.
  2. Ship its config under `system_files/`.
  3. Ship a `system_files/usr/share/wayland-sessions/<name>.desktop`
     entry whose `Exec=` runs a launcher that applies `/etc/environment.d/`
     the way `start-sway` does for Sway — tuigreet then lists it
     automatically.
  4. Make sure `fcitx5` still autostarts in that session; the Sway path
     relies on sway-systemd's XDG autostart handling.
- **Enable a service**: add `systemctl enable <unit>` to
  `build_files/build.sh`.
- **Rebase onto a new base**: change the `FROM` line in the `Containerfile`.

Then push: the workflow builds, publishes, and signs; hosts pick the
result up with `bootc upgrade`.

## Builds and publishing

CI is the canonical build path; local builds exist for verification only.
The workflow is `.github/workflows/build.yml`:

| Trigger | Behaviour |
|---|---|
| Push to `main` | Build and push the moving `:latest` tag |
| `workflow_dispatch` | Same, plus immutable `:YYYYMMDD` / `:<sha>` tags (default branch only) |
| Pull request | Build and rechunk only; nothing is pushed or signed |
| Schedule | Weekly, Monday 10:05 UTC — rebuilds against the moving `base-main:latest` so hosts get Fedora updates without manual pushes |

Before pushing, every build rechunks the image with chunkah into a
**plain** bootc image (~28% less to pull per update; the mechanism, cost,
and the CI-vs-local format comparison are in
[docs/rechunking.md](docs/rechunking.md)). The GHCR package is public, so
hosts need no registry login.

Superseded versions do not pile up forever: a separate weekly workflow
prunes old images from the registry while keeping the newest few builds
(and everything younger than two weeks) as rollback targets — the
retention rules and one-time package setup are in
[docs/ci.md](docs/ci.md).

Runners are `x86_64`; build on the architecture you will boot. CI mechanics
— the actions lockfile, allowlist policy, one-time registry setup — are
recorded in [docs/ci.md](docs/ci.md); signing internals and the shipped
enforcement design in [docs/signing.md](docs/signing.md).

### Local verification builds

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build runs `bootc container lint` at the end, so a successful build is
already a rough sanity check. Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash

# inside the container:
rpm -q sway greetd tuigreet fcitx5 fcitx5-skk zsh chezmoi git nautilus
rpm -q breeze-gtk-gtk3 breeze-gtk-gtk4 breeze-cursor-theme papirus-icon-theme qt6ct
rpm -q fontawesome-7-free-fonts
ls -l /usr/share/fonts/moralerspace-argon-hw/
# Regression check for the baked fontconfig caches: simulate the epoch
# mtimes of an ostree checkout, then confirm that a user with an empty
# HOME still enumerates the vendored font through the shipped caches
# (a stale parent cache validated by matching mtimes hides new font
# directories; build.sh regenerates them for exactly this reason).
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
cat /etc/greetd/config.toml
cat /etc/vconsole.conf
ls -l /usr/local/share/kbd/keymaps/
cat /etc/gtk-3.0/settings.ini
cat /etc/dconf/db/local.d/00-theme
ls -l /etc/dconf/db/local   # compiled by `dconf update` during the build
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/foot/foot.ini
```

If rootless podman cannot create the build storage, run the same command
with `sudo podman build`.

> **Local builds differ from CI output in format.** CI rechunks and prunes
> `/sysroot`, producing a plain bootc image that no longer ships the bytes
> of packages removed from the base. A local build keeps the base image's
> OSTree layering: it stays `rpm-ostree rebase`-compatible but keeps
> shipping those bytes. Both deploy and update fine via `bootc` — see
> [docs/rechunking.md](docs/rechunking.md).

## Desktop and Japanese input

- The graphical session is Sway using Fedora's `sway-config-fedora`
  defaults. Sway's system files live in
  `system_files/etc/sway/config.d/` (keyboard, Ayu Mirage
  appearance); per-user overrides go in `~/.config/sway/config.d/`.
- `greetd` + `tuigreet` is the login manager. It runs on VT 1 and offers
  the sessions listed in `/usr/share/wayland-sessions` (menu key: F2), as
  configured in `system_files/etc/greetd/config.toml`; `--remember-session`
  reuses the last choice. The packaged `sway.desktop` runs `start-sway`,
  so the Fedora environment handling (including `/etc/environment.d/`)
  is applied.
- `fcitx5` starts automatically with the session via an XDG autostart entry
  (not `fcitx5-autostart`, whose `/etc/profile.d` script still exports the
  legacy `GTK_IM_MODULE`). The default toggle key is Ctrl+Space; SKK is
  pre-selected as the default input method.
- The XDG autostart entry is processed by Sway's `sway-systemd`
  integration; a second window manager needs an equivalent way to start
  `fcitx5`.
- `/etc/environment.d/90-fcitx5.conf` keeps the IM environment minimal:
  - `XMODIFIERS=@im=fcitx` for X11 / XWayland clients (XIM)
  - `QT_IM_MODULE=fcitx` for Qt 5 / Qt < 6.8
  - `QT_IM_MODULES=wayland;fcitx` for Qt 6.7+ (takes precedence over
    `QT_IM_MODULE`)
  - `GTK_IM_MODULE` is intentionally unset so GTK3/4 use Wayland's native
    text-input protocol
- `/etc/skel/.config/fcitx5/profile` is only copied when a user is
  created, so **existing users** need to configure it once:

  ```bash
  fcitx5-configtool   # add "SKK" and make it the default
  ```

  or copy the skel profile and re-login:

  ```bash
  install -Dm644 /etc/skel/.config/fcitx5/profile ~/.config/fcitx5/profile
  ```

## Theming

The desktop look is Breeze Dark across toolkits. Compositor-independent
theme files live in `system_files/`; per-user overrides (chezmoi, etc.)
always win because every mechanism below has a user-level equivalent:

| Consumers | Mechanism | User override |
|---|---|---|
| GTK3 apps | `/etc/gtk-3.0/settings.ini` | `~/.config/gtk-3.0/settings.ini` |
| GTK4 apps | `/etc/gtk-4.0/settings.ini` (non-libadwaita only) + dark color-scheme | `~/.config/gtk-4.0/settings.ini` |
| libadwaita apps (nautilus) | color-scheme from the settings above | same |
| Flatpak GTK apps | dconf system defaults (`/etc/dconf/db/local.d/00-theme`) served by the xdg-desktop-portal-gtk settings backend | `gsettings set org.gnome.desktop.interface <key> <value>` |
| Qt 6 apps (fcitx5-configtool, lxqt-policykit) | `QT_QPA_PLATFORMTHEME=qt6ct` + `/etc/xdg/qt6ct/qt6ct.conf` | `~/.config/qt6ct/qt6ct.conf` (seeded from the system copy on first launch; edit with the `qt6ct` GUI) |
| Cursor (Sway, X11/XWayland, Qt) | `XCURSOR_THEME`/`XCURSOR_SIZE` from `/etc/environment.d/91-theme.conf` | `~/.config/environment.d/` |
| Sway chrome (wallpaper, gaps, borders, palette) | `/etc/sway/config.d/20-appearance.conf` via the layered include | `~/.config/sway/config.d/` |
| waybar | `/etc/xdg/waybar/{config.jsonc,style.css}` | `~/.config/waybar/` |
| rofi | `/etc/xdg/rofi.rasi` — rofi searches the bare `rofi.rasi` under each XDG_CONFIG_DIRS entry (glib fallback `/etc/xdg`), not a `rofi/` subdirectory; loaded only when no user config exists | `~/.config/rofi/config.rasi` |
| dunst | `/etc/xdg/dunst/dunstrc` (Papirus icons via recursive lookup) | `~/.config/dunst/dunstrc` |
| swaylock / swaynag | `/etc/swaylock/config`, `/etc/swaynag/config` | `~/.config/{swaylock,swaynag}/config` |
| foot | `/etc/xdg/foot/foot.ini` (ayu-mirage + Moralerspace Argon HW) | `~/.config/foot/foot.ini` |

Notes:

- `gtk-theme-name` does not affect libadwaita apps; those follow the
  color-scheme, which is why it is set to dark explicitly. Breeze's GTK4
  CSS only styles non-libadwaita GTK4 apps.
- The Qt palette (`/usr/share/qt6ct/colors/breeze-dark.conf`) is mapped
  from KDE's `BreezeDark.colors` (plasma-breeze-common) — Qt apps render
  with Fusion + that palette instead of pulling in the KF6 stack that
  the real Breeze Qt style would require.
- The Breeze cursor directory is named `breeze_cursors` (display name
  "Breeze Dark", white cursors for dark backgrounds).
- The compositor shell deliberately runs a second, smaller palette: **Ayu
  Mirage** (`#242936` background, `#ffcc66` accent) matching foot's
  built-in `ayu-mirage` terminal theme, while applications stay Breeze
  Dark. sway 1.12 has no `corner_radius`/`shadows`, so windows keep square
  corners and rounding is expressed by the waybar, rofi and dunst panels
  instead.
- waybar's `power-profiles-daemon` module keeps working even though the
  host runs tuned: the `tuned-ppd` compatibility daemon owns the PPD D-Bus
  names, and clicking the module cycles profiles.
- The Moralerspace Argon HW font (SIL OFL 1.1) used across the shell is
  downloaded and sha256-pinned by `build_files/build.sh`; the license
  ships alongside the font in `/usr/share/fonts/moralerspace-argon-hw/`.

## Notes and limitations

- A second window manager would ship in the same image and inherit the
  same theme files; its own launcher must apply `/etc/environment.d/`
  (see "Making changes") or theming and fcitx5 silently break in its
  session.
- The image tracks `ghcr.io/ublue-os/base-main:latest`, so a rebuild picks
  up whatever Fedora/ublue version is current; pin a tag or digest in the
  `Containerfile` if you want reproducible builds.
- Cache mounts for `/var/cache` and `/var/log` speed up repeat local
  builds but do not leak into the final image.

## License

Apache License 2.0. See [LICENSE](LICENSE).
