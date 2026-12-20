# User creation with systemd-homed

Operational summary: interactive users on a deployed host are created with
`homectl` instead of `useradd`. Each home is a btrfs subvolume under
`/var/home/$USER.homedir`, bind-mounted at `/home/$USER` while the user is
logged in, and the account authenticates with a YubiKey (FIDO2
`hmac-secret`) plus a mandatory backup password. SELinux stays enforcing;
the host-side cost is two `semanage fcontext` rules once, plus one
`restorecon` per created user.

Everything below is a day-2 operation on the deployed host. The image does
not enable homed yet; see "Image integration" at the end.

## Design

| Choice | Rationale |
|---|---|
| `--storage=subvolume` | The host already has full-disk LUKS encryption; per-user LUKS2 would add a second crypto layer for no at-rest gain. homed's own `DefaultStorage=` logic picks subvolume in exactly this situation (encrypted backing device + btrfs). |
| YubiKey via homed FIDO2, not pam-u2f | `--fido2-device` binds the token to the *account secret* (hmac-secret with a per-user salt stored in the user record), so login and home unlock are one step. This works with unencrypted storage: the token-derived secret authenticates the record itself. pam-u2f can be retired once this setup is stable. |
| SELinux unchanged (enforcing) | The merged fedora-selinux homed policy (`systemd_homed_t` and friends) works under enforcing. Only file-context rules and a post-create relabel are added (below). |

What subvolume storage deliberately does not provide (LUKS-only features,
accepted trade-offs):

- No `homectl lock` / suspend-locking, and `pam_systemd_home`'s `suspend=`
  would require a system-context re-authentication screen that neither
  the console login nor swaylock provides anyway, so it stays off
  (default).
- No portable `.home` image, no `--disk-size` allocation, auto-grow, or
  rebalance; the subvolume shares the filesystem (btrfs qgroups could cap
  it later if ever needed).
- At-rest confidentiality is the disk LUKS's job. While a user is logged
  in, the home is visible to the system like any standard Linux home.

Note on fprintd: a fingerprint still authenticates the session, but the
home unlock requires the password or token, so fingerprint-only logins are
no longer possible.

## One-time host setup

```bash
sudo systemctl enable --now systemd-homed.service
sudo authselect enable-feature with-systemd-homed

# NSS must resolve homed's synthesized records (Fedora default):
grep -E '^(passwd|group)' /etc/nsswitch.conf   # both should list systemd

# Local file-context rules, once per host (persisted under /etc):
sudo semanage fcontext -a -t user_home_dir_t '/var/home/[^/]+\.homedir'
sudo semanage fcontext -a -t user_home_t '/var/home/[^/]+\.homedir(/.*)?'
```

Why nothing else is needed:

- **The console login requires no extra wiring.** kmscon runs
  `/bin/login`, whose stack includes `system-auth`, so the authselect
  feature propagates to the console login automatically. The image ships
  `/etc/pam.d/login` only to add the pam_oo7 keyring lines on top of the
  distribution file (see `system_files/etc/pam.d/login`); re-sync that
  copy when the setup package changes the original.
- **The fcontext rules are load-bearing.** homed performs no SELinux
  labeling itself ([systemd#30580](https://github.com/systemd/systemd/issues/30580)),
  and a freshly created btrfs subvolume root (always inode 256) carries no
  label. Without a relabel, `login` (`local_login_t`) is denied `search` on
  the mount root and logins fail with "Permission denied" under enforcing.
  The rules map the source paths onto the same types as `/home`, so
  `restorecon` labels the subvolume root `user_home_dir_t` and its
  contents `user_home_t`, and future full relabels keep those types.
- Prefer these explicit rules over a global
  `semanage fcontext -a -e /home /var/home`: the blanket equivalence drags
  every classic home under `/var/home` into `/home` relabel semantics and
  conflicts with any pre-existing rule under that path.

## Creating a user

```bash
sudo homectl create <name> \
    --storage=subvolume \
    --shell=/bin/zsh \
    --skel=/etc/skel \
    --fido2-device=auto --fido2-with-client-pin=yes

sudo restorecon -vFR /var/home/<name>.homedir
```

Notes:

- A password is always collected: homed requires it as the backup secret.
  `--recovery-key=yes` is optional; with unencrypted storage it is an
  alternate login secret rather than data-loss insurance (root can always
  run `homectl passwd <name>`).
- The FIDO2 token must implement `hmac-secret` (YubiKey 5 series does).
  `--fido2-device=auto` requires exactly one suitable token plugged in;
  use `--fido2-device=list` to enumerate.
- **The relabel must target the source path.** While the home is
  inactive, `/home/<name>` does not exist — it is the bind mount created
  at login — so `restorecon /home/<name>` fails with "No such file or
  directory". `/var/home/<name>.homedir` is the real object. Equivalent
  alternative that activates the home first (it will ask for the token
  PIN): `sudo homectl with <name> -- restorecon -vFR /home/<name>`.
- Skip `--disk-size`: meaningless for subvolume storage.

Verify before handing the account over:

```bash
homectl inspect <name>
ls -lZd /var/home/<name>.homedir        # → system_u:object_r:user_home_dir_t:s0
sudo journalctl -k --grep 'avc:.*denied' # expect only the known noise below
```

## Login behavior

- Console login (kmscon): username, password, then the token PIN (+
  touch) for the home unlock. PAM prompts render fine on the kmscon
  console. Both TTY and console logins have been verified under
  enforcing on this setup.
- The home is bind-mounted at `/home/$USER` on first login (`nosuid`,
  `nodev` by default) and unmounted after the last session ends.
- Such users exist only in the userdb, not `/etc/passwd` (UID range
  60001–60513): `id`, `getent`, and `userdbctl` see them; scripts that
  grep `/etc/passwd` do not.
- Skeleton seeding from `/etc/skel` applies as with `useradd` (including
  the fcitx5/SKK profile); per-user dotfiles are the user's chezmoi
  concern, exactly as for classic users.

## Known non-fatal AVCs

Login-time denials on the `io.systemd.NamespaceResource` socket
(`local_login_t` / `systemd_homed_t` reading
`systemd_nsresourced_runtime_t:sock_file`) are expected: the connection
fails and the userdb fallback path works, so logins succeed. This is the
same family of userdb socket-connection allows that was fixed for other
userdb sockets in selinux-policy for F42
([bugzilla 2365799](https://bugzilla.redhat.com/show_bug.cgi?id=2365799));
treat it as harmless audit noise.

## Migrating an existing classic user (not yet exercised here)

`homectl` refuses accounts that already exist in `/etc/passwd`, and on
this layout `/home/<name>` resolves to the classic home directory, so the
bind mount would shadow it. Migration therefore means moving the old home
aside, deleting the classic account, creating the homed user, and copying
data back:

```bash
# from a root TTY (not as the migrating user), after backing up:
sudo mv /var/home/<name> /var/home/<name>.pre-homed
sudo userdel <name>                       # passwd/group entry only
# create the homed user as above, then as the new user:
rsync -a /var/home/<name>.pre-homed/ ~/
chezmoi init --apply <dotfiles-repo>
# after verification: sudo rm -rf /var/home/<name>.pre-homed
```

## Image integration (future)

Enabling homed is currently host-side state. Once this proves stable, move
the service and PAM wiring into the image so a fresh deployment is ready:

- `systemctl enable systemd-homed.service` in `build_files/build.sh`;
- `authselect enable-feature with-systemd-homed` at build time
  (to be validated in a container build — it edits `/etc/pam.d`, which
  bootc merges onto the host);
- optionally add `policycoreutils-python-utils` to
  `build_files/packages.txt` so future AVC investigations do not
  require a rebuild.

Per-user steps (create + relabel) stay host-side either way, and the
fcontext rules remain host-local state under `/etc`.
