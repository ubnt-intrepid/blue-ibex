# Local verification

CI is the canonical build path; a local build exists to verify a
change before pushing. Build the image, run the container checks
against it, then — after deploying — the host checks. The rules for
working on this repository live in [AGENTS.md](../AGENTS.md); this
document is the checklist for the pieces that span features.
Change-specific checks live in each feature: `features/<name>/verify.md`.

## Build

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.

## Container checks

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash
```

The general package inventory is intentionally not repeated here. Each
change should prove the behavior it modifies: build-time assertions
cover initramfs and package-manager deltas, while only the affected
surface belongs in the owning feature's verify.md.

### Packages or package removal

```bash
# Verify only the package or set whose behavior is changing.
rpm -q sway foot waybar  # replace with the package names under test
```

For package removals, also verify the corresponding leave-in or absent
behavior on a booted host. The package inventory in
`features/*/packages.txt` and `features/base-trim/packages-remove.txt`
is the source of truth; do not maintain a historical inventory anywhere.

## Host checks

The console login and hardware checks require a booted host. Run the
section of the owning feature's `verify.md` that matches the change —
login and YubiKey UX, the Nix daemon and SELinux state, keyboard
surfaces, font resolution, the shell palette.

## Local build vs published image

CI publishes a different format from a local build: the rechunk step
prunes `/sysroot` and re-splits the rootfs into per-package layers, so
the published image is plain (non-OSTree) — deployable with `bootc`
1.1+ and consumable by rpm-ostree, but not byte-comparable to a
local layered build. Unchanged packages reuse identical layers across
builds, and removed-package bytes stop shipping in the published
image. The mechanics and measured effect live in
[deploy.md](deploy.md); if a registry-less deploy of a local build is
ever needed, the procedure is there too
([Emergency deploy without registry access](deploy.md#emergency-deploy-without-registry-access)).
