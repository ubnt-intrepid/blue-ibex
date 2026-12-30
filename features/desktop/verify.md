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
# Sway: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

```bash
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/waybar/config.jsonc
cat /etc/xdg/waybar/style.css
cat /etc/xdg/foot/foot.ini
```

The layered include loads `config.d/*.conf` in file-name order;
per-user overrides win on file-name collision under
`~/.config/sway/config.d/`.

## Host

On a booted host: the bar renders (Font Awesome icons present — blank
boxes mean the fontawesome pin stopped riding along), the Ayu Mirage
palette shows in waybar/rofi/dunst/foot, and a screenshot round-trip
(`grim` / `slurp`) works — that exercises the wlr portal from
[desktop-integration](README.md).
