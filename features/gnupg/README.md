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
  tty and emacs are console-side). Its Qt6/KF6/libsecret hard deps are
  all already shipped, so the pin adds about 220 KiB, and it renders
  natively on Wayland — F45's qt6-qtbase-gui carries the libqwayland
  platform plugin itself, so there is no qt6-qtwayland line (that
  package is quickshell's compositor half).
- The base `pinentry` package must stay unremoved: the flavor
  hard-requires it (the chooser and the curses binary), so neither can
  ride out through gnupg2's weak dep on it.

One cosmetic gap, accepted: `QT_QPA_PLATFORMTHEME` is not among the
forwarded variables, so the Breeze Dark palette reaches the prompt only
when the agent inherited the session environment.

The YubiKeys' OpenPGP/scdaemon side is
[YubiKey](../yubikey/README.md) story.
