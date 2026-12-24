# Display profiles (kanshi)

Operational summary: the image ships kanshi, but wires nothing.
Display profiles are a day-2 host operation: the user writes
`~/.config/kanshi/config` and enables the shipped user unit explicitly.
Until that is done, sway's own output handling applies — preferred
modes and automatic arrangement, evaluated only at startup, with no
reaction to hotplug. That hotplug gap is why kanshi is in the stack.

## Why the image ships it unwired

- kanshi reads only `$XDG_CONFIG_HOME/kanshi/config`; there is no
  `/etc/xdg` fallback, so there is no system-default file to ship in
  `system_files/` in the first place.
- It exits with an error when no configuration exists, and the shipped
  user unit restarts on failure — enabling it system-wide would leave a
  restart-looping failed unit for every user who has not written
  profiles yet.
- Profiles are host-specific: which outputs exist and how they sit is a
  property of the machine and its dock, not of the image.

The package pin and this rationale are also recorded at the kanshi
entry in `build_files/packages.txt`.

## Day-2 activation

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

## Sample configuration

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
