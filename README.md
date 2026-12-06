# blue-ibex

A personal [Universal Blue](https://universal-blue.org/) / bootc OS image,
built with GitHub Actions.

This image is a thin customization layer on top of
`ghcr.io/ublue-os/base-main:latest` (Fedora + Universal Blue defaults, no desktop
environment). Instead of tweaking a machine by hand, the whole OS is defined here
as a container image and deployed onto the host with `bootc`.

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
| User tools | `zsh` + `chezmoi` (with `git`) for dotfiles, `ripgrep`, `podman-compose`, plus minimal GUI helpers (`nautilus`, `nm-connection-editor`, `zathura`) |
| Signature enforcement | cosign public key, sigstore attachment discovery, and a scoped containers/image policy shipped in the image; `bootc upgrade` rejects unsigned images after the first deployment |
| Base trimming | Unused base-image packages removed: ujust integration, Firefox RPMs, the ibus stack (fcitx5-skk is the only IME), and VM guest agents (bare-metal only) — see `build_files/packages-remove.txt` |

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
- `bootc` 1.1+ on the host that will run the image, since the published
  image is a plain bootc image (Universal Blue / Fedora atomic systems
  already ship a suitable `bootc`).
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
| Pull request | Build and rechunk only; nothing is pushed or signed |
| Schedule | Weekly, Monday 10:05 UTC — rebuilds against the moving `base-main:latest` so hosts get Fedora updates without manual pushes |

Before anything is pushed, the workflow rechunks the built image with
[chunkah](https://github.com/coreos/chunkah). Instead of the base image's
layers plus one large customization layer, the whole rootfs is re-split into
content-based layers grouped by package:

- Files of packages removed in `packages-remove.txt` stop shipping at all.
  With plain layering they stay buried inside the base blobs even after
  `dnf remove`, so every pull pays for them anyway.
- Unchanged packages land in identical layers across builds, so
  `bootc upgrade` downloads only the layers that actually changed — not the
  whole customization layer on every rebuild.
- The OSTree data under `/sysroot` is pruned as part of the same step, so the
  published image is a **plain** (non-OSTree) bootc image. It deploys with
  `bootc` 1.1 and later (every Fedora Atomic release since F41), but cannot
  be consumed by `rpm-ostree rebase`; hosts that need that path should deploy
  a local build instead, which stays OSTree-based (see
  [Building locally](#building-locally-optional)).

Measured on the sway profile against `base-main` 45.20261206: the layered
build is 3.27 GB on the wire (261 layers, 6.75 GB unpacked); the rechunked
image is 2.36 GB across 128 layers — about 28% less to pull on every update,
before even counting the smaller per-package deltas between builds.

Rechunking runs on every trigger — including pull requests, where nothing is
pushed — and costs extra build time and disk, which is why the job timeout is
90 minutes. chunkah runs as a pinned container image, not a GitHub Action, so
the actions allowlist and `actions.lock` are unaffected.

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

### Workflow dependency lockfile

Every action the workflows use is pinned to a verified commit SHA in
[`.github/workflows/actions.lock`](.github/workflows/actions.lock), generated by
the [`gh actions-lock`](https://gh.io/actions-lockfile) GitHub CLI extension.

- The [`verify-lockfile`](.github/workflows/verify-lockfile.yml) workflow runs
  the official `github/gh-actions-lock` verify action on every pull request
  and push to `main`. It fails when the lockfile is out of sync with the
  workflows or when a locked tag no longer resolves to its pinned commit.
- Dependabot ([`.github/dependabot.yml`](.github/dependabot.yml)) bumps action
  versions weekly and regenerates the matching lockfile entry in the same pull
  request, so the workflow files and the lockfile cannot drift apart.
- After editing a `uses:` line by hand, run `gh actions-lock` and commit the
  regenerated lockfile together with the workflow change.

### Container registry

Builds publish to `ghcr.io/ubnt-intrepid/blue-ibex`. Repository visibility and
package visibility are independent on GitHub, so the GHCR package must be made
public separately; otherwise hosts need to authenticate before pulling.

1. Open the package page (profile menu → **Packages** → `blue-ibex`).
2. **Package settings** → **Danger Zone** → **Change visibility** → **Public**.
3. Under **Manage access**, keep the repository connected so workflow pushes
   continue to update the package.

Once the package is public, `bootc switch` works without logging in to the
registry. (`rpm-ostree rebase` needs an OSTree-based local build instead — see
[Building locally](#building-locally-optional).)

## Building locally (optional)

GitHub Actions is the canonical build path. A local build is still useful for
quick iteration and debugging:

> **Local builds differ from CI output in format.** CI rechunks the image
> into content-based layers and prunes `/sysroot`, producing a *plain* bootc
> image that no longer carries the bytes of packages removed from the base. A
> local build keeps the base image's OSTree layering: it remains compatible
> with `rpm-ostree rebase` but keeps shipping the removed packages' base
> blobs. Both deploy and update fine via `bootc`.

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

Use `:latest` if you want the current default profile. The package is public, so
no registry login is required.

Images from the default branch are signed with `cosign`, and the image
itself ships the verification key and a scoped policy (see
[Container image signing](#container-image-signing)). From the second
deployment onwards, `bootc upgrade` rejects unsigned images; only the
initial `bootc switch` happens before the policy exists on the host.

The published image is rechunked to a **plain** bootc image, so the host needs
`bootc` 1.1 or later (every Fedora Atomic release since F41). `rpm-ostree
rebase` cannot deploy plain images. On such older hosts, build locally — local
builds keep the OSTree layout — and push the result yourself:

```bash
sudo podman build --pull=always --build-arg PROFILE=sway \
  -t ghcr.io/ubnt-intrepid/blue-ibex:sway .
sudo podman push ghcr.io/ubnt-intrepid/blue-ibex:sway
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
sudo bootc upgrade

# Something broke? Go back to the previous deployment
sudo bootc rollback           # rpm-ostree rollback works too
```

`rpm-ostree upgrade` is deliberately not listed: it cannot import the plain
image format this project publishes, so use `bootc` on hosts tracking the
published tags. (Hosts tracking a locally-built OSTree image may keep using
`rpm-ostree upgrade`.)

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
`SIGNING_SECRET`, then verifies it against `cosign.pub`.

`cosign.pub` is required at build time: the Containerfile copies it into
the build context and `build.sh` installs it into the image, where the
shipped signature enforcement policy (below) depends on it. A build without
`cosign.pub` fails instead of producing an image that would reject its own
updates.

### Verifying an image

```bash
cosign verify --key cosign.pub \
  ghcr.io/ubnt-intrepid/blue-ibex:sway
```

Signatures are stored next to the image in GHCR, so no extra registry or
transparency-log account is required.

### Signature enforcement on deployed hosts

The image ships everything a deployed host needs to verify its own updates:

- `/etc/pki/containers/blue-ibex.pub` — the cosign public key, installed
  from the repository's `cosign.pub` at build time
- `/etc/containers/registries.d/blue-ibex.yaml` — enables sigstore
  attachment discovery for this repository, so containers/image can find
  the signatures stored next to the image in GHCR
- `/etc/containers/policy.json` — requires images from
  `ghcr.io/ubnt-intrepid/blue-ibex` to be signed with that key
  (`sigstoreSigned` + `matchRepository`); everything else keeps the stock
  permissive default, so unrelated podman/skopeo usage on the host is
  unaffected

Behaviour on a deployed host:

- `bootc upgrade` verifies signatures **before** transferring layers, so
  unsigned or wrongly-signed images are rejected without downloading them.
  This policy replaces any policy the base image shipped; host-side edits
  to `/etc/containers/` are preserved by the OSTree `/etc` merge.
- The **first** `bootc switch` is still trust-on-first-use — the old host
  has neither the key nor the policy. Verify the digest manually if you
  want (see [Verifying an image](#verifying-an-image)).
- If signing breaks (lost `SIGNING_SECRET`), upgrades are rejected until it
  is restored; `bootc rollback` still works.
- Key rotation: commit the new `cosign.pub` and update `SIGNING_SECRET` in
  one change. Hosts still running the old image verify with the old key
  and would reject the first new-key build; to avoid that deadlock, ship a
  policy listing both keys (`keyPaths` array, the pattern uBlue uses for
  its backup key) for one transition release before removing the old key.

## Notes and limitations

- GitHub Actions is the canonical builder; local builds are kept for development
  and emergency fallback.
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
- Actions are limited to GitHub-owned actions plus
  `sigstore/cosign-installer`; the lockfile and its CI verification are
  covered in
  [Workflow dependency lockfile](#workflow-dependency-lockfile).
- Published images are rechunked plain bootc images; local builds remain
  OSTree-based (see [Building with GitHub Actions](#building-with-github-actions)).
  Combining chunkah with zstd:chunked pushes would additionally allow partial
  pulls within changed layers, but is not enabled today.

## License

Apache License 2.0. See [LICENSE](LICENSE).
