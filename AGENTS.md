# Working in this repository

The working rules for the blue-ibex image. The project concept and
deployment instructions live in [README.md](README.md); the
distribution pipeline deep dive lives in [docs/deploy.md](docs/deploy.md).
This file is the operational layer: how the feature layout works, where
each kind of change goes, the documentation conventions, and what CI
does with the result. The global verification checklists live in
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
| `features/<name>/` | One directory per feature: package lists, files tree, service actions, an optional build step, and the README that owns the feature's rationale. The directory listing is the map of what the image changes. |
| `build_files/build.sh` | The phase runner: fixed-order phases that consume every feature (install, remove, feature scripts, files, dconf, fontconfig bake, initramfs + assertions, distribution policy, signing key, os-release rebrand, services). Heavily commented — read it before changing build behavior. |
| `build_files/signing/` | Distribution infrastructure: signature policy and registry configuration copied into the image outside the feature runner. |
| `cosign.pub` | Signature verification key, shipped in the image; the build fails without it. |
| `docs/` | Cross-cutting documents only: [deploy.md](docs/deploy.md) (build, publish, deploy, signing) and [verification.md](docs/verification.md) (the global checklists). |
| `.github/workflows/` | Build and lockfile verification. |

## The feature layout

A feature is one concern you might change alone — Japanese input, the
login front-end, the boot chain. Everything that concern ships lives in
its directory:

```text
features/<name>/
  packages.txt         # packages to install — a bare list, no comments
  packages-remove.txt  # packages to remove, same bare-list format
  files/               # copied over package defaults, by absolute path
  services.txt         # enable/disable/global-enable/global-disable/set-default lines
  build.sh             # rare: a build step beyond packages/files/services
  README.md            # the feature's rationale — packages, files, services
  verify.md            # change-specific checks (optional)
```

Only `README.md` is required; the rest exist when the feature needs
them. Rules that keep the layout sound:

- **Features are order-independent.** The runner consumes every feature
  per phase, in alphabetical order, and no phase output may depend on
  feature position. Packages install as one dnf5 transaction (order
  irrelevant); two features shipping the same file path must agree
  byte-for-byte or the build fails instead of shadowing; a feature's
  `build.sh` must not depend on another feature having run.
- **One file, one owner.** A component's packages, files and services
  belong to the feature that owns the component (kmscon lives wholly in
  `identity/`, waybar wholly in `desktop/`). Cross-cutting supply sets get
  their own feature (for example `gnupg/`); the narrative that spans
  features lives in the owner's README and is pointed to, not
  duplicated.
- **Image-level and distribution contracts stay in the runner.** The initramfs
  regeneration and its assertions, the fontconfig bake, the os-release
  rebrand, rechunk/sign/publish policy and the signing-key install span
  features, so they live in `build_files/` and `docs/deploy.md`;
  `host-base/` owns boot inputs and `build_files/signing/` owns trust policy.

## Documentation rules

- Package lists are bare: one package per line, blank lines allowed, no
  comments. Every rationale — package pins against base-image changes,
  weak-dependency notes, deliberately-absent packages — lives in the
  feature's README, next to the files and services it explains.
- Files under `features/*/files/` ship without comments. Accumulated
  comment blocks make three-way merges against the distribution files
  they shadow fragile, so the decisions behind a config file — its
  mechanism, rationale, and override paths — live in the feature's
  README, in the same directory.
- Cross-feature stories are pointers, not copies: one line referencing
  the owning README beats duplicating its summary.
- `README.md` stays conceptual: what the image is and how to deploy.
  Feature-level procedure detail lives in the feature; repository-wide
  procedure lives here or in `docs/`.

## Common changes

- **Add a package**: append it to the owning feature's
  `packages.txt` — or create a feature directory (schema above) when
  nothing owns the concern. Non-obvious pins (against a base-image
  change, a weak dependency, a deliberate absence) say so in the
  feature's README.
- **Remove a base-image package**: append it to
  `features/host-base/packages-remove.txt`. Names the base no longer
  ships are skipped, not fatal.
- **Change a config file**: edit or add under the owning feature's
  `files/` at the absolute path. Packages install before the files
  phase, so our files always win. Keep the file comment-free; the
  rationale belongs in the feature README.
- **Enable or disable a service**: add a line to the feature's
  `services.txt` — `enable|disable|global-enable|global-disable <unit>`
  or `set-default <target>`.
- **A build step beyond packages/files/services**: add
  `features/<name>/build.sh`. It runs in the feature-scripts phase,
  after the package transactions and before the files phase; this is
  rare (`desktop/` owns the one vendoring script today).
- **Sway defaults**: `features/desktop/files/etc/sway/config.d/*.conf`,
  loaded via Fedora's layered include. Per-user overrides belong in
  `~/.config/sway/config.d/` and win on file-name collision.
- **Login front-end**: [features/identity/README.md](features/identity/README.md)
  owns the greetd, PAM, keyring and console-stack details.
- **Change initramfs content**: regeneration and assertions live in
  `build_files/build.sh` — read that block before changing it. Do not
  duplicate initramfs checks in feature verify.md; the build's
  assertions are the gate for initramfs behavior.
- **Rebase onto a new base**: change the `FROM` line in the
  `Containerfile`, and keep the `BASE_IMAGE` env in
  `.github/workflows/build.yml` in sync (CI reads the base's version
  label from it). The tag is pinned to a Fedora major release
  (`quay.io/fedora/fedora-bootc:45`), so rebuilds track that release's
  point updates; bump the major only after the new Fedora release goes
  GA — until then its tag tracks rawhide composes. A major bump crosses a
  Fedora release boundary, so build locally and verify before pushing.
- **Add another window manager** (same image, no variant):
  1. Create a feature directory with its packages.
  2. Ship its config under its `files/`.
  3. Give it a launcher that applies `/etc/environment.d/` the way
     Fedora's `start-sway` does for Sway, and point a
     `files/usr/share/wayland-sessions/<name>.desktop` entry at
     it — tuigreet lists these entries, so the window manager becomes a
     login-time choice (features/identity owns the greeter).
  4. Make sure `fcitx5` still autostarts in that session; the Sway path
     relies on sway-systemd's XDG autostart handling
     (features/desktop ships the entry), and without the environment.d
     import theming and fcitx5 silently break in the new session.

After editing a workflow's `uses:` line, regenerate
`.github/workflows/actions.lock` with `gh actions-lock` and commit it
together with the change; CI verifies the lockfile on every pull
request. Allowlist policy and details: [docs/deploy.md](docs/deploy.md).

## Local verification

Build the image, then run the relevant global container and host
checks in [docs/verification.md](docs/verification.md) and the owning
feature's `verify.md` before pushing:

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.
