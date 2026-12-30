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

## The runner runtime, and the toolchain escalation path

`build_files/build.py` is standard-library Python only — the feature
declarations are TOML read with the stdlib `tomllib` — and it executes
inside the target image's single RUN on the fedora-bootc base's own
python3. That makes the base's python3 the one observed build-time
dependency: nothing is installed into the image for the build, and if
a weekly rebuild ever fails loudly on python3's absence, the fix is
the escalation below, not an in-image install. (The tests in `tests/`
and their dev dependencies run CI-side and never enter the image.)

If a build-time dependency ever exceeds the stdlib, add a ctx-side
toolchain stage instead of packages in the image:

```dockerfile
FROM fedora:<same major as the base> AS toolchain
# dnf install <the runner's build-time dependencies>
# (keep the install before any COPY so feature edits do not rebuild
#  this stage)

FROM quay.io/fedora/fedora-bootc:<major>
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=toolchain,source=/,target=/toolchain \
    env PYTHONHOME=/toolchain/usr \
        LD_LIBRARY_PATH=/toolchain/usr/lib64 \
        /toolchain/usr/bin/python3 /ctx/build_files/build.py
```

Keep the toolchain `FROM` on the same Fedora major as the base: the
glibc compatibility promise only makes an *older* toolchain safe on a
*newer* base, so both lines move together at a major bump — the same
sync discipline as `BASE_IMAGE` in the build workflow. The mutating
tools (dnf5, dracut, systemctl, lsinitrd) stay target-owned in either
shape: the image's own binaries are the ones the deployed host
exercises.

## Repository map

| Path | Role |
|---|---|
| `features/<name>/` | One directory per feature: its `feature.toml` declaration, files tree, an optional build step, and the README that owns the feature's rationale. The directory listing is the map of what the image changes. |
| `build_files/build.py` | The phase runner: fixed-order phases that consume every feature (install, remove, feature scripts, files, dconf, fontconfig bake, initramfs + assertions, distribution policy, signing key, os-release rebrand, services). Standard-library Python, heavily commented — read it before changing build behavior. |
| `build_files/signing/` | Distribution infrastructure: signature policy and registry configuration copied into the image outside the feature runner. |
| `cosign.pub` | Signature verification key, shipped in the image; the build fails without it. |
| `docs/` | Cross-cutting documents only: [deploy.md](docs/deploy.md) (build, publish, deploy, signing) and [verification.md](docs/verification.md) (the global checklists). |
| `.github/workflows/` | Build, unit tests, and lockfile verification. |

## The feature layout

A feature is one concern you might change alone — Japanese input, the
login front-end, the boot chain. Everything that concern ships lives in
its directory:

```text
features/<name>/
  feature.toml         # the declaration: packages, remove, [services] — bare, no comments
  files/               # copied over package defaults, by absolute path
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

- feature.toml declarations are bare: entries carry no comments and no
  inline metadata, and unknown keys or wrong types fail the build at
  load time. Every rationale — package pins against base-image changes,
  weak-dependency notes, deliberately-absent packages — lives in the
  feature's README, next to the declarations and files it explains.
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

- **Add a package**: append it to the owning feature's `packages`
  array in `feature.toml` — or create a feature directory (schema above)
  when nothing owns the concern. Non-obvious pins (against a base-image
  change, a weak dependency, a deliberate absence) say so in the
  feature's README.
- **Remove a base-image package**: append it to the `remove` array in
  `features/host-base/feature.toml`. Names the base no longer ships
  are skipped, not fatal.
- **Change a config file**: edit or add under the owning feature's
  `files/` at the absolute path. Packages install before the files
  phase, so our files always win. Keep the file comment-free; the
  rationale belongs in the feature README.
- **Enable or disable a service**: declare it under `[services]` in the
  feature's `feature.toml`: `enable`, `disable`, `global-enable` and
  `global-disable` take unit lists, `set-default` takes a target.
  `global-*` maps to `systemctl --global`.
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
  `build_files/build.py` — read that block before changing it. Do not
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
run the same command with `sudo`. The runner's invariant logic —
collect purity, the files conflict gate, the declaration schema — is
unit-tested without a container: `python3 -m pytest tests/`. CI runs
the same suite in a job the build job needs.
