# Japanese keyboard layout

The layout is JP 106 (`jp106`) with Caps Lock rebound to Control
(`ctrl:nocaps`), identical on every input surface so the TTY and the
graphical session type alike. Each surface reads the setting from its
own config:

| Surface | Config | Override |
|---|---|---|
| Sway | `/etc/sway/config.d/10-keyboard.conf` (`xkb_layout`/`xkb_model`/`xkb_options`) | `~/.config/sway/config.d/10-keyboard.conf` |
| X11 / XWayland | `/etc/X11/xorg.conf.d/00-keyboard.conf` | per host: edit the file |
| kmscon console (VT 2+ fallback) | `xkb-*` in `/etc/kmscon/kmscon.conf` | per host: edit the file and restart `kmsconvt@ttyX` ([../login/README.md](../login/README.md)) |
| Kernel TTY (early boot, LUKS prompt, getty fallback) | `KEYMAP=jp106-nocaps` in `/etc/vconsole.conf` | per host: edit the file (localed rewrites it when the console keymap is changed from the desktop) |

## The custom TTY keymap

`files/usr/lib/kbd/keymaps/legacy/i386/qwerty/jp106-nocaps.map`
derives the layout from kbd-misc's `jp106` by an include plus one
keycode rebinding:

```
include "jp106.map.gz"
keycode 58 = Control
```

The placement is load-bearing. `loadkeys` resolves `include` against
the exact filename in the including file's directory — bare names are
searched only in the include-fragment directories and never resolve —
so the include must carry the `.gz` suffix and the map must sit next to
the `jp106.map.gz` it derives from. The bare-name lookup in
`/etc/vconsole.conf` reaches this directory the same way it finds
`jp106` itself. `kbd-misc` is pinned in this feature's `packages.txt`, and
a future kbd data relocation breaks `loadkeys -b jp106-nocaps` (the
container check in [verify.md](verify.md)) loudly instead
of the console silently reverting to the default layout.

## Precedence notes

- `loadkeys` has no effect on kmscon: it is a userspace console reading
  XKB from its own config, not the kernel keymap.
- The `xkb-*` pins in `kmscon.conf` supersede kmscon's localectl
  listener (which follows `/etc/X11/xorg.conf.d/` on hosts without
  them).
- Kernel-cmdline `vconsole.*` arguments outrank `/etc/vconsole.conf`,
  and hosts installed with Anaconda carry a stale `vconsole.keymap=`
  karg from the original install — if the fallback TTY ignores the
  file, check `/proc/cmdline`.
