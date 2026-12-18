# Image signing and verification

Images pushed from the default branch are signed with
[cosign](https://docs.sigstore.dev/cosign/) using a repository key. Each
publishing registry (GHCR and quay.io) stores its own signature for the
identical digest, signed with the same key. The verification side is
shipped inside the image itself, so deployed hosts reject unsigned or
wrongly-signed upgrades automatically. Pull-request builds are never
signed or pushed.

## Key setup (already done; kept for a fresh fork)

1. Install the cosign CLI.
2. Generate a **passwordless** key pair in the repository root:

   ```bash
   COSIGN_PASSWORD="" cosign generate-key-pair
   ```

   `cosign.key` is private (already git-ignored); `cosign.pub` is public
   and committed. The workflow sets an empty `COSIGN_PASSWORD`, so a
   password-protected key will not work.

3. Store the private key as the `SIGNING_SECRET` Actions secret:

   ```bash
   gh secret set SIGNING_SECRET < cosign.key
   ```

4. Commit `cosign.pub`.

Never commit `cosign.key`. Leaking it allows anyone to sign images that
hosts trusting `cosign.pub` will accept.

`cosign.pub` is required at build time: the Containerfile copies it into
the build context and `build.sh` installs it as
`/etc/pki/containers/blue-ibex.pub`, where the shipped enforcement policy
depends on it. A build without the key fails instead of producing an
image that would reject its own updates.

## How CI signs

The workflow installs cosign via the pinned
[`sigstore/cosign-installer`](https://github.com/sigstore/cosign-installer)
action, signs the pushed image **digest** with `SIGNING_SECRET` on each
publishing registry, then verifies both against `cosign.pub`. The two
registries serve the identical digest (the push step asserts it), but
signatures are stored per registry, so each reference is signed
separately with the same key.

Signing deliberately uses the legacy bundle format
(`--new-bundle-format=false --use-signing-config=false`): the signatures
live next to the image in the same repository on each registry as
`sha256-<digest>.sig` artifacts, which is the format containers/image —
the stack bootc and rpm-ostree hosts use — can discover and verify
(containers/container-libs#388, coreos/rpm-ostree#5509).

## Enforcement shipped in the image

| File | Role |
|---|---|
| `/etc/pki/containers/blue-ibex.pub` | cosign public key, installed from the repository's `cosign.pub` at build time |
| `/etc/containers/registries.d/blue-ibex.yaml` | `use-sigstore-attachments: true` for both publishing registries — without this, containers/image reports "no signature exists" (a `lookaside`-style config does *not* discover cosign artifacts) |
| `/etc/containers/policy.json` | `sigstoreSigned` + `matchRepository` scoped to `ghcr.io/ubnt-intrepid/blue-ibex` and `quay.io/ubnt-intrepid/blue-ibex`; everything else keeps the stock permissive default so unrelated podman/skopeo usage on the host is unaffected |

Behaviour on a deployed host:

- `bootc upgrade` verifies signatures **before** transferring layers, so
  unsigned or wrongly-signed images are rejected without downloading
  anything. (Validated with skopeo 1.25.1: the published digest verifies
  with the real key and is rejected immediately with a wrong key, both
  before any layer download.)
- The **first** `bootc switch` is trust-on-first-use: the old host has
  neither the key nor the policy. Check the digest manually if desired —
  digest form is exact, tag form verifies whatever the tag currently
  resolves to:

  ```bash
  cosign verify --key cosign.pub \
    ghcr.io/ubnt-intrepid/blue-ibex@sha256:<digest>
  # or the identical digest: quay.io/ubnt-intrepid/blue-ibex@sha256:<digest>
  ```

- If signing breaks (lost `SIGNING_SECRET`), upgrades are rejected until
  it is restored; `bootc rollback` always works.
- The policy replaces any policy the base image shipped; host-side edits
  to `/etc/containers/` are preserved by the OSTree `/etc` merge.

## Key rotation

Commit the new `cosign.pub` and update `SIGNING_SECRET` in one change.
Hosts still running the old image verify with the old key and would
reject the first new-key build. To avoid that deadlock, ship one
transition release whose policy accepts both keys (`keyPaths` array — the
pattern uBlue uses with its backup key), let hosts upgrade onto it, then
drop the old key from the policy and the repository.
