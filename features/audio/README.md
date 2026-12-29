# Audio

The PipeWire stack: fedora-bootc ships no audio at all, so this feature
pins the daemons themselves (pipewire, wireplumber, the pulseaudio and
alsa compatibility bridges) plus the UCM topology configs for non-HDA
audio paths such as AMD ACP microphones. `pulseaudio-utils` carries the
console-side `pactl`; `pavucontrol` is the volume GUI.

Package rationale and the transitively-pulled nuance are recorded as
comments in `packages.txt`. No system-side configuration ships: the
wireplumber stock configuration handles this hardware, and per-user
routing preferences persist under `~/.config/pipewire/` (or wireplumber's
own config dirs) automatically.
