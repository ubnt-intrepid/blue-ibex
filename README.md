# blue-ibex

A personal bootc OS image, built with GitHub Actions and deployed to the
host with `bootc`.

The image is a thin customization layer on top of the official Fedora
bootc base (`quay.io/fedora/fedora-bootc:45` — kernel, boot chain,
NetworkManager, podman, no desktop environment): the whole OS is defined
in this repository instead of being tweaked on the machine by hand. Sway
is the window manager shipped today; it starts from a greetd/tuigreet
login whose session picker lists every window manager the image
carries, so more can be added to the same image rather than built as
separate variants. What the layer changes is organized by feature:
every directory under `features/` is one self-contained concern — its
packages, its configuration files, its services, and the README that
records the decisions behind them.

## Repository layout

```text
features/<name>/           # one directory per feature:
                           #   packages.txt, files/, services.txt,
                           #   build.sh (rare), README.md, verify.md
build_files/build.sh       # the phase runner over features/ + image-level
                           # contracts (initramfs, os release, signing)
build_files/signing/       # distribution trust policy, outside feature layout
Containerfile              # build entrypoint: FROM fedora-bootc:<major>
.github/workflows/         # build, lockfile verification
cosign.pub                 # signature verification key shipped in the image
docs/                      # cross-cutting: deploy.md, verification.md
```

Every publishing build is rechunked into per-package layers and pushed
to `quay.io/ubnt-intrepid/blue-ibex` under a single tag set: `:latest`
moves with every build; `:YYYYMMDD` / `:<sha>` immutable tags are added
on manual workflow runs. The `:sway` tag of the earlier per-profile
layout is retired and superseded by `:latest` — selecting a window
manager is a login-time choice, not a deployment-time one.

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback
> entry is kept automatically.

The published image is a plain bootc image, re-split into per-package
layers so upgrades fetch only what changed
([docs/deploy.md](docs/deploy.md)); deploy with `bootc`
(shipped by every Fedora Atomic release since F41), and `rpm-ostree`
can consume it too. The registry is public, so hosts need
no registry login. CI rebuilds weekly against the pinned Fedora
release tag, so hosts pick up Fedora point updates (kernel, firmware,
security fixes) with `bootc upgrade` without manual pushes; Fedora
release bumps are a one-line `FROM` tag change (see
[AGENTS.md](AGENTS.md)).

```bash
sudo bootc switch quay.io/ubnt-intrepid/blue-ibex:latest
sudo systemctl reboot
```

Updating and rolling back:

```bash
sudo bootc upgrade     # apply a newer build of the same tag
sudo bootc rollback    # go back to the previous deployment
sudo systemctl reboot
```

Default-branch images are cosign-signed, and the image itself ships the
verification key and a scoped policy, so **after the first deployment**
`bootc upgrade` rejects unsigned images before downloading them. Only
the initial `bootc switch` happens before the policy exists on the host.
Details: [docs/deploy.md](docs/deploy.md).

## Documentation

- `features/*/README.md` — what each feature changes, why, and how to
  override it; the directory listing is the map of the image.
- [AGENTS.md](AGENTS.md) — the working rules for this repository: the
  feature layout, where each kind of change goes and the documentation
  conventions. The global verification checklists live in
  [docs/verification.md](docs/verification.md).
- [features/yubikey/README.md](features/yubikey/README.md) — creating
  interactive users and the pam-u2f YubiKey login factor (day-2 host
  operation).

## License

Apache License 2.0. See [LICENSE](LICENSE).
