# Japanese input: fcitx5 + SKK

Operational summary: the image ships `fcitx5` with the SKK engine,
starts it automatically with the graphical session, and pre-selects SKK
as the default input method for newly created users. The toggle key is
Ctrl+Space. Existing users must configure fcitx5 once (below).

## How fcitx5 starts

- fcitx5 launches through an XDG autostart entry shipped in
  `system_files/etc/xdg/autostart/org.fcitx.Fcitx5.desktop`, processed
  by Sway's `sway-systemd` integration. A second window manager must
  provide an equivalent autostart path, or fcitx5 never starts in its
  session.
- The packaged `fcitx5-autostart` is deliberately not installed: its
  `/etc/profile.d` script exports the legacy `GTK_IM_MODULE`. See the
  comment in `build_files/packages.txt`.

## Input-method environment

`/etc/environment.d/90-fcitx5.conf` sets a minimal variable set; the
header comment in that file is the authoritative explanation. In
brief: GTK3/4 use Wayland's native text-input protocol
(`GTK_IM_MODULE` stays unset), Qt 6.7+ prefers Wayland text-input via
`QT_IM_MODULES`, and `XMODIFIERS` / `QT_IM_MODULE` keep X11/XWayland
and older Qt clients working.

## New and existing users

`/etc/skel/.config/fcitx5/profile` pre-selects SKK and is copied when
a user is created — for classic `useradd` and homed users alike
([homed.md](homed.md)). It is only copied at creation time, so
existing users configure the input method once:

```bash
fcitx5-configtool   # add "SKK" and make it the default
```

or copy the skeleton profile and re-login:

```bash
install -Dm644 /etc/skel/.config/fcitx5/profile ~/.config/fcitx5/profile
```
