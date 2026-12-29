# Theming (applications)

Operational summary: applications render **Breeze Dark** across
toolkits. The compositor shell — waybar, rofi, dunst, swaylock,
swaynag, foot, the kmscon console — deliberately runs a second, smaller
palette, **Ayu Mirage**, which is [sway's story](../sway/README.md);
this feature owns how non-shell applications look. Per-user overrides
always win: every mechanism below has a user-level equivalent.

This document is the map of which mechanism serves which consumer. The
files themselves live in this feature's `files/` without commentary, so
this is also where their rationale lives.

| Consumers | Mechanism | User override |
|---|---|---|
| GTK3 apps | `/etc/gtk-3.0/settings.ini` | `~/.config/gtk-3.0/settings.ini` |
| GTK4 apps | `/etc/gtk-4.0/settings.ini` (non-libadwaita only) + dark color-scheme | `~/.config/gtk-4.0/settings.ini` |
| libadwaita apps (nautilus) | color-scheme from the settings above | same |
| Flatpak GTK apps | dconf system defaults (`/etc/dconf/db/local.d/00-theme`) served by the xdg-desktop-portal-gtk settings backend | `gsettings set org.gnome.desktop.interface <key> <value>` |
| Qt 6 apps (fcitx5-configtool, lxqt-policykit) | `QT_QPA_PLATFORMTHEME=qt6ct` + `/etc/xdg/qt6ct/qt6ct.conf` | `~/.config/qt6ct/qt6ct.conf` (seeded from the system copy on first launch; edit with the `qt6ct` GUI) |
| Cursor (Sway, X11/XWayland, Qt) | `XCURSOR_THEME`/`XCURSOR_SIZE` from `/etc/environment.d/91-theme.conf` | `~/.config/environment.d/` |

The dconf database under `/etc/dconf/db/local.d/` is compiled at build
time (`dconf update` in `build_files/build.sh`); source edits therefore
need a rebuild, not just a file copy.

Notes:

- breeze-gtk-gtk3/gtk4 pull `breeze-gtk-common` (the theme assets) with
  them; the GTK2 subpackage is deliberately not installed.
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
- Icons for applications are Papirus (`papirus-icon-theme`); dunst
  resolves them through the same name. The shell's own icon font
  (Font Awesome, for waybar modules) is [sway's pin](../sway/README.md).

Fonts — Noto Sans CJK as the UI font, the emoji fallback — are
[fonts' story](../fonts/README.md), not this feature's.
