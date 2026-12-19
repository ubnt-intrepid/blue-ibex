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

After the chunkah run, the step rewrites the OCI layout to drop the
per-layer `org.chunkah.*` annotations chunkah writes. They are
informational — component and stability scores for layer analysis —
and GHCR strips them on ingest anyway; publishing annotation-free
bytes keeps both registries serving one identical digest (quay stores
pushes byte-exactly, so annotated manifests made the two digests
diverge and failed the push step's assert on 2026-12-19). The rewrite
is a few lines of `jq` in the workflow: recompute the manifest blob's
digest after `del(.layers[].annotations)`, swap the blob, and update
`index.json` accordingly.

The result is a **plain** (non-OSTree) bootc image:

- It deploys with `bootc` 1.1 and later (every Fedora Atomic release
  since F41).
- `rpm-ostree` can consume it too, at least on current Fedora Atomic
  releases: this project's host was originally deployed with
  `rpm-ostree rebase` onto the rechunked image. The earlier claim that
  `rpm-ostree` cannot import the plain format was wrong; `bootc` remains
  the canonical deployment path. Updates on this host are manual
  (`bootc upgrade` on demand — the fedora-bootc preset that would enable
  `bootc-fetch-apply-updates.timer` is disabled in `build.sh` on purpose,
  and `rpm-ostreed-automatic` was never enabled on this host either).

Rechunking runs on every trigger, including pull requests where nothing is
pushed. It costs extra build time and disk; that is why the build job
timeout is 90 minutes.

## Measured effect

Against `fedora-bootc` 45.20261217: the layered build is 1.75 GB on the
wire (67 layers, 4.17 GB unpacked); the rechunked image is 1.60 GB across
128 layers. The wire-size saving is modest (~9%) — the official base is
already lean and chunk-split — but the per-package content-addressed
layers are what keep weekly upgrades fetching only the packages that
actually changed. For scale, the same recipe on the retired `base-main`
45.20261206 was 3.27 GB layered / 2.36 GB rechunked.

## Not enabled today

Combining chunkah with zstd:chunked pushes would additionally allow
partial pulls *within* changed layers. Revisit if update bandwidth ever
matters more than build time.
