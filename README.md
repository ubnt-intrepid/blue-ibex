# blue-ibex

A personal [Universal Blue](https://universal-blue.org/) / bootc OS image,
built with GitHub Actions.

This image is a thin customization layer on top of
`ghcr.io/ublue-os/base-main:latest` (Fedora + Universal Blue defaults, no desktop
environment). Instead of tweaking a machine by hand, the whole OS is defined here
as a container image and deployed onto the host with `bootc` (or `rpm-ostree`).

Builds run in GitHub Actions and publish profile-specific tags to GitHub
Container Registry (GHCR). Sway is currently the only profile, but the layout is
ready for additional window managers.

## What this image changes

| Area | Change |
|---|---|
| Desktop | Sway profile, built on Fedora's `sway-config-fedora` defaults (Waybar, foot, rofi, dunst) |
| OS identity | `/usr/lib/os-release` rebranded so GRUB/BLS shows `blue-ibex <version> (<profile>)` instead of Fedora's release name |
| Login manager | `greetd` + `tuigreet` on VT 1 (instead of SDDM) |
| Japanese input | `fcitx5` + `fcitx5-skk`, autostarted; new users get SKK as the default input method |
| Fonts | Noto Sans CJK (`google-noto-sans-cjk-fonts`) |
| Keyboard (console) | Japanese `jp106` keymap with Caps Lock remapped to Control (`jp106-nocaps`) |
| Keyboard (X11 / Wayland) | `jp` layout, `jp106` model, `ctrl:nocaps` |
| Security keys | `pam-u2f`, `pamu2fcfg`, `yubikey-manager` installed for U2F/FIDO2 login |

## Profiles and tags

Common packages and files live under `build_files/` and `system_files/`.
Window-manager-specific pieces live under `profiles/<name>/`:

```text
build_files/
  build.sh                  # common build entrypoint
  packages-common.txt       # packages shared by all profiles
profiles/
  sway/
    packages.txt            # Sway-only packages
    system_files/           # /etc/greetd, /etc/sway, ...
system_files/               # files shared by all profiles
```

Images are published with one tag set per profile:

| Tag | Meaning |
|---|---|
| `:sway` | Moving Sway profile tag. Use this for `bootc upgrade`. |
| `:latest` | Alias of the default profile (currently `:sway`). |
| `:sway-YYYYMMDD` / `:sway-<sha>` | Immutable tags, created on manual workflow runs. |

Selecting a window manager is a **deployment-time choice**: switch the host to
the profile tag you want. It is not a per-login session menu.

## Prerequisites

- A GitHub repository (this one) with Actions enabled.
- A GitHub Container Registry package. The first workflow run creates it.
- `bootc` / `rpm-ostree` on the host that will run the image (Universal Blue /
  Fedora atomic systems already have them).
- For local development builds: `podman` (recommended) or `buildah`, plus enough
  disk space for the base image and build cache (~several GB).

The GitHub Actions runner builds for `x86_64`. Cross-arch OS image builds are not
supported — build on the same architecture you will boot.

## Building with GitHub Actions

The workflow is `.github/workflows/build.yml`.

| Trigger | Behaviour |
|---|---|
| Push to `main` | Build and push the moving tags (`:sway`, `:latest`) |
| `workflow_dispatch` | Same as above, plus immutable `:sway-YYYYMMDD` and `:sway-<sha>` tags (pushes only from the default branch) |
| Pull request | Disabled while the repository is private (see the comments in the workflow) |
| Schedule | Disabled while the repository is private; enable it after making the repository public |

The workflow uses the repository's `GITHUB_TOKEN` to push to GHCR, so no extra
secret is needed while signing is disabled.

To add another profile, create its directory and add it to the matrix:

```yaml
strategy:
  matrix:
    profile:
      - sway
      - niri
```

The default profile (`DEFAULT_PROFILE` in the workflow) is the one that also gets
the `:latest` alias.

### Private-repository validation

Private GHCR packages consume GitHub Packages storage, and Actions minutes are
limited on private repositories. The workflow therefore only pushes moving tags
on normal pushes, and creates immutable tags only for manual runs.

Before switching a host to a private image, authenticate to GHCR with a PAT that
has `read:packages`:

```bash
echo "<PAT>" | sudo podman login ghcr.io -u ubnt-intrepid --password-stdin
```

After validation, make the repository (and the GHCR package) public and
re-enable PR/scheduled builds in the workflow.

## Building locally (optional)

GitHub Actions is the canonical build path. A local build is still useful for
quick iteration and debugging:

```bash
podman build --pull=always \
  --build-arg PROFILE=sway \
  -t localhost/blue-ibex:sway .
```

The build runs `bootc container lint` at the end, so a successful build is
already a rough sanity check.

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:sway bash

# inside the container:
rpm -q sway greetd tuigreet fcitx5 fcitx5-skk
cat /etc/greetd/config.toml
cat /etc/vconsole.conf
ls -l /usr/local/share/kbd/keymaps/
```

If rootless podman cannot create the build storage, run the same command with
`sudo podman build`.

## Desktop and Japanese input

- The graphical session is Sway using Fedora's `sway-config-fedora` defaults.
  Sway-specific system files live in
  `profiles/sway/system_files/etc/sway/config.d/` (currently only
  `10-keyboard.conf`); per-user overrides go in `~/.config/sway/config.d/`.
- `greetd` + `tuigreet` is the login manager. It runs on VT 1 and launches
  `start-sway`, as configured in
  `profiles/sway/system_files/etc/greetd/config.toml`, so the Fedora
  environment handling (including `/etc/environment.d/`) is applied.
- `fcitx5` starts automatically with the session via an XDG autostart entry
  (not `fcitx5-autostart`, whose `/etc/profile.d` script still exports the
  legacy `GTK_IM_MODULE`). The default toggle key is Ctrl+Space; SKK is
  pre-selected as the default input method.
- The XDG autostart entry is processed by Sway's `sway-systemd` integration. A
  future profile needs to provide an equivalent way to start `fcitx5`.
- `/etc/environment.d/90-fcitx5.conf` keeps the IM environment minimal:
  - `XMODIFIERS=@im=fcitx` for X11 / XWayland clients (XIM)
  - `QT_IM_MODULE=fcitx` for Qt 5 / Qt < 6.8
  - `QT_IM_MODULES=wayland;fcitx` for Qt 6.7+ (takes precedence over
    `QT_IM_MODULE`)
  - `GTK_IM_MODULE` is intentionally unset so GTK3/4 use Wayland's native
    text-input protocol.
- `/etc/skel/.config/fcitx5/profile` is only copied when a user is created, so
  **existing users** need to configure it once:

  ```bash
  fcitx5-configtool   # add "SKK" and make it the default
  ```

  or copy the skel profile into their own home and re-login:

  ```bash
  install -Dm644 /etc/skel/.config/fcitx5/profile ~/.config/fcitx5/profile
  ```

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback entry is
> kept automatically.

### Option A — via GHCR (primary)

```bash
# On the target machine
sudo bootc switch ghcr.io/ubnt-intrepid/blue-ibex:sway
sudo systemctl reboot
```

Use `:latest` if you want the current default profile. For a private package,
log in first as shown above.

Unsigned images are accepted by default. If you later sign the image with
`cosign`, add `--enforce-container-sigpolicy`.

On older systems without `bootc switch`, the equivalent is:

```bash
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/ubnt-intrepid/blue-ibex:sway
```

### Option B — directly from local podman storage (fallback)

`bootc` can switch to an image already present in `containers-storage`, so no
registry is needed. Note that `bootc` runs as root and reads **root's** container
storage, so either build as root or copy the image over first:

```bash
# Copy the image from your user's storage into root's storage
podman image scp localhost/blue-ibex:sway root@localhost::

# Or simply build as root: sudo podman build --build-arg PROFILE=sway -t localhost/blue-ibex:sway .

sudo bootc switch --transport containers-storage localhost/blue-ibex:sway
sudo systemctl reboot
```

### Updating and rolling back

```bash
# Apply a newer build of the same tag
sudo bootc upgrade            # or: sudo rpm-ostree upgrade

# Something broke? Go back to the previous deployment
sudo bootc rollback           # or: sudo rpm-ostree rollback
```

To move between profiles, switch tags:

```bash
# Example once a niri profile exists
sudo bootc switch ghcr.io/ubnt-intrepid/blue-ibex:niri
sudo systemctl reboot
```

## Making changes

- **Add a common package**: append it to `build_files/packages-common.txt`.
  The common list is limited to compositor-independent essentials; optional GUI
  helpers are grouped at the end and can be removed freely.
- **Add a profile package**: append it to `profiles/<name>/packages.txt`.
- **Change common files/config**: drop them under `system_files/` using their
  absolute path (e.g. `system_files/etc/foo.conf` → `/etc/foo.conf`).
- **Change a profile's files/config**: use
  `profiles/<name>/system_files/`. Profile files are copied after common files,
  so they win.
- **Sway defaults**: add
  `profiles/sway/system_files/etc/sway/config.d/*.conf`. Per-user overrides
  belong in `~/.config/sway/config.d/`.
- **Login manager**: edit
  `profiles/<name>/system_files/etc/greetd/config.toml`.
- **Add a window-manager profile**:
  1. Create `profiles/<name>/packages.txt`.
  2. Add `profiles/<name>/system_files/` as needed (including a greetd config).
  3. Add the profile to the matrix in `.github/workflows/build.yml`.
  4. Build locally with `--build-arg PROFILE=<name>` before pushing.
- **Enable a service**: add `systemctl enable <unit>` to
  `build_files/build.sh`.
- **Rebase onto a new base**: change the `FROM` line in the `Containerfile`.

Then rebuild via GitHub Actions (or locally) and redeploy with the commands
above.

## Optional: signing

The workflow currently builds unsigned images. To enable key-based signing:

1. Generate a key pair (`.gitignore` already excludes `cosign.key`):

   ```bash
   COSIGN_PASSWORD="" cosign generate-key-pair
   ```

2. Add the private key as the `SIGNING_SECRET` repository secret and commit
   `cosign.pub`.
3. Add a cosign step to the workflow, signing the pushed image digest.
4. Configure the host to verify the key if you want to enforce signatures.

## Notes and limitations

- GitHub Actions is the canonical builder; local builds are kept for development
  and emergency fallback.
- Multiple profiles currently rebuild the common package layer in each matrix
  job. If build time becomes a problem, publish a common base image and derive
  each profile from it.
- The image tracks `ghcr.io/ublue-os/base-main:latest`, so a rebuild picks up
  whatever Fedora/ublue version is current; pin a tag or digest in the
  `Containerfile` if you want reproducible builds.
- While the repository is private, review Actions minutes and GHCR storage before
  enabling scheduled or PR builds.
- `:latest` is kept as an alias for the default profile (`sway`) so existing
  hosts continue to receive the default profile.
- Cache mounts for `/var/cache` and `/var/log` speed up repeat local builds but
  do not leak into the final image.
