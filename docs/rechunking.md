# Rechunking and the published image format

Operational summary: every CI build rechunks the image with
[chunkah](https://github.com/coreos/chunkah) before pushing, and the
published image is a **plain** bootc image. Local `podman build` output is
*not* identical in format — see the comparison at the end.

## Why rechunk

`podman build` on the Containerfile produces the base image's layers plus
one large customization layer. That has two problems:

- Bytes of packages removed in `build_files/packages-remove.txt` keep
  shipping. `dnf remove` only records their absence in the rpmdb; the files
  stay buried in the base image's layers, so every pull still pays for
  them.
- Every rebuild produces one big new customization layer, so
  `bootc upgrade` re-downloads the whole customization payload even when
  a single package changed.

chunkah re-splits the whole rootfs into content-based layers grouped by
package. Removed packages stop shipping entirely; unchanged packages land
in identical layers across builds, so upgrades fetch only what actually
changed.

## What the CI step does

The workflow runs chunkah as a pinned container image
(`quay.io/coreos/chunkah:v0.7.1` — a container image, not a GitHub Action,
so the Actions allowlist and `actions.lock` are unaffected) with:

- `--compressed`
- `--prune /sysroot/` — drops the OSTree data under `/sysroot`
- `--max-layers 128`
- `--label ostree.commit-` / `--label ostree.final-diffid-` — the image
  must not claim OSTree commit metadata it no longer carries
- the image config/labels (including `containers.bootc`) preserved via
  `--config`

The result is a **plain** (non-OSTree) bootc image:

- It deploys with `bootc` 1.1 and later (every Fedora Atomic release
  since F41).
- `rpm-ostree` can consume it too, at least on current Fedora Atomic
  releases: this project's host was originally deployed with
  `rpm-ostree rebase` onto the rechunked image and has been staging
  weekly rebuilds through `rpm-ostreed-automatic` since. The earlier
  claim that `rpm-ostree` cannot import the plain format was wrong;
  `bootc` remains the canonical deployment path.

Rechunking runs on every trigger, including pull requests where nothing is
pushed. It costs extra build time and disk; that is why the build job
timeout is 90 minutes.

## Measured effect

Against `base-main` 45.20261206: the layered build is
3.27 GB on the wire (261 layers, 6.75 GB unpacked); the rechunked image is
2.36 GB across 128 layers — about 28% less to pull on every update,
before counting the smaller per-package deltas between builds.

## Not enabled today

Combining chunkah with zstd:chunked pushes would additionally allow
partial pulls *within* changed layers. Revisit if update bandwidth ever
matters more than build time.
