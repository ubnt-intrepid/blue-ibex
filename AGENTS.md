# Working in this repository

The working rules for the blue-ibex image. The project concept and
deployment instructions live in [README.md](README.md); deep dives live
in [docs/](docs/). This file is the operational layer: where each kind
of change goes, the documentation conventions, and what CI does with
the result. The verification checklists live in
[docs/verification.md](docs/verification.md).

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
  fallback, the `password-auth` substack in `/etc/pam.d/login`, the
  oo7 keyring unlock from a TPM-sealed user credential, and the
  `kmscon-launch-gui start-sway` handoff (provisional until a session
  picker exists).
- **Enable a service**: add `systemctl enable <unit>` to
  `build_files/build.sh` (the same offline mechanism the
  `bootc-fetch-apply-updates.timer` disable at the end uses).
- **Change initramfs content**: the regeneration, its levers, and its
  content assertions live in `build_files/build.sh` — read the comment
  block there before changing any of it. Three levers: package state
  (plymouth in; clevis and dracut-network out), the base's dracut
  configuration at `/usr/lib/dracut/dracut.conf.d/*-bootc-*.conf`, and
  `system_files/usr/share/plymouth/plymouthd.defaults` — the plymouth
  package's defaults plus the one `UseSimpledrm=1` override; when
  rebasing, re-sync its other values from the package file.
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
     session.

After editing a workflow's `uses:` line, regenerate
`.github/workflows/actions.lock` with `gh actions-lock` and commit it
together with the change; CI verifies the lockfile on every pull
request. Allowlist policy and details: [docs/deploy.md](docs/deploy.md).

## Local verification

Build the image, then run the container and host checklists in
[docs/verification.md](docs/verification.md) before pushing:

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.
