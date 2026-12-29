# Sway shell

Operational summary: this feature owns the shell — the Sway session
stack and everything that renders around it — under a second, smaller
palette, **Ayu Mirage** (`#242936` background, `#ffcc66` accent),
matching foot's built-in `ayu-mirage` terminal theme. Applications
render Breeze Dark instead; that half is [theming's story](../theming/README.md).
Per-user overrides always win: every mechanism below has a user-level
equivalent.

## The session

`sway` rides on Fedora's recommended configuration (`sway-config-fedora`)
with its layered `/etc/sway/config.d/` includes; `sway-systemd` provides
the XDG autostart handling the fcitx5 entry relies on
([fcitx5](../fcitx5/README.md)). The session entry comes from
`sway-config-fedora` under `/usr/share/wayland-sessions/` and runs
`start-sway`, which imports `/etc/environment.d/` — the fcitx5 autostart
and the theme environment ride on that import. The greeter lists that
directory, which is what makes the window manager a login-time choice
([login](../login/README.md)); a second window manager ships as its own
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
| kmscon console (VT 2+ fallback) | `/etc/kmscon/kmscon.conf` — the file ships from [login](../login/README.md) (the console is login's component); its palette and font are this story | per host: edit the file; kmscon rereads it when `kmsconvt@ttyX` restarts |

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
  pin in [login](../login/README.md); without it the console falls back
  to the packaged unifont and `font-name` is ignored). Moralerspace
  Argon HW resolves through the fontconfig caches baked at build time,
  and covers the kana/kanji an ASCII-only console could not — the font
  itself is [fonts' pin](../fonts/README.md).
- The shell's icon font (Font Awesome 7 Solid) is pinned in this
  feature's `packages.txt`, referenced by name in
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
