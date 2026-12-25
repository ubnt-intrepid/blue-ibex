# Console login

Operational summary: there is no display manager. The F45 base ships
kmscon and enables `kmsconvt@tty1` from its own `/etc`, so the image
needs no `display-manager.service` and no enable call of its own;
`getty@tty1` is the unit's built-in `OnFailure` fallback. The console
runs `/bin/login`; the image's one edit to that stack is the auth
substack (below), and the keyring unlocks outside PAM entirely, from a
TPM-sealed per-user credential (the keyring section below). Sway
starts from the console as `kmscon-launch-gui start-sway` — the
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
as shipped by the `util-linux` package, with one deviation: the `auth`
substack points at `password-auth` instead of `system-auth`.

The swap carries the YubiKey policy: the console login — and swaylock,
which includes this stack — authenticates through `password-auth`,
whose `pam_u2f` line requires the FIDO2 PIN, while everything else
(`sudo`, `su`, `vlock`…) includes `system-auth` and stays touch-only.
The stacks themselves are day-2 host state managed by authselect;
[users.md](users.md) owns them and the key enrollment.

The file used to carry two `pam_oo7` lines on top of that — they took
over from the retired greeter's stack and delivered the typed login
password to the oo7 keyring daemon. They are gone: a YubiKey login
types no password ([users.md](users.md)), so half the logins had
nothing to deliver, and the keyring unlock moved out of PAM entirely
(next section). Keep the file byte-identical to the distribution file
except the substack swap, so upgrades stay diffable; re-sync when the
`util-linux` package changes the original. swaylock includes this
stack for authentication only, so unlocking the screen never touches
the keyring.

## The keyring unlock

`pam_oo7` stashed the typed password and passed it to `oo7-daemon`,
which only works when every login types the account password. With the
YubiKey factor in place the measured behavior was a locked keyring
after touch logins; the unlock is now a property of the machine rather
than of the authentication path:

- The image pins `oo7-daemon` and `oo7-portal`
  (`build_files/packages.txt`) and enables the daemon's user unit
  globally in `build_files/build.sh`. The unit is also D-Bus-activated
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
deliberately did not take ([users.md](users.md)).

Transition on a host that still carries the pam_oo7 setup: the two
`pam_oo7` lines in `/etc/pam.d/login` are host `/etc` state the
three-way merge preserves — remove them by hand (their `-` prefix
means leftovers would be skipped harmlessly, but the file should match
the image's). The `pam_oo7` package itself disappears with the next
`bootc upgrade`; nothing else references it.

## Scope of /etc/vconsole.conf

`/etc/vconsole.conf` is read by `systemd-vconsole-setup` at boot and
again on udev vtcon events. Since F45 moved the VT console to kmscon —
a userspace console with XKB input that ignores this file — it covers
the early-boot window before kmscon takes the VT, the LUKS prompt, and
the `getty` fallback. Its `KEYMAP` line is documented in
[japanese-keyboard.md](japanese-keyboard.md), its `FONT` line in
[theming.md](theming.md).
