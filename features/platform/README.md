# Platform baseline

Hardware and host-level services with no desktop opinion: the tuned
power-profiles compatibility pair (waybar's PPD module cycles profiles
through it), the extra kernel driver set for laptop peripherals, zram
swap defaults (the base ships zram-generator but no default
configuration — without this the machine has no swap at all), the
systemd-oomd desktop defaults, per-user resource slices for graphical
sessions, firewalld, and bolt for Thunderbolt device management.

Most of these are preset-enabled by their packages; nothing ships in
`files/`, and the per-package rationale lives as comments in
`packages.txt`. Host-specific tuning (tuned profiles, firewalld zones)
is day-2 host state under `/etc`, preserved across upgrades by the
three-way merge.
