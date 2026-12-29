# Theming: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

The dconf database must be compiled — the source file alone does
nothing until the build-time `dconf update` runs:

```bash
cat /etc/dconf/db/local.d/00-theme
ls -l /etc/dconf/db/local
```

`/etc/dconf/db/local` must exist as a compiled binary file; if it is
missing, the `dconf update` phase in `build_files/build.sh` did not run
after this feature's files landed.
