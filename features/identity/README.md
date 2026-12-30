# Identity and login

This feature owns the login front-end and keyring behavior. User account and YubiKey enrollment are owned by `../yubikey/README.md`; GnuPG is owned by `../gnupg/README.md`.

# Login front-end

Operational summary: greetd owns VT 1 and runs tuigreet, a console
greeter. The user menu lists the `/etc/passwd` accounts, the session
picker lists `/usr/share/wayland-sessions` (Sway today, more window
managers the same way), and the YubiKey factor rides the PAM stack
greetd runs — PIN plus touch at the greeter, at swaylock and at the
console fallback, a plain touch for `sudo` and friends
([../yubikey/README.md](../yubikey/README.md)). The oo7 keyring unlocks from a TPM-sealed
per-user credential, entirely outside PAM. VT 2 and up keep the F45
kmscon console — logind's autovt wiring spawns it on demand — as the
rescue path and the console fallback.

## greetd and tuigreet

`greetd` and `tuigreet` are pinned in this feature's `feature.toml`, and
the `[services]` declaration enables `greetd.service` — which installs the
`display-manager.service` alias `graphical.target` wants — and
disables the base-enabled `kmsconvt@tty1` so the greeter takes VT 1
cleanly. The Fedora unit conflicts `getty@tty1` and `kmsconvt@tty1`
and restarts on failure (five attempts per thirty seconds); once it
gives up, VT 1 sits dark and the console fallback below is the way in.

`files/etc/greetd/config.toml` runs tuigreet on VT 1 as the
`greetd` user with the user menu, the session picker and the
`--remember` prefill. The remember features need a cache directory the
greeter user owns — the tuigreet README is explicit about this and the
Fedora package creates nothing — so the image ships the
`/var/cache/tuigreet` tmpfiles entry in this feature's `files`.

tuigreet over the graphical alternatives for one property: it relays
the PAM conversation greetd runs — the `pam_u2f` cue ("Please touch
the device") and the PIN prompt included — the way passwordless
YubiKey logins need ([../yubikey/README.md](../yubikey/README.md)). greetd runs the
conversation itself as root and relays messages over IPC, so the
factor is greeter-independent; what varies is whether a password-first
greeter can present a device-first stack sensibly. gtkgreet (also in
Fedora) stays the candidate if a graphical greeter is ever wanted;
regreet is not packaged. On the kernel console tuigreet is an ASCII
affair — the vconsole font applies, and `--theme` is the knob if the
greeter's look ever needs tuning.

## The login stacks

Three PAM files carry the YubiKey policy; nothing else is touched:

- `files/etc/pam.d/greetd` is the greetd package's
  `/usr/lib/pam.d/greetd` with one deviation: the `auth` substack
  points at `password-auth` instead of `system-auth` — the FIDO2 PIN
  variant of the factor at the greeter, the machine's entry point. The
  optional keyring-module lines the package ships (`pam_oo7` and
  friends) are skipped harmlessly — their `-` prefix is the
  module-missing escape. Keep the file byte-identical to the
  package's except the substack, and re-sync when the greetd package
  changes its original.
- `files/etc/pam.d/login` is the distribution's
  `/etc/pam.d/login` as shipped by the `util-linux` package, with the
  same one deviation. It serves the console fallback and — through
  swaylock's `auth include login` — the screen unlock: both take the
  PIN.
- The greeter session itself authenticates through the package's
  `/usr/lib/pam.d/greetd-greeter` (`pam_permit`) — untouched.
- swaylock includes `login` for authentication only and never runs
  session rules, so unlocking the screen cannot touch the keyring.

The authselect-managed stacks (`system-auth`, `password-auth`) are
day-2 host state; [YubiKey](../yubikey/README.md) owns them and the key
enrollment.

## The keyring unlock

`pam_oo7` stashed the typed password and passed it to `oo7-daemon`,
which only works when every login types the account password. With the
YubiKey factor in place the measured behavior was a locked keyring
after touch logins; the unlock is now a property of the machine rather
than of the authentication path:

- The image pins `oo7-daemon` and `oo7-portal`
  (this feature's `feature.toml`) and enables the daemon's user unit
  globally via `[services]`. The unit is also D-Bus-activated
  on `org.freedesktop.secrets`, so it comes up even without the
  enable — the enable only moves the unlock to session start, ahead of
  the first client.
- The unit ships `ImportCredential=oo7.keyring-encryption-password`
  (loaded from the user's credential store; needs systemd v258+), and
  the daemon uses that credential to unlock the session keyring at
  startup, whatever the login method was.

Per-user setup, once on each host — the credential is sealed to the
user and the machine (UID, name, machine-id in the key), so it cannot
ship in the image:

```bash
mkdir -p "${XDG_CONFIG_HOME:-~/.config}/credstore.encrypted"
systemd-ask-password -n | systemd-creds encrypt --user \
    --name=oo7.keyring-encryption-password - \
    "${XDG_CONFIG_HOME:-~/.config}/credstore.encrypted/oo7.keyring-encryption-password"
```

The typed secret is the keyring password, which no longer has to match
the login password at all. Verified on this host: right after a
passwordless YubiKey console login the daemon logs "Unlocking session
keyring with systemd credential", and the `login` collection reads
unlocked — `busctl --user get-property org.freedesktop.secrets
/org/freedesktop/secrets/collection/login
org.freedesktop.Secret.Collection Locked` → `b false`.

Trade-off, accepted: the blob is decryptable from the owning user's
context and by anyone with privileges — the same root that can read
the keyring through the daemon anyway. At rest, the boundary remains
the disk's LUKS. oo7's documentation suggests an encrypted
systemd-homed home as mitigation; that is the road this image
deliberately did not take ([../yubikey/README.md](../yubikey/README.md)).

Transition on a host that still carries the pam_oo7 setup: the two
`pam_oo7` lines in `/etc/pam.d/login` are host `/etc` state the
three-way merge preserves — remove them by hand (their `-` prefix
means leftovers would be skipped harmlessly, but the file should match
the image's). The `pam_oo7` package itself disappears with the next
`bootc upgrade`; nothing else references it. The greeter needs no
transition at all: `/etc/greetd/config.toml` and `/etc/pam.d/greetd`
are new files the deployment delivers, and `kmsconvt@tty1`'s disable
rides the image's `/etc` — the host never modified that symlink.

## The console fallback

F45's UseKmsconVTConsole change wires logind's `autovt@.service` to
`kmsconvt@.service` in the base's `/etc`, so switching to VT 2 and up
spawns the kmscon console on demand — the rescue path when the greeter
is down, and a real console for anyone who wants one. The `kmscon`
and `kmscon-freetype` pins in this feature's `feature.toml` exist for
this fallback: kmscon rides on the base shipping it (a base change
must not silently drop the console), and without the freetype engine
the console falls back to the packaged unifont and ignores its
`font-name`. `/etc/kmscon/kmscon.conf` theming
([../desktop/README.md](../desktop/README.md)) and its keyboard settings
([../desktop/README.md](../desktop/README.md)) still apply.

Starting a compositor from that console keeps the old constraint:
kmscon owns the GPU while it runs, so use
`kmscon-launch-gui start-sway` — the handoff that asks kmscon to
release the GPU; starting the compositor directly dies with
`Device or resource busy` on the DRM node. From the greeter there is
no such dance — greetd hands the VT over itself.

## Session entries

`/usr/share/wayland-sessions/*.desktop` is live metadata now: the
greeter's session picker lists it. Sway's entry comes from
`sway-config-fedora` and runs `start-sway`, which imports
`/etc/environment.d/` — the fcitx5 autostart and the theme environment
ride on that import, so a second window manager's entry should point
at a launcher doing the same (AGENTS.md records the recipe).

## Scope of /etc/vconsole.conf

`/etc/vconsole.conf` is read by `systemd-vconsole-setup` at boot and
again on udev vtcon events. Since F45 moved the VT console to kmscon —
a userspace console with XKB input that ignores this file — it covers
the early-boot window, the LUKS prompt, the `getty` fallback, and the
tuigreet greeter itself: with `kmsconvt@tty1` disabled, VT 1 renders
through the kernel console font (eurlatgr), which is why the greeter
is an ASCII affair. Its `KEYMAP` line is documented in
the desktop keyboard settings, and its `FONT` line is owned by
[../desktop/README.md](../desktop/README.md).
