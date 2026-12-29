# Host hardware

This feature owns laptop hardware support and host-level networking, audio, graphics, power and firmware-adjacent services.

# Platform baseline

Hardware and host-level services with no desktop opinion: the tuned
power-profiles compatibility pair (waybar's PPD module cycles profiles
through it), the extra kernel driver set for laptop peripherals, zram
swap defaults (the base ships zram-generator but no default
configuration — without this the machine has no swap at all), the
systemd-oomd desktop defaults, per-user resource slices for graphical
sessions, firewalld, and bolt for Thunderbolt device management.

Most of these are preset-enabled by their packages; nothing ships in
`files/`, and host-specific tuning (tuned profiles, firewalld zones)
is day-2 host state under `/etc`, preserved across upgrades by the
three-way merge.


# Graphics drivers

The Mesa stack: `mesa-dri-drivers` (OpenGL) and `mesa-vulkan-drivers`
(Vulkan) for this host's AMD graphics. The kernel-side driver
(amdgpu) and its firmware ship in the fedora-bootc base already; the
initramfs deliberately carries none of this — plymouth renders on
simpledrm and native KMS takes over in the real root (see
[host base](../host-base/README.md)).


# Wi-Fi

fedora-bootc ships no wireless userspace at all — no NetworkManager wifi
plugin, no supplicant, no regulatory database. This feature pins them
back in. The host radio (Realtek RTL8852BE) is covered by the stock
rtw89_8852be driver and by realtek-firmware, which the base already
ships, so no driver package belongs here.

Connection state is host-side (NetworkManager profiles under
`/etc/NetworkManager/system-connections`, preserved by the three-way
merge); editing from the console is nmtui
by this feature's host hardware inventory.


# Audio

The PipeWire stack: fedora-bootc ships no audio at all, so this feature
pins the daemons themselves plus the tools around them. No system-side
configuration ships: the wireplumber stock configuration handles this
hardware, and per-user routing preferences persist under
`~/.config/pipewire/` (or wireplumber's own config dirs) automatically.

## Package pins

- `pipewire`, `wireplumber`, `pipewire-pulseaudio`, `pipewire-alsa` —
  the session needs the daemons themselves. pavucontrol and blueman
  (desktop) pull most of the stack in transitively, but transitive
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
