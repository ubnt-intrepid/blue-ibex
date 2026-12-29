# YubiKey

This feature owns YubiKey packages and host-side PAM/PIV/OpenPGP enrollment. Login integration is owned by `../identity/README.md`, and GnuPG pinentry is owned by `../gnupg/README.md`.

# User creation and YubiKey login

Operational summary: interactive users on a deployed host are classic
accounts — `useradd`, home under `/var/home` (the base ships `/home`
as a symlink to it), records in `/etc/passwd`. The login factor is a
YubiKey through `pam_u2f`: PIN plus touch at the greeter, swaylock and
the console fallback, a plain touch for `sudo` and friends, the
password always as the fallback. The image ships the tools
(`pam-u2f`, `pamu2fcfg`) and the routes into the factor — the PAM
files of the greeter and the login stack ([../identity/README.md](../identity/README.md)); the
authselect wiring and the key mapping are day-2 host state under
`/etc`.

## Design

| Choice | Rationale |
|---|---|
| Classic `useradd` accounts, not systemd-homed | homed was judged premature: with the host's full-disk LUKS, per-user storage buys no at-rest protection, and it costs a host-side fcontext rule pair, a `restorecon` per created user, and userdb-only records invisible to everything that greps `/etc/passwd`. Classic accounts resolve everywhere. |
| `pam_u2f`, not homed's FIDO2 or `pam_yubico` | The stock module for exactly this: a FIDO2 presence assertion proves possession of the token with no secret exchange. `sufficient` keeps the password as a working fallback; nothing here needs the challenge-response machinery. |
| `local` as the profile base, not Fedora's default `sssd` | The image removes the sssd stack (`features/host-base/packages-remove.txt`); the default profile would manage PAM for a service that does not exist. |
| A custom profile copy, not `authselect enable-feature` on a stock one | The stock `with-pam-u2f` line is fixed at `pam_u2f.so cue` — authselect features take no parameters. The central authfile and the PIN requirement are edits to the profile's own templates. |
| Central authfile `/etc/u2f_mappings/u2f_keys` | Enrollment is a root operation, and the factor must not live inside data a user could re-provision. pam_u2f(8) warns against authfiles in encrypted homes — the mapping must be readable before login — and absolute paths are opened as root, which is what makes a pre-authentication read of an `/etc` file work. |
| PIN at the greeter, swaylock and the console fallback, touch elsewhere | The entry points take the extra step: the pam_u2f cue and PIN prompt arrive as PAM messages, which tuigreet relays at the greeter and which the console fallback rendered under kmscon — verified on this host, and the stack is the same `password-auth` either way. `sudo`, `su`, `chsh`, `vlock` stay at a touch so the PIN is not retyped all day. The split rides on `/etc/pam.d/greetd` and `/etc/pam.d/login`, whose auth substacks point at `password-auth` ([../identity/README.md](../identity/README.md)). |
| `cue` on both lines | pam_u2f prints a "touch the device" prompt; without it a waiting touch reads as a hang. |

Deliberately not chosen:

- `with-pam-u2f-2fa` (password **and** key) — the console would
  collect both every time. The feature line sits ready in the profile
  if the threat model ever changes.
- `nouserok` — unnecessary: a user missing from the authfile fails the
  `sufficient` line and falls straight through to the password.
- `with-fingerprint` — `fprintd-pam` ships in the image, but no host
  enables it; one authselect command away if ever wanted.

## One-time host setup

Recreate from this record (the profile is a copy of `local` with two
edited template lines and one nsswitch change):

```bash
sudo authselect create-profile custom-u2f -b local
# In /etc/authselect/custom/custom-u2f/, on the
# `auth sufficient pam_u2f.so cue` line (the with-pam-u2f one):
# - system-auth and password-auth: add authfile=/etc/u2f_mappings/u2f_keys
# - password-auth additionally: pinverification=1
# nsswitch.conf: hardcode altfiles into the passwd/group lines (below)
sudo mkdir -p /etc/u2f_mappings
sudo authselect select custom/custom-u2f with-pam-u2f
```

`select` turns `/etc/pam.d/system-auth`, `/etc/pam.d/password-auth`
and `/etc/nsswitch.conf` into symlinks into `/etc/authselect/` and
writes the generated stacks there. All of it is `/etc` state, which
bootc's three-way merge preserves across upgrades — the mechanism
[../development/README.md](../development/README.md) records Nix and the semanage store. Shipping the wiring
in the image would not work anyway: a fresh host has no selected
profile until someone runs authselect on it, and the authfile must
hold this host's enrolled keys.

The `altfiles` hardcoding: this base keeps system users in
`/usr/lib/passwd` and `/usr/lib/group` (the ostree layout), so
passwd/group lookups need the altfiles module. The stock profiles gate
it behind `with-altfiles`; here it is unconditional because the base
always qualifies.

## Creating a user

```bash
sudo useradd -m -s /bin/zsh <name>
sudo passwd <name>                   # the fallback factor
```

- The home lands under `/var/home/<name>`. `/etc/skel` seeds it,
  including the fcitx5/SKK profile ([../desktop/README.md](../desktop/README.md)); dotfiles
  are the user's chezmoi concern.
- Enroll the user's YubiKey next; until then they log in with the
  password alone.

## Enrolling a YubiKey

```bash
sudo pamu2fcfg -u <name> >> /etc/u2f_mappings/u2f_keys
```

- One line per user; pam_u2f(8) documents the format. Enroll a spare
  token as an additional credential on the same line (`pamu2fcfg -n`
  prints just the credential part for appending) so a lost primary
  does not lock anyone out.
- The file holds key handles and public keys only — the private half
  never leaves the token — so root:root 0644 is fine. It is plain
  `etc_t`, and the whole path produces no AVCs under enforcing
  SELinux (verified on this host: zero denials on the boot the setup
  was measured on).
- The credential binds to the host name (origin `pam://<hostname>` by
  default); re-enroll if the host is ever renamed.

## Login behavior

- Greeter (greetd → tuigreet on VT 1): the user menu lists the
  `/etc/passwd` accounts, the session picker the wayland-sessions. The
  stack is the same `password-auth` the console fallback measured: the
  cue and PIN prompts arrive as PAM messages the greeter relays,
  touch completes the login, and with no token inserted the module
  fails silently into the password prompt. The greeter path itself
  lands with the next deploy — its cue and PIN rendering is the one
  thing left to verify.
- Console fallback (VT 2 and up, kmscon → `/bin/login`): measured on
  this host — the cue and PIN prompts render on the console; touch,
  and the audit trail records `grantors=pam_u2f`. With no suitable
  token plugged in, the module's token detection fails silently and
  the password prompt appears immediately.
- swaylock unlocks through the same `password-auth` stack, via the
  login file it includes: PIN plus touch, or the password
  ([../identity/README.md](../identity/README.md)).
- `sudo`, `su`, `chsh`, `vlock` include `system-auth`: touch only.
- Keyring: unlocked when `oo7-daemon` starts, from a TPM-sealed
  per-user credential rather than anything the login provides — a
  token login types no password, so no PAM stash exists to miss. The
  mechanism, setup and trade-off: [identity](../identity/README.md).
- Users without an enrolled key never see a u2f prompt; the
  `sufficient` line just falls through.

## Image integration (future)

The image could pre-wire the factor: ship the custom profile under
`files/etc/authselect/custom/custom-u2f/` and run
`authselect select custom/custom-u2f with-pam-u2f` in
`build_files/build.sh`. That edits `/etc/pam.d` at build time, which
bootc merges onto the host — the caveat the retired homed plan
recorded, so it needs a container-build validation first. The
authfile and enrollment stay host-side either way.

## Boundaries

- The image's part is the packages (this feature's `packages.txt`) and
  the PAM files' substacks ([../identity/README.md](../identity/README.md)); everything here is
  host-side.
- `opensc`, `gnupg2-scdaemon` and the `pcsc-lite-ccid` reader driver
  ship for the same tokens' other interfaces (PIV, OpenPGP); none is
  wired into login. `pam_yubico` (challenge-response) is no longer
  shipped — nothing used it. The uBlue base carried the first two;
  fedora-bootc ships none of them, so they are plain pins now.
- The `pcsc-lite-ccid` pin is load-bearing for the tokens' other
  interfaces: pcscd itself rides in via yubikey-manager's pyscard
  dependency, but without the CCID driver it saw no readers — opensc's
  tools and ykman's piv/openpgp subcommands could not reach the key,
  while scdaemon (built-in CCID support, no pcscd) worked all along.
  Pinning the driver closes that gap.
- AVC triage if something misbehaves: `journalctl -b -g avc` — no auditd
  runs on this image, so the kernel's audit lines land in the journal
  and there is no ausearch ([../development/README.md](../development/README.md) records Nix/SELinux mechanisms).
