# Keyboard: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

```bash
cat /etc/vconsole.conf
loadkeys -b jp106-nocaps >/dev/null && echo keymap-ok
```

A future kbd data relocation breaks `loadkeys -b jp106-nocaps` loudly
instead of the console silently reverting to the default layout — the
include-suffix and directory-placement details are in the README.

## Host

On a booted host, verify each input surface from the README's table:
the kmscon console (VT 2+) types jp106 with Caps as Control, the Sway
session likewise, and the early-boot kernel TTY (LUKS prompt) uses the
custom keymap. If the fallback TTY ignores `/etc/vconsole.conf`, check
`/proc/cmdline` for a stale `vconsole.keymap=` karg from the original
install.
