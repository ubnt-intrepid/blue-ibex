# Signature enforcement

The image ships its own upgrade-signature enforcement: a cosign key and
a scoped policy, so after the first deployment `bootc upgrade` rejects
unsigned or wrongly-signed images **before downloading anything**.

| File | Role |
|---|---|
| `build_files/signing/files/etc/containers/policy.json` | `sigstoreSigned` + `matchRepository` scoped to `quay.io/ubnt-intrepid/blue-ibex`; everything else keeps the stock permissive default so unrelated podman/skopeo usage on the host is unaffected |
| `build_files/signing/files/etc/containers/registries.d/blue-ibex.yaml` | `use-sigstore-attachments: true` for the publishing registry — without this, containers/image reports "no signature exists" (a `lookaside`-style config does *not* discover cosign artifacts) |
| `/etc/pki/containers/blue-ibex.pub` | the cosign public key — installed from the repository root's `cosign.pub` by the global phase in `build_files/build.sh`, which refuses to build without it (an image whose policy rejects every upgrade must not build) |

Key setup, how CI signs (legacy bundle format, deliberately — the
signature stack bootc hosts consume), key rotation with a two-key
transition release, and the first-deploy trust-on-first-use caveat are
owned by the distribution pipeline:
[docs/deploy.md](../../docs/deploy.md#signing-with-cosign).
