# Fonts

Operational summary: this feature owns text rendering — the UI font for
Japanese text, the emoji fallback, and the vendored shell font. The
palettes that render around them are [theming](../theming/README.md)
(applications) and [sway](../sway/README.md) (the shell).

## Noto Sans CJK

The UI font: every CJK glyph on the desktop renders through it, fcitx5's
own dialogs included. No override mechanism — users install their own
font under `~/.local/share/fonts` and reference it by name.

## Emoji

`google-noto-color-emoji-fonts`: fedora-bootc ships no emoji font (only
adwaita sans/mono), so the shell (waybar, foot, dunst) would render
blank boxes without one.

## Moralerspace Argon HW

The shell font (Sway chrome, waybar, rofi, dunst, swaynag, foot, and the
kmscon console) is Moralerspace Argon HW (SIL OFL 1.1). No Fedora
package ships Moralerspace, so this feature vendors it at build time:

- `build.sh` downloads the upstream release zip, verifies it and the
  license by sha256, keeps only the Argon HW weights (the zip bundles
  all five families, ~102 MB) and installs them into
  `/usr/share/fonts/moralerspace-argon-hw/` with the license alongside.
  Both downloads are pinned so an upstream change breaks the build
  loudly instead of shipping an unverified binary.
- The fontconfig caches that make it resolvable are baked at build time
  by the global phase in `build_files/build.sh` — after this feature's
  script and after every feature's files tree, so a freshly created user
  sees the font with no per-user cache rebuild. The mechanism and the
  failure mode it prevents (fonts invisible to new users) are recorded
  in that script's comments.
- Users who prefer their own copy can still install one under
  `~/.local/share/fonts`; fontconfig prefers the user copy.

## Build pins

- `curl` and `unzip` — the download/verify/unpack tools `build.sh`
  uses. The base image ships both, but they are pinned so a base change
  cannot break the vendoring silently.
- `fontconfig` — the bake in `build_files/build.sh` calls `fc-cache`,
  and fedora-bootc ships no fontconfig at all (no GUI stack), so this
  pin is load-bearing for the build itself.

## The kernel TTY font

`/etc/vconsole.conf` sets `FONT=eurlatgr`, a kbd-misc font covering the
glyphs the kernel default font lacks — the fallback kernel TTY (early
boot, LUKS prompt, getty) cannot use fontconfig. The file itself ships
from [keyboard](../keyboard/README.md) (its `KEYMAP` line is the
primary content); the font choice is recorded here because it is a
font decision.
