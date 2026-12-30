# Desktop

This feature owns the graphical desktop, including Sway shell, application theming, fonts, keyboard and input, portal integration and optional GUI helpers.

# Sway shell

Operational summary: this feature owns the shell — the Sway session
stack and everything that renders around it — under a second, smaller
palette, **Ayu Mirage** (`#242936` background, `#ffcc66` accent),
matching foot's built-in `ayu-mirage` terminal theme. Applications
render Breeze Dark instead; that half is the application theming section below.
Per-user overrides always win: every mechanism below has a user-level
equivalent.

## The session

`sway` rides on Fedora's recommended configuration (`sway-config-fedora`)
with its layered `/etc/sway/config.d/` includes; `sway-systemd` provides
the XDG autostart handling the fcitx5 entry relies on
([fcitx5](README.md)). The session entry comes from
`sway-config-fedora` under `/usr/share/wayland-sessions/` and runs
`start-sway`, which imports `/etc/environment.d/` — the fcitx5 autostart
and the theme environment ride on that import. The greeter lists that
directory, which is what makes the window manager a login-time choice
([login](../identity/README.md)); a second window manager ships as its own
feature with an equivalent launcher (AGENTS.md records the recipe).

## The shell look

| Consumers | Mechanism | User override |
|---|---|---|
| Sway chrome (wallpaper, gaps, borders, palette) | `/etc/sway/config.d/20-appearance.conf` via the layered include | `~/.config/sway/config.d/` |
| waybar | `/etc/xdg/waybar/{config.jsonc,style.css}` | `~/.config/waybar/` |
| rofi | `/etc/xdg/rofi.rasi` — rofi searches the bare `rofi.rasi` under each XDG_CONFIG_DIRS entry (glib fallback `/etc/xdg`), not a `rofi/` subdirectory; loaded only when no user config exists | `~/.config/rofi/config.rasi` |
| dunst | `/etc/xdg/dunst/dunstrc` (Papirus icons via recursive lookup) | `~/.config/dunst/dunstrc` |
| swaylock / swaynag | `/etc/swaylock/config`, `/etc/swaynag/config` | `~/.config/{swaylock,swaynag}/config` |
| foot | `/etc/xdg/foot/foot.ini` (ayu-mirage + Moralerspace Argon HW) | `~/.config/foot/foot.ini` |
| kmscon console (VT 2+ fallback) | `/etc/kmscon/kmscon.conf` — the file ships from [identity](../identity/README.md) (the console is login's component); its palette and font are this story | per host: edit the file; kmscon rereads it when `kmsconvt@ttyX` restarts |

Notes:

- sway 1.12 has no `corner_radius`/`shadows`, so windows keep square
  corners; rounding is expressed by the waybar, rofi and dunst panels
  instead.
- waybar's `power-profiles-daemon` module keeps working even though the
  host runs tuned: the `tuned-ppd` compatibility daemon owns the PPD
  D-Bus names, and clicking the module cycles profiles.
- waybar's `mpris` module is hidden while nothing is playing and
  follows the active player through playerctld (D-Bus activated, from
  this feature's `playerctl` pin); left click toggles play/pause, middle
  and right click skip tracks.
- The kmscon palette mirrors `/usr/share/foot/themes/ayu-mirage`
  one-to-one: slot `black`..`light-grey` are the theme's `regular0-7`,
  `dark-grey`..`white` the `bright0-7` (values in `kmscon.conf` are
  decimal where the theme lists hex). The theme inverts the bright
  greys on purpose — `dark-grey` (bright0) is the near-white `#fcfcfc`,
  `white` (bright7) is the comment grey `#5c6166` — and foot renders that
  same convention, so keep the mirror exact rather than "fixing" it or
  the console drifts from the terminal. Two renderer asymmetries are
  expected and not the mapping's fault: libtsm maps bold + colors 0-7
  to the bright slot (bold ls colors show brightN on the console while
  foot shows regularN), and colors 16-255 come from libtsm's stock
  xterm cube/ramp, matching foot's non-themed behavior.
- kmscon renders through `font-engine=freetype` (the `kmscon-freetype`
  pin in [identity](../identity/README.md); without it the console falls back
  to the packaged unifont and `font-name` is ignored). Moralerspace
  Argon HW resolves through the fontconfig caches baked at build time,
  and covers the kana/kanji an ASCII-only console could not — the font
  itself is the desktop fonts pin.
- The shell's icon font (Font Awesome 7 Solid) is pinned in this
  feature's `feature.toml`, referenced by name in
  `/etc/xdg/waybar/style.css`.

## Display profiles (kanshi)

Operational summary: the image ships kanshi, but wires nothing.
Display profiles are a day-2 host operation: the user writes
`~/.config/kanshi/config` and enables the shipped user unit explicitly.
Until that is done, sway's own output handling applies — preferred
modes and automatic arrangement, evaluated only at startup, with no
reaction to hotplug. That hotplug gap is why kanshi is in the stack.

Why the image ships it unwired:

- kanshi reads only `$XDG_CONFIG_HOME/kanshi/config`; there is no
  `/etc/xdg` fallback, so there is no system-default file to ship in a
  feature's `files/` in the first place.
- It exits with an error when no configuration exists, and the shipped
  user unit restarts on failure — enabling it system-wide would leave a
  restart-looping failed unit for every user who has not written
  profiles yet.
- Profiles are host-specific: which outputs exist and how they sit is a
  property of the machine and its dock, not of the image.

Day-2 activation:

1. Write `~/.config/kanshi/config` — output names come from `wlr-randr`
   or `swaymsg -t get_outputs`. Sample below.
2. `systemctl --user enable --now kanshi.service`. The unit is wanted
   by `graphical-session.target`, so it starts with any graphical
   session under any window manager, and stops with it.
3. `kanshictl status` to confirm the active profile, then unplug and
   replug the external output once to watch the switch.

Once kanshi owns output placement, keep static `output` directives out
of the sway configuration: sway applies them only at startup and
reload and never reacts to hotplug, so a second source of placement
drifts from the first. The config file and the unit symlink under
`~/.config/systemd/user/` are ordinary user files — candidates for the
chezmoi-managed dotfiles like any other per-user choice.

Profiles are evaluated in order; the first one whose outputs are all
connected wins, so the dual profile must precede the laptop fallback:

```
profile dual {
	output eDP-1 position 0,0
	output HDMI-A-1 position 1920,0
}

profile laptop {
	output eDP-1 position 0,0
}
```

`kanshictl` knows `status`, `switch <profile>` and `reload`; further
output directives (`mode`, `scale`, `transform`, `disable`) are in
kanshi(5).


# Theming (applications)

Operational summary: applications render **Breeze Dark** across
toolkits. The compositor shell — waybar, rofi, dunst, swaylock,
swaynag, foot, the kmscon console — deliberately runs a second, smaller
palette, **Ayu Mirage**, which is the Sway shell section above;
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
time (`dconf update` in `build_files/build.py`); source edits therefore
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
  (Font Awesome, for waybar modules) is this feature's pin.

Fonts — Noto Sans CJK as the UI font, the emoji fallback — are
the desktop font story, not the application-theme section.


# Fonts

Operational summary: this feature owns text rendering — the UI font for
Japanese text, the emoji fallback, and the vendored shell font. The
palettes that render around them are the application-theming section
and the Sway shell section above.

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
  by the global phase in `build_files/build.py` — after this feature's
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
- `fontconfig` — the bake in `build_files/build.py` calls `fc-cache`,
  and fedora-bootc ships no fontconfig at all (no GUI stack), so this
  pin is load-bearing for the build itself.

## The kernel TTY font

`/etc/vconsole.conf` sets `FONT=eurlatgr`, a kbd-misc font covering the
glyphs the kernel default font lacks — the fallback kernel TTY (early
boot, LUKS prompt, getty) cannot use fontconfig. The file itself ships
from this feature's keyboard configuration (its `KEYMAP` line is the
primary content); the font choice is recorded here because it is a
font decision.


# Japanese keyboard layout

The layout is JP 106 (`jp106`) with Caps Lock rebound to Control
(`ctrl:nocaps`), identical on every input surface so the TTY and the
graphical session type alike. Each surface reads the setting from its
own config:

| Surface | Config | Override |
|---|---|---|
| Sway | `/etc/sway/config.d/10-keyboard.conf` (`xkb_layout`/`xkb_model`/`xkb_options`) | `~/.config/sway/config.d/10-keyboard.conf` |
| X11 / XWayland | `/etc/X11/xorg.conf.d/00-keyboard.conf` | per host: edit the file |
| kmscon console (VT 2+ fallback) | `xkb-*` in `/etc/kmscon/kmscon.conf` | per host: edit the file and restart `kmsconvt@ttyX` ([../identity/README.md](../identity/README.md)) |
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
`jp106` itself. `kbd-misc` is pinned in this feature's `feature.toml`, and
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


# fcitx5 + SKK

Operational summary: the image ships `fcitx5` with the SKK engine,
starts it automatically with the graphical session, and pre-selects SKK
as the default input method for newly created users. The toggle key is
Ctrl+Space. Existing users must configure fcitx5 once (below).

## How fcitx5 starts

- fcitx5 launches through an XDG autostart entry shipped in
  `files/etc/xdg/autostart/org.fcitx.Fcitx5.desktop`, processed
  by Sway's `sway-systemd` integration. A second window manager must
  provide an equivalent autostart path, or fcitx5 never starts in its
  session.
- The packaged `fcitx5-autostart` is deliberately not installed: its
  `/etc/profile.d` script exports the legacy `GTK_IM_MODULE`, which is
  discouraged on Wayland (see the environment section below for what
  is set instead).

## Input-method environment

`/etc/environment.d/90-fcitx5.conf` exports a minimal variable set.
Wayland-native GTK3/4 and Qt 6.7+ clients use the compositor's
text-input protocol, so no toolkit IM module is needed for them; the
variables keep every other client working:

- `XMODIFIERS=@im=fcitx` — X11 / XWayland clients (XIM).
- `QT_IM_MODULE=fcitx` — fallback for Qt 5 and Qt < 6.8: they only
  support text-input-v2 on Wayland, which some compositors (including
  Sway) do not provide.
- `QT_IM_MODULES=wayland;fcitx` — Qt 6.7+ prefers the native Wayland
  text-input protocol; this takes precedence over `QT_IM_MODULE` when
  both are set.

Deliberately **not** set:

- `GTK_IM_MODULE` — GTK3/4 use Wayland text-input natively; setting it
  can force the Fcitx module and cause candidate-window issues.
- `INPUT_METHOD` — legacy variable not needed with the above.
- `SDL_IM_MODULE` — SDL2 on Wayland does not need it; its X11 build
  uses XIM.

## New and existing users

`/etc/skel/.config/fcitx5/profile` pre-selects SKK and is copied when
a user is created. It is only copied at creation time, so existing
users configure the input method once:

```bash
fcitx5-configtool   # add "SKK" and make it the default
```

or copy the skeleton profile and re-login:

```bash
install -Dm644 /etc/skel/.config/fcitx5/profile ~/.config/fcitx5/profile
```

## Locale data

fedora-bootc ships only `glibc-minimal-langpack`; the uBlue base
carried `glibc-all-langpacks`. `ja_JP.UTF-8` is the working locale for
the desktop, but hosts switched over from an anaconda install keep
`LANG=en_US.UTF-8` in `/etc/locale.conf`, and without `en_US.utf8`
present `setlocale()` fails process-wide (foot: "invalid locale,
falling back to 'C-UTF-8'"). Both langpacks ship so either
locale.conf choice works.


# Desktop integration

The compositor-independent glue a graphical session needs regardless of
which window manager runs it: the notification library (dunst, in sway,
is the renderer), polkit plus the LXQt authentication agent for GUI
privilege prompts, wl-clipboard, XDG user directories, Xwayland for
legacy X11 clients, the gvfs backends (with udisks2 riding along), and
the desktop portal backends — gtk for the compositor-agnostic
interfaces (file chooser, settings), wlr for screenshot and screencast
on wlroots compositors.

A second window manager outside the wlroots family would need its own
portal backend added here (and its own session stack; AGENTS.md records
the recipe). No system-side configuration ships — the packaged defaults
are correct, and per-user portal settings take effect through the usual
desktop mechanisms.


# GUI helpers

Compositor-independent GUI utilities — the removable tail of the
desktop: delete this feature (or a line in it) and the image gets
leaner with nothing else to unwind.

- `blueman` — Bluetooth device management.
- `nautilus` — the file manager; rides on the gvfs stack
  (desktop portal and clipboard integration), which
  brings udisks2 with it.
- `network-manager-applet` + `nm-connection-editor` — the tray applet
  and its connection editing dialogs, pairing with nmtui from
  the network manager applet in this feature.
- `pavucontrol` belongs to [host-hardware](../host-hardware/README.md) — it is the volume
  GUI, not a generic helper.


# Quickshell (on trial)

Quickshell ships for experimentation only: nothing in the image uses it
yet — no session wiring and no system config ship with it. The packages
are here so users can experiment from the running Sway session:
`qs -c <name>` with a config under `~/.config/quickshell/<name>/`.

The F45 package is a pre-1.0 git snapshot (0.2.1^git20260209) and
upstream promises API breaks before 1.0; configs written against the
latest upstream docs (v0.3.x) may need adjusting. Ending the trial is
deleting this feature directory — the optionality is the point of it
being its own feature.

The QML module packages follow upstream's install recommendations:
`qt6-qt5compat` for gaussian-blur effects (MultiEffect suffices for
most panels), `qt6-qtimageformats` for WEBP and other less common
image formats, and `qt6-qtmultimedia` for media playback / album art
in shell components (it pulls the ffmpeg-free stack and qt6-qtquick3d;
the whole block adds about 57 MiB installed, dependencies included).
`qt6-qtsvg` is a hard dependency of quickshell itself and needs no
line in `feature.toml`.
