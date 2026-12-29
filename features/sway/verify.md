# Sway: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

```bash
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/waybar/config.jsonc
cat /etc/xdg/waybar/style.css
cat /etc/xdg/foot/foot.ini
```

The layered include loads `config.d/*.conf` in file-name order;
per-user overrides win on file-name collision under
`~/.config/sway/config.d/`.

## Host

On a booted host: the bar renders (Font Awesome icons present — blank
boxes mean the fontawesome pin stopped riding along), the Ayu Mirage
palette shows in waybar/rofi/dunst/foot, and a screenshot round-trip
(`grim` / `slurp`) works — that exercises the wlr portal from
[desktop-integration](../desktop-integration/README.md).
