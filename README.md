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
separate variants. What the
layer changes, and where each decision is recorded, is mapped in
[docs/changes.md](docs/changes.md).

## Repository layout

```text
Containerfile              # build entrypoint: FROM fedora-bootc:<major>, runs build.sh
build_files/               # build.sh, packages.txt, packages-remove.txt
system_files/              # copied over package defaults, by absolute path
.github/workflows/         # build, lockfile verification
cosign.pub                 # signature verification key shipped in the image
docs/                      # deep dives; changes.md is the index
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

- [docs/changes.md](docs/changes.md) — what the image changes, and the
  index mapping every area to its owning document.
- [AGENTS.md](AGENTS.md) — the working rules for this repository:
  where each kind of change goes and the documentation conventions.
  The local verification checklists live in
  [docs/verification.md](docs/verification.md).
- [docs/users.md](docs/users.md) — creating interactive users and the
  pam-u2f YubiKey login factor (day-2 host operation).

## License

Apache License 2.0. See [LICENSE](LICENSE).
