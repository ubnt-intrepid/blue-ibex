# GnuPG pinentry

gpg-agent's compiled-in default is `/usr/bin/pinentry`, Fedora's flavor
chooser script, whose only Wayland-aware branch execs pinentry-gnome3 —
whose GCR prompter this image does not run (the Secret Service is oo7,
not gnome-keyring), so prompts under Sway silently degraded to gnome3's
built-in curses mode. Flavor selection is deliberate now:

- `files/etc/gnupg/gpg-agent.conf` — the system-wide GnuPG 2.4
  mechanism, read before `~/.gnupg/gpg-agent.conf` (which still
  overrides it per user) — points `pinentry-program` at
  `/usr/libexec/pinentry-ibex`.
- `files/usr/libexec/pinentry-ibex` is a wrapper that execs
  pinentry-qt when `WAYLAND_DISPLAY` is set — gpg-agent forwards it,
  with `XDG_SESSION_TYPE` and `QT_IM_MODULE`, from the calling client —
  and defers to the stock chooser otherwise: ssh and the console keep
  the curses fallback, and the chooser's `PINENTRY_BINARY` override
  stays in force.
- `pinentry-qt` is the only GUI flavor left on F45 (gtk2 is retired;
  tty and emacs are console-side); its Qt6/KF6/libsecret hard deps are
  all already shipped, and it renders natively on Wayland.

The full rationale (including why the base `pinentry` package must stay
— the flavor hard-requires the chooser and the curses binary) is the
comment block in `packages.txt`. The YubiKeys' OpenPGP/scdaemon side is
[users'](../users/README.md) story.
