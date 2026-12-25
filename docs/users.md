# User creation and YubiKey login

Operational summary: interactive users on a deployed host are classic
accounts — `useradd`, home under `/var/home` (the base ships `/home`
as a symlink to it), records in `/etc/passwd`. The login factor is a
YubiKey through `pam_u2f`: PIN plus touch at the console and at
swaylock, a plain touch for `sudo` and friends, the password always as
the fallback. The image ships the tools (`pam-u2f`, `pamu2fcfg`) and
the console login's route into the factor — its auth substack
([console.md](console.md)); the authselect wiring and the key mapping
are day-2 host state under `/etc`.

## Design

| Choice | Rationale |
|---|---|
| Classic `useradd` accounts, not systemd-homed | homed was judged premature: with the host's full-disk LUKS, per-user storage buys no at-rest protection, and it costs a host-side fcontext rule pair, a `restorecon` per created user, and userdb-only records invisible to everything that greps `/etc/passwd`. Classic accounts resolve everywhere. |
| `pam_u2f`, not homed's FIDO2 or `pam_yubico` | The stock module for exactly this: a FIDO2 presence assertion proves possession of the token with no secret exchange. `sufficient` keeps the password as a working fallback; nothing here needs the challenge-response machinery. |
| `local` as the profile base, not Fedora's default `sssd` | The image removes the sssd stack (`build_files/packages-remove.txt`); the default profile would manage PAM for a service that does not exist. |
| A custom profile copy, not `authselect enable-feature` on a stock one | The stock `with-pam-u2f` line is fixed at `pam_u2f.so cue` — authselect features take no parameters. The central authfile and the PIN requirement are edits to the profile's own templates. |
| Central authfile `/etc/u2f_mappings/u2f_keys` | Enrollment is a root operation, and the factor must not live inside data a user could re-provision. pam_u2f(8) warns against authfiles in encrypted homes — the mapping must be readable before login — and absolute paths are opened as root, which is what makes a pre-authentication read of an `/etc` file work. |
| PIN at the console and swaylock, touch elsewhere | The console is the machine's entry point and takes the extra step — PIN prompts render fine on kmscon, verified on this host. `sudo`, `su`, `chsh`, `vlock` stay at a touch so the PIN is not retyped all day. The split rides on the image's `/etc/pam.d/login`, whose auth substack points at `password-auth` ([console.md](console.md)). |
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
[nix.md](nix.md) records for the semanage store. Shipping the wiring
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
  including the fcitx5/SKK profile ([fcitx.md](fcitx.md)); dotfiles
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

- Console (kmscon → `/bin/login`): with the key inserted, the cue and
  PIN prompts render on the console; touch, and the audit trail
  records `grantors=pam_u2f`. With no suitable token plugged in, the
  module's token detection fails silently and the password prompt
  appears immediately.
- swaylock unlocks through the same `password-auth` stack: PIN plus
  touch, or the password ([console.md](console.md)).
- `sudo`, `su`, `chsh`, `vlock` include `system-auth`: touch only.
- Keyring: a login by token types no password, so `pam_oo7` has
  nothing to stash and the oo7 keyring stays locked — the first
  Secret Service use prompts for it (the journal shows the unlock
  request seconds after a touch login). A password login keeps the
  automatic unlock. Choose per login: fast entry, or keyring ready.
- Users without an enrolled key never see a u2f prompt; the
  `sufficient` line just falls through.

## Image integration (future)

The image could pre-wire the factor: ship the custom profile under
`system_files/etc/authselect/custom/custom-u2f/` and run
`authselect select custom/custom-u2f with-pam-u2f` in
`build_files/build.sh`. That edits `/etc/pam.d` at build time, which
bootc merges onto the host — the caveat the retired homed plan
recorded, so it needs a container-build validation first. The
authfile and enrollment stay host-side either way.

## Boundaries

- The image's part is the packages (`build_files/packages.txt`) and
  the login file's substack ([console.md](console.md)); everything
  here is host-side.
- `pam_yubico`, `opensc`, `gnupg2-scdaemon` ship for the same tokens'
  other interfaces (challenge-response, PIV, OpenPGP); none is wired
  into login.
- AVC triage if something misbehaves: `ausearch --input-logs -m AVC
  -ts recent` ([nix.md](nix.md) records why the plain form can miss
  entries).
