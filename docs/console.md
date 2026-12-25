# Console login

Operational summary: there is no display manager. The F45 base ships
kmscon and enables `kmsconvt@tty1` from its own `/etc`, so the image
needs no `display-manager.service` and no enable call of its own;
`getty@tty1` is the unit's built-in `OnFailure` fallback. The console
runs `/bin/login`, and the image extends that stack with two `pam_oo7`
lines so the entered password also unlocks the user's oo7 keyring.
Sway starts from the console as `kmscon-launch-gui start-sway` — the
handoff that asks kmscon to release the GPU is mandatory; starting the
compositor directly dies with `Device or resource busy` on the DRM
node. A login-time session picker over such launchers is future work.

## The unit and its config

`kmscon` and `kmscon-freetype` are pinned in
`build_files/packages.txt`: the whole login flow rides on the base
shipping them. The unit's `ExecStart` passes only `--vt` and
`--no-switchvt`, so every setting in `/etc/kmscon/kmscon.conf` is
live. Per-host override: edit the file; kmscon rereads it when
`kmsconvt@ttyX` restarts. The file's keyboard settings are covered in
[japanese-keyboard.md](japanese-keyboard.md), its palette and font in
[theming.md](theming.md).

## The login stack

`system_files/etc/pam.d/login` is the distribution's `/etc/pam.d/login`
as shipped by the `util-linux` package, with three deviations: the
`auth` substack points at `password-auth` instead of `system-auth`, and
two lines took over from the retired greeter's stack — greetd's RPM
shipped them in `/usr/lib/pam.d/greetd`, and nothing else delivers the
login password to the user's oo7 keyring daemon:

- `-auth optional pam_oo7.so` stashes the entered password;
- `-session optional pam_oo7.so auto_start` forwards it, unlocking the
  Secret Service at console login.

The substack swap carries the YubiKey policy: the console login — and
swaylock, which includes this stack — authenticates through
`password-auth`, whose `pam_u2f` line requires the FIDO2 PIN, while
everything else (`sudo`, `su`, `vlock`…) includes `system-auth` and
stays touch-only. The stacks themselves are day-2 host state managed
by authselect; [users.md](users.md) owns them and the key enrollment.

swaylock includes this stack for authentication only and never runs
the session rules, so unlocking the screen cannot touch the keyring.
Keep everything except the substack swap and the two `pam_oo7` lines
byte-identical to the distribution file so upgrades stay diffable;
re-sync when the `util-linux` package changes the original.

## Scope of /etc/vconsole.conf

`/etc/vconsole.conf` is read by `systemd-vconsole-setup` at boot and
again on udev vtcon events. Since F45 moved the VT console to kmscon —
a userspace console with XKB input that ignores this file — it covers
the early-boot window before kmscon takes the VT, the LUKS prompt, and
the `getty` fallback. Its `KEYMAP` line is documented in
[japanese-keyboard.md](japanese-keyboard.md), its `FONT` line in
[theming.md](theming.md).
