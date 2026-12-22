# Nix package manager

Operational summary: the image ships Fedora's `nix` RPMs in multi-user
daemon mode — upstream's recommended layout, and the only one of the
three Fedora modes that carries this image's use cases end to end.
Every user on the host can use Nix without any per-user setup, which
pairs with the day-2 homed users ([homed.md](homed.md)); nobody needs
`nixbld` group membership.

The three Fedora modes, for the record, because the choice is
load-bearing on bootc:

- **Multi-user daemon** (this image): `nix` + `nix-daemon`. Builds and
  store writes go through `nix-daemon` running as root; clients talk to
  it over a socket and are untrusted by default (`trusted-users =
  root`). Needs a real `/nix`.
- **Single-user rootful** (`nix --exclude nix-daemon`): no daemon, but
  every nix-using user must join the `nixbld` group — an extra
  per-user step the homed flow would have to grow.
- **Rootless** (`nix-core` alone): store under
  `~/.local/share/nix/root`, no `/nix` at all. Tempting on bootc, but
  verified the hard way: with a chroot store `nix profile add` fails
  outright (`cannot read directory "/nix/store/..."` — the profile
  machinery resolves store paths outside the namespace that maps the
  store onto `/nix`), and the packaged README says the same in one
  line. `nix run`/`nix shell`/`nix develop` work; the profile
  workflow this image wants does not.

## Where /nix lives on bootc

composefs mounts the root filesystem read-only, and `/` is not state,
so a persistent toplevel `/nix` cannot exist. The store lives in
`/var/nix` and is bind-mounted onto `/nix` at boot:

1. `var-nix.service` (oneshot, `DefaultDependencies=no`) creates
   `/var/nix`, early enough to precede `local-fs.target`.
2. `nix.mount` binds `/var/nix` onto `/nix`, wanted by
   `local-fs.target`. The mountpoint `/nix` itself comes from the
   RPM: `nix-filesystem`'s tmpfiles rule creates it during the image
   build, and the image's `/nix` content is shadowed by the mount by
   design.
3. After the mount, tmpfiles rebuild the skeleton the RPM had placed
   in the image's `/nix`: `nix-var.conf`
   (`system_files/usr/lib/tmpfiles.d/nix-var.conf`) recreates
   `/nix/store` (1775 root:nixbld) and the store-internal directories
   through the mount, and the packaged `nix-filesystem.conf` /
   `nix-daemon.conf` tmpfiles rules land in the same place.

Consequences worth knowing:

- The store is system state under `/var`: it persists across
  `bootc upgrade` and `bootc rollback` alike. Rolling back swaps the
  nix binary, not the store; user profiles keep their GC roots, so
  nothing needs migrating either way.
- Store growth lives under `/var`, not inside a user's homed image.
  User profiles, by contrast, are per-user state at
  `~/.local/state/nix/profiles` — inside the homed image — so collect
  occasionally: `nix profile wipe-history`, `nix store gc`.

## The socket and SELinux

`nix-daemon.socket` (wanted by `sockets.target`) is enabled instead of
the service: systemd creates the socket and `nix-daemon` starts on the
first client connect. The socket unit's `RequiresMountsFor=/nix/store`
orders it after `nix.mount`, and its `ConditionPathIsReadWrite` on the
socket directory keeps it from starting on a broken mount.

SELinux has no policy for `/nix`, and `systemd` — running as `init_t`
— may not create a socket file in a directory whose type nothing
describes. A stock enforcing install dies exactly there:
`nix-daemon.socket` fails with `Result: resources` and an AVC
`denied { create } ... tclass=sock_file` (note: plain
`ausearch -m AVC` can miss it; `ausearch --input-logs -m AVC` finds
it). The fix is one persistent file-context rule, shipped as
`system_files/etc/selinux/targeted/contexts/files/file_contexts.local`:

```
/nix/var/nix/daemon-socket(/.*)?   system_u:object_r:var_run_t:s0
/var/nix/var/nix/daemon-socket(/.*)?   system_u:object_r:var_run_t:s0
```

`var_run_t` is the type the policy already grants `init_t` for runtime
sockets. Both path forms are listed because the tmpfiles rule that
creates the directory runs on the mounted path (`/nix/...`) while
host-side tooling (`restorecon`, `matchpathcon`) may be pointed at the
backing path (`/var/nix/...`). tmpfiles labels new directories from
the file-context database, so the rule applies at creation time and no
restorecon step is needed.

Escape hatches:

- A systemd unit executing a `/nix/store` binary directly fails with
  `status=203/EXEC` under enforcing (interactive shells run unconfined
  and never see this). If a unit ever needs it:
  `sudo semanage fcontext -a -t bin_t '/nix/store(/.*)?'` and
  `sudo restorecon -R /nix/store`.
- Day-2 `semanage fcontext` commands append to the same shipped
  `file_contexts.local`; the /etc three-way merge keeps both sides.
- Everything else on this host keeps working unconfined: user shells
  and the daemon itself write and execute the store fine without
  further labels.

## First use per user

Nothing to set up: the console login shell sources
`/etc/profile.d/nix-daemon.sh`, which puts `~/.nix-profile/bin` and
`/nix/var/nix/profiles/default/bin` in front of the system PATH
(`nix profile` entries land in `~/.local/state/nix/profiles`, with
`~/.nix-profile` pointing at them). Check the wiring:

```console
$ nix store info
Store URL: daemon
```

Flakes and the new CLI are on by default (`experimental-features` in
the packaged `/etc/nix/nix.conf`), `nixpkgs` resolves through the
system registry pin (`/etc/nix/registry.json`) so no channel setup is
needed, and downloads trust Fedora's CA bundle. The day-to-day:

- One-shot, nothing kept: `nix run nixpkgs#hello`
- A throwaway shell with packages: `nix shell nixpkgs#jq`
- Project devshells: `nix develop` (flake-based) — the main use case —
  plus `nix-shell` for older `shell.nix` projects (`nix-legacy`)
- Permanent user tools: `nix profile add nixpkgs#lazydocker`, then
  `nix profile rollback / remove / upgrade --all`

Config override paths: `/etc/nix/nix.conf` is /etc state — image
updates keep local edits through the three-way merge; per-user
overrides go in `~/.config/nix/nix.conf`. Only root is trusted by
default, so adding substituters is a root decision (`trusted-users`);
plain users can install but not re-point the store.

## Boundaries

Dotfiles stay chezmoi-owned — the repository contract in
`build_files/packages.txt` is that per-user choices live in the user's
chezmoi-managed home. If home-manager ever joins, pick one owner per
file: two tools writing the same file fight on every switch.
