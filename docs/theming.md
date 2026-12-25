# Theming

Operational summary: applications render Breeze Dark across toolkits,
while the compositor shell (waybar, rofi, dunst, swaylock, swaynag,
foot) deliberately runs a second, smaller palette, **Ayu Mirage**
(`#242936` background, `#ffcc66` accent), matching foot's built-in
`ayu-mirage` terminal theme. Per-user overrides always win: every
mechanism below has a user-level equivalent.

This document is the map of which mechanism serves which consumer. The
files themselves live in `system_files/` without commentary, so this is
also where their rationale lives.

| Consumers | Mechanism | User override |
|---|---|---|
| GTK3 apps | `/etc/gtk-3.0/settings.ini` | `~/.config/gtk-3.0/settings.ini` |
| GTK4 apps | `/etc/gtk-4.0/settings.ini` (non-libadwaita only) + dark color-scheme | `~/.config/gtk-4.0/settings.ini` |
| libadwaita apps (nautilus) | color-scheme from the settings above | same |
| Flatpak GTK apps | dconf system defaults (`/etc/dconf/db/local.d/00-theme`) served by the xdg-desktop-portal-gtk settings backend | `gsettings set org.gnome.desktop.interface <key> <value>` |
| Qt 6 apps (fcitx5-configtool, lxqt-policykit) | `QT_QPA_PLATFORMTHEME=qt6ct` + `/etc/xdg/qt6ct/qt6ct.conf` | `~/.config/qt6ct/qt6ct.conf` (seeded from the system copy on first launch; edit with the `qt6ct` GUI) |
| Cursor (Sway, X11/XWayland, Qt) | `XCURSOR_THEME`/`XCURSOR_SIZE` from `/etc/environment.d/91-theme.conf` | `~/.config/environment.d/` |
| Sway chrome (wallpaper, gaps, borders, palette) | `/etc/sway/config.d/20-appearance.conf` via the layered include | `~/.config/sway/config.d/` |
| waybar | `/etc/xdg/waybar/{config.jsonc,style.css}` | `~/.config/waybar/` |
| rofi | `/etc/xdg/rofi.rasi` — rofi searches the bare `rofi.rasi` under each XDG_CONFIG_DIRS entry (glib fallback `/etc/xdg`), not a `rofi/` subdirectory; loaded only when no user config exists | `~/.config/rofi/config.rasi` |
| dunst | `/etc/xdg/dunst/dunstrc` (Papirus icons via recursive lookup) | `~/.config/dunst/dunstrc` |
| swaylock / swaynag | `/etc/swaylock/config`, `/etc/swaynag/config` | `~/.config/{swaylock,swaynag}/config` |
| foot | `/etc/xdg/foot/foot.ini` (ayu-mirage + Moralerspace Argon HW) | `~/.config/foot/foot.ini` |
| kmscon console (VT 2+ fallback) | `/etc/kmscon/kmscon.conf` — Ayu Mirage palette + Moralerspace Argon HW; the unit and its override mechanics in [login.md](login.md) | per host: edit the file; kmscon rereads it when `kmsconvt@ttyX` restarts |
| Fallback kernel TTY (early boot, LUKS prompt, getty) | `FONT=eurlatgr` in `/etc/vconsole.conf` | per host: edit the file |

Notes:

- `gtk-theme-name` does not affect libadwaita apps; those follow the
  color-scheme, which is why it is set to dark explicitly. Breeze's
  GTK4 CSS only styles non-libadwaita GTK4 apps.
- The Qt palette (`/usr/share/qt6ct/colors/breeze-dark.conf`) is mapped
  from KDE's `BreezeDark.colors` (plasma-breeze-common): colors are
  `#AARRGGBB` in `QPalette::ColorRole` order, the Light/Midlight/Dark/
  Mid bevel shades are derived from the Breeze Dark button color
  (#292c30) since `BreezeDark.colors` does not define them, and Qt 6.6+
  adds the Accent role automatically (= Highlight). Qt apps render with
  Fusion + that palette instead of pulling in the KF6 stack that the
  real Breeze Qt style would require.
- The Breeze cursor directory is named `breeze_cursors` (display name
  "Breeze Dark", white cursors for dark backgrounds).
- sway 1.12 has no `corner_radius`/`shadows`, so windows keep square
  corners; rounding is expressed by the waybar, rofi and dunst panels
  instead.
- waybar's `power-profiles-daemon` module keeps working even though the
  host runs tuned: the `tuned-ppd` compatibility daemon owns the PPD
  D-Bus names, and clicking the module cycles profiles.
- waybar's `mpris` module is hidden while nothing is playing and
  follows the active player through playerctld (D-Bus activated); left
  click toggles play/pause, middle and right click skip tracks.
- The kmscon palette mirrors `/usr/share/foot/themes/ayu-mirage`
  one-to-one: slot `black`..`light-grey` are the theme's `regular0-7`,
  `dark-grey`..`white` the `bright0-7` (values in `kmscon.conf` are
  decimal where the theme lists hex). The theme inverts the bright
  greys on purpose — `dark-grey` (bright0) is the near-white `#fcfcfc`,
  `white` (bright7) the comment grey `#5c6166` — and foot renders that
  same convention, so keep the mirror exact rather than "fixing" it or
  the console drifts from the terminal. Two renderer asymmetries are
  expected and not the mapping's fault: libtsm maps bold + colors 0-7
  to the bright slot (bold ls colors show brightN on the console while
  foot shows regularN), and colors 16-255 come from libtsm's stock
  xterm cube/ramp, matching foot's non-themed behavior.
- kmscon renders through `font-engine=freetype` (the `kmscon-freetype`
  pin; without it the console falls back to the packaged unifont and
  `font-name` is ignored). Moralerspace Argon HW resolves through the
  fontconfig caches baked at build time, and covers the kana/kanji an
  ASCII-only console could not.
- The fallback kernel TTY cannot use fontconfig, so
  `/etc/vconsole.conf` sets `FONT=eurlatgr`, a kbd-misc font covering
  the glyphs the kernel default font lacks.
- The Moralerspace Argon HW font (SIL OFL 1.1) used across the shell is
  downloaded and sha256-pinned by `build_files/build.sh`; the license
  ships alongside the font in `/usr/share/fonts/moralerspace-argon-hw/`.
