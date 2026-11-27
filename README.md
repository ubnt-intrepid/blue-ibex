# blue-ibex

A personal, **locally built** [Universal Blue](https://universal-blue.org/) / bootc OS image.

This image is a thin customization layer on top of
`ghcr.io/ublue-os/base-main:latest` (Fedora + Universal Blue defaults, no desktop
environment). Instead of tweaking a machine by hand, the whole OS is defined here
as a container image and deployed onto the host with `bootc` (or `rpm-ostree`).

There is intentionally **no GitHub Actions workflow**: images are built and pushed
from the machine you work on. CI can be added later without changing anything below.

## What this image changes

| Area | Change |
|---|---|
| Keyboard (console) | Japanese `jp106` keymap with Caps Lock remapped to Control (`jp106-nocaps`) |
| Keyboard (X11 / Wayland) | `jp` layout, `jp106` model, `ctrl:nocaps` |
| Security keys | `pam-u2f`, `pamu2fcfg`, `yubikey-manager` installed for U2F/FIDO2 login |

## Repository layout

```
Containerfile                  # image build definition (2-stage)
build_files/build.sh           # build-time customization script
system_files/                  # files copied verbatim into the image's /
  etc/vconsole.conf
  etc/X11/xorg.conf.d/00-keyboard.conf
  var/usrlocal/share/kbd/keymaps/jp106-nocaps.map
.gitignore
LICENSE                        # Apache-2.0
```

### How the build works

1. A throwaway `ctx` stage (`FROM scratch`) carries `build_files/` and
   `system_files/` as build context.
2. The final stage starts from `ghcr.io/ublue-os/base-main:latest`, mounts that
   context at `/ctx`, runs `/ctx/build.sh` (which copies `system_files/` to `/` and
   installs packages), then runs `bootc container lint` to validate the result.

`system_files/var/usrlocal/...` looks odd on purpose: on ostree/bootc systems
`/usr/local` is a symlink to `/var/usrlocal`, so the keymap ends up at the
`/usr/local/share/kbd/keymaps/...` path referenced by `vconsole.conf`.

## Prerequisites

- Linux on the **target architecture** (x86_64 for these images). Cross-arch OS
  image builds are not supported — build on the same arch you will boot.
- `podman` (recommended) or `buildah`; recent versions for `--mount=type=cache`.
- A registry you can push to if you want to deploy to a machine other than the
  build host (GitHub Container Registry, a local `registry:2`, etc.).
- Enough disk space for the base image and build cache (~several GB).
- `bootc` / `rpm-ostree` on the host that will run the image (Universal Blue /
  Fedora atomic systems already have them).

## Building locally

From the repository root:

```bash
# Build for the current architecture, tagged for local use
podman build -t localhost/blue-ibex:latest .
```

The build runs `bootc container lint` at the end, so a successful build is already
a rough sanity check.

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash

# inside the container:
rpm -q pam-u2f pamu2fcfg yubikey-manager
cat /etc/vconsole.conf
ls -l /usr/local/share/kbd/keymaps/
```

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback entry is
> kept automatically.

### Option A — via a registry (most portable)

```bash
# Tag and push (example: GitHub Container Registry)
podman tag localhost/blue-ibex:latest ghcr.io/<you>/blue-ibex:latest
podman push ghcr.io/<you>/blue-ibex:latest

# On the target machine
sudo bootc switch ghcr.io/<you>/blue-ibex:latest
sudo systemctl reboot
```

Unsigned images are accepted by default. If you later sign the image with
`cosign`, add `--enforce-container-sigpolicy`.

On older systems without `bootc switch`, the equivalent is:

```bash
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/<you>/blue-ibex:latest
```

### Option B — directly from local podman storage (build host only)

`bootc` can switch to an image already present in `containers-storage`, so no
registry is needed. Note that `bootc` runs as root and reads **root's** container
storage, so either build as root or copy the image over first:

```bash
# Copy the image from your user's storage into root's storage
podman image scp localhost/blue-ibex:latest root@localhost::

# Or simply build as root: sudo podman build -t localhost/blue-ibex:latest .

sudo bootc switch --transport containers-storage localhost/blue-ibex:latest
sudo systemctl reboot
```

If you prefer a registry but do not want to push off-machine, run a local
`registry:2` and mark it insecure in `/etc/containers/registries.conf`:

```toml
[[registry]]
location = "localhost:5000"
insecure = true
```

```bash
podman run -d --name registry -p 5000:5000 registry:2
podman tag localhost/blue-ibex:latest localhost:5000/blue-ibex:latest
podman push --tls-verify=false localhost:5000/blue-ibex:latest
sudo bootc switch localhost:5000/blue-ibex:latest
```

### Updating and rolling back

```bash
# Rebuild, re-push, then apply the new version
sudo bootc upgrade            # or: sudo rpm-ostree upgrade

# Something broke? Go back to the previous deployment
sudo bootc rollback           # or: sudo rpm-ostree rollback
```

## Making changes

- **Add a package**: append it to the `dnf5 install -y` list in
  `build_files/build.sh`.
- **Change files/config**: drop them under `system_files/` using their absolute
  path (e.g. `system_files/etc/foo.conf` → `/etc/foo.conf`).
- **Enable a service**: uncomment/add `systemctl enable <unit>` in
  `build_files/build.sh`.
- **Rebase onto a new base**: change the `FROM` line in the `Containerfile`.

Then rebuild and redeploy with the commands above.

## Optional: signing

`.gitignore` already excludes `cosign.key`, so keys are expected to live outside
version control:

```bash
cosign generate-key-pair
podman push ghcr.io/<you>/blue-ibex:latest

# Sign the pushed digest
cosign sign --key cosign.key ghcr.io/<you>/blue-ibex@sha256:<digest>

# Verify before deploying
cosign verify --key cosign.pub ghcr.io/<you>/blue-ibex:latest
```

To enforce signatures on the host, install `cosign.pub` (commonly under
`/etc/pki/containers/`) and add a `sigstore` entry for your registry to
`/etc/containers/policy.json`, then deploy with
`bootc switch --enforce-container-sigpolicy`.

## Notes and limitations

- No CI, no automated publishing — builds happen only where you run them.
- The image tracks `ghcr.io/ublue-os/base-main:latest`, so a rebuild picks up
  whatever Fedora/ublue version is current; pin a tag or digest in the
  `Containerfile` if you want reproducible builds.
- Cache mounts for `/var/cache` and `/var/log` speed up repeat builds but do not
  leak into the final image.
- This repository has no git history yet — consider committing the initial state
  before your first customization.
