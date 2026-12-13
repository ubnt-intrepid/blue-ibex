# Theming

Operational summary: applications render Breeze Dark across toolkits,
while the compositor shell (waybar, rofi, dunst, swaylock, swaynag,
foot) deliberately runs a second, smaller palette, **Ayu Mirage**
(`#242936` background, `#ffcc66` accent), matching foot's built-in
`ayu-mirage` terminal theme. Per-user overrides always win: every
mechanism below has a user-level equivalent.

This document is the map of which mechanism serves which consumer. The
files themselves live in `system_files/` and open with header comments
covering their own details; consult them before editing.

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

Notes:

- `gtk-theme-name` does not affect libadwaita apps; those follow the
  color-scheme, which is why it is set to dark explicitly. Breeze's
  GTK4 CSS only styles non-libadwaita GTK4 apps.
- The Qt palette (`/usr/share/qt6ct/colors/breeze-dark.conf`) is mapped
  from KDE's `BreezeDark.colors` (plasma-breeze-common) — Qt apps render
  with Fusion + that palette instead of pulling in the KF6 stack that
  the real Breeze Qt style would require.
- The Breeze cursor directory is named `breeze_cursors` (display name
  "Breeze Dark", white cursors for dark backgrounds).
- sway 1.12 has no `corner_radius`/`shadows`, so windows keep square
  corners; rounding is expressed by the waybar, rofi and dunst panels
  instead.
- waybar's `power-profiles-daemon` module keeps working even though the
  host runs tuned: the `tuned-ppd` compatibility daemon owns the PPD
  D-Bus names, and clicking the module cycles profiles.
- The Moralerspace Argon HW font (SIL OFL 1.1) used across the shell is
  downloaded and sha256-pinned by `build_files/build.sh`; the license
  ships alongside the font in `/usr/share/fonts/moralerspace-argon-hw/`.
