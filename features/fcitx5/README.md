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
