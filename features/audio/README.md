# Audio

The PipeWire stack: fedora-bootc ships no audio at all, so this feature
pins the daemons themselves plus the tools around them. No system-side
configuration ships: the wireplumber stock configuration handles this
hardware, and per-user routing preferences persist under
`~/.config/pipewire/` (or wireplumber's own config dirs) automatically.

## Package pins

- `pipewire`, `wireplumber`, `pipewire-pulseaudio`, `pipewire-alsa` —
  the session needs the daemons themselves. pavucontrol and blueman
  (gui-helpers) pull most of the stack in transitively, but transitive
  pulls can silently ride out through a dep change, so the daemons are
  pinned explicitly.
- `alsa-ucm` — UCM topology configs for non-HDA audio paths (e.g. AMD
  ACP microphones); the uBlue base carried this, so it stays for
  on-board mic parity.
- `pulseaudio-utils` — pactl and friends: the console-side volume
  control, and the CLI behind pavucontrol's sibling uses. Grouped here
  rather than with the GUI helpers because it serves the headless
  path too.
- `pavucontrol` — the volume control GUI; pairs with the stack above.
