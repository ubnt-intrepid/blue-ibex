# Fonts: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

The vendored font must be resolvable through the *shipped* fontconfig
caches — not a cache rebuilt for the fresh user. The trick: normalize
the font directory mtimes to what a deployed checkout reads (0), then
ask a throwaway HOME:

```bash
ls -l /usr/share/fonts/moralerspace-argon-hw/
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
```

If the grep comes back empty, the build-time bake in
`build_files/build.sh` ran before the last font content landed — see
the phase-order contract in that script's header.
