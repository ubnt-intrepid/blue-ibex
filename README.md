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
| Terminal | `ghostty`, built from source in GitHub Actions because it is not in the Fedora repositories (`foot` stays installed) |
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
    packages-source.txt     # packages built from source (see packaging/)
    system_files/           # /etc/greetd, /etc/sway, ...
system_files/               # files shared by all profiles
packaging/
  ghostty/
    build.sh                # builds ghostty in a Fedora container
artifacts/                  # archives produced by packaging/<name>/build.sh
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
| Pull request | Build only; nothing is pushed |
| Schedule | Currently disabled (the cron entry is commented out in the workflow) |

The `ghostty` job runs before the image build: it compiles ghostty from source
inside a Fedora container (see `packaging/ghostty/`) and passes the result to
the `build` job as a workflow artifact, so pull request builds include ghostty
too while nothing extra is published. `build_files/build.sh` then installs the
archive into the image.

The workflow uses the repository's `GITHUB_TOKEN` to push and the
`SIGNING_SECRET` repository secret to sign. See
[Container image signing](#container-image-signing) for the one-time setup.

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

### Container registry

Builds publish to `ghcr.io/ubnt-intrepid/blue-ibex`. Repository visibility and
package visibility are independent on GitHub, so the GHCR package must be made
public separately; otherwise hosts need to authenticate before pulling.

1. Open the package page (profile menu → **Packages** → `blue-ibex`).
2. **Package settings** → **Danger Zone** → **Change visibility** → **Public**.
3. Under **Manage access**, keep the repository connected so workflow pushes
   continue to update the package.

Once the package is public, `bootc switch` and `rpm-ostree rebase` work without
logging in to the registry.

## Building locally (optional)

GitHub Actions is the canonical build path. A local build is still useful for
quick iteration and debugging.

Build the ghostty archive first (only needed once per ghostty version; the
build takes roughly 15 minutes). On SELinux-enforcing hosts, such as Fedora
Atomic, the `--security-opt` flag is required for the bind mounts:

```bash
mkdir -p artifacts/ghostty
podman run --rm --security-opt label=disable \
  --volume "$PWD/packaging/ghostty:/recipe:ro" \
  --volume "$PWD/artifacts/ghostty:/out" \
  registry.fedoraproject.org/fedora:45 \
  bash /recipe/build.sh
```

Then build the image:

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
ghostty --version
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

## Ghostty

The terminal is [Ghostty](https://ghostty.org/), built from source by the
workflow because the Fedora repositories do not package it (a third-party
package repository such as a COPR is deliberately avoided).

- `packaging/ghostty/build.sh` builds it inside a `fedora:45` container by
  following [the upstream build documentation](https://ghostty.org/docs/install/build):
  it verifies the signed ghostty and Zig source archives with minisign, then
  runs `zig build --prefix /usr -Doptimize=ReleaseFast -Dcpu=baseline`.
  `-Dcpu=baseline` keeps the binary free of CPU instructions the build runner
  may have that your machine does not.
- The versions are pinned at the top of that script (ghostty 1.4.0 with Zig
  0.17.0) and must be bumped together.
- `build_files/build.sh` extracts the resulting archive over `/`; rpm does not
  track it, so every image build replaces it wholesale.
- The libraries ghostty needs at runtime are listed in
  `profiles/sway/packages.txt`; the base image already ships all of them except
  `gtk4-layer-shell`.
- Fedora's sway configuration still binds `$mod+Return` to `foot`. Ghostty
  starts from the launcher or a binding in your own `~/.config/sway/config`.

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback entry is
> kept automatically.

### Option A — via GHCR (primary)

```bash
# On the target machine
sudo bootc switch ghcr.io/ubnt-intrepid/blue-ibex:sway
sudo systemctl reboot
```

Use `:latest` if you want the current default profile. The package is public, so
no registry login is required.

Images from the default branch are signed with `cosign`. Unsigned images are
still accepted by default; host-side signature enforcement is optional (see
[Container image signing](#container-image-signing)).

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
- **Update ghostty**: edit the versions at the top of
  `packaging/ghostty/build.sh`. Ghostty and Zig move together; the required
  Zig version is the `minimum_zig_version` in ghostty's `build.zig.zon`.
- **Add a source-built package**: create `packaging/<name>/build.sh` (ghostty's
  is the template), add a job that builds it into `artifacts/<name>/`, and list
  the name in the profile's `packages-source.txt`.
- **Rebase onto a new base**: change the `FROM` line in the `Containerfile`,
  and the Fedora version of the ghostty build container in
  `.github/workflows/build.yml`.

Then rebuild via GitHub Actions (or locally) and redeploy with the commands
above.

## Container image signing

Images pushed from the default branch are signed with
[cosign](https://docs.sigstore.dev/cosign/) using a repository key. Pull-request
builds are never signed or pushed.

### One-time setup

1. Install the cosign CLI.

2. Generate a **passwordless** key pair in the repository root:

   ```bash
   COSIGN_PASSWORD="" cosign generate-key-pair
   ```

   This creates `cosign.key` (private, already ignored by git) and `cosign.pub`
   (public, must be committed). The workflow sets an empty `COSIGN_PASSWORD`,
   so a password-protected key will not work.

3. Store the private key as the `SIGNING_SECRET` Actions secret:

   ```bash
   gh secret set SIGNING_SECRET < cosign.key
   ```

   Alternatively, paste the contents of `cosign.key` under **Settings → Secrets
   and variables → Actions → New repository secret**.

4. Commit the public key:

   ```bash
   git add cosign.pub
   git commit -m "Add cosign public key"
   git push
   ```

Never commit `cosign.key`. Leaking it allows anyone to sign images that hosts
trusting `cosign.pub` will accept.

The workflow installs cosign with the
[`sigstore/cosign-installer`](https://github.com/sigstore/cosign-installer)
action (pinned through `actions.lock`), signs the pushed image digest with
`SIGNING_SECRET`, then verifies it against `cosign.pub` when that file is
present. If `cosign.pub` is missing, the build still succeeds but emits a
warning; add the public key to enable the CI verification step.

### Verifying an image

```bash
cosign verify --key cosign.pub \
  ghcr.io/ubnt-intrepid/blue-ibex:sway
```

Signatures are stored next to the image in GHCR, so no extra registry or
transparency-log account is required.

### Enforcing signatures on a host (optional)

Enforcement is a host-side choice; the image itself does not install a
signature policy. Configure `/etc/containers/policy.json` and
`/etc/containers/registries.d/` so containers/image trusts `cosign.pub` (for
example under `/etc/pki/containers/blue-ibex.pub`) and discovers sigstore
attachments, then switch with:

```bash
sudo bootc switch --enforce-container-sigpolicy \
  ghcr.io/ubnt-intrepid/blue-ibex:sway
```

After booting a signed image, `bootc upgrade` also honors the host's
`/etc/containers/policy.json`. See the bootc and containers-image documentation
for a policy that matches your host; a strict default can block pulls of
unrelated images.

## Notes and limitations

- GitHub Actions is the canonical builder; local builds are kept for development
  and emergency fallback.
- Ghostty is installed from an archive built in CI, not from an RPM: `rpm -q
  ghostty` shows nothing and `dnf` will not upgrade it. Every image build
  replaces the files. Its runtime libraries are listed in
  `profiles/sway/packages.txt`.
- The ghostty job keeps no cache between runs, so every build re-downloads the
  Zig dependencies and recompiles ghostty. It is the slowest part of the
  pipeline.
- Multiple profiles currently rebuild the common package layer in each matrix
  job. If build time becomes a problem, publish a common base image and derive
  each profile from it.
- The image tracks `ghcr.io/ublue-os/base-main:latest`, so a rebuild picks up
  whatever Fedora/ublue version is current; pin a tag or digest in the
  `Containerfile` if you want reproducible builds.
- Make the GHCR package public as well as the repository (see
  [Container registry](#container-registry)); repository visibility alone does
  not allow anonymous pulls.
- `:latest` is kept as an alias for the default profile (`sway`) so existing
  hosts continue to receive the default profile.
- Cache mounts for `/var/cache` and `/var/log` speed up repeat local builds but
  do not leak into the final image.
- Actions are limited to GitHub-owned actions plus `sigstore/cosign-installer`.
  Add another allowlist entry if you introduce a different third-party action,
  and run `gh actions-lock` after changing action versions.

## License

Apache License 2.0. See [LICENSE](LICENSE).
