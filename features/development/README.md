# Development

This feature owns host build tooling and the package-management/development environment: native toolchains, Nix, Flatpak and per-user shell tools.

# Native build baseline

The host-side toolchain mise-managed runtimes and vendored prebuilt
binaries assume. bootc has no ad-hoc `dnf install`, so a missing piece
stays invisible until a native build or a prebuilt binary fails — and
the only fix then is a new image build.

The target set is Python (mise/pyenv-style CPython builds), chosen in
the 2026-12 review. Measured against F45: ~97 MiB download, ~303 MiB
installed, dependencies included.

## The set

- `libatomic` — libatomic.so.1, the GCC atomic-operations runtime that
  prebuilt vendor toolchains (cross SDKs) and other-distro binaries
  link against. A proactive pin: nothing in the image requires it
  today, and nix, Flatpak and container tooling is self-contained, so
  only host-side prebuilt binaries ever need it from the image.
- `gcc`, `gcc-c++`, `make`, `patch` — the host C/C++ toolchain;
  binutils, cpp and libmpc ride with gcc, libstdc++-devel with gcc-c++,
  and nothing service-shaped rides in. rustc and node-gyp link through
  `cc`; mise python builds compile native extensions against this.
- `glibc-devel` — the userspace include set; pulls kernel-headers
  transitively. `kernel-devel` is deliberately not shipped — this host
  builds no out-of-tree kernel modules.
- `zlib-ng-compat-devel` — F45's zlib-ng carries the headers under the
  compat name (the virtual provide is zlib-devel, the name pyenv's
  docs use); noted so a future rename fails here first.
- CPython's link set: `openssl-devel` (ssl/hashlib), `readline-devel`,
  `sqlite-devel`, `bzip2-devel`, `xz-devel` (lzma), `libffi-devel`
  (ctypes), `gdbm-devel` (dbm), `libuuid-devel` (uuid), and
  `ncurses-devel` (curses; readline-devel would pull it, pinned anyway
  so a readline dep change cannot drop it).

## Deliberately out

tk-devel (tkinter), libyaml-devel (Ruby's psych — add it alongside a
Ruby set if that ever lands), the full `perl` meta (openssl-devel lets
builds link the system copy instead of compiling their own OpenSSL),
python3-pip/-devel for the system python (mise pythons carry their
own), the language RPMs themselves (mise owns runtime versions; nix
devshells stay self-contained), and gdb (day-2 nix install).

Change-specific checks (the cc smoke test and the rpm inventory) are in
[verify.md](verify.md).


# Nix package manager

Operational summary: the image ships Fedora's `nix` RPMs in multi-user
daemon mode — upstream's recommended layout, and the only one of the
three Fedora modes that carries this image's use cases end to end.
Every user on the host can use Nix without any per-user setup; nobody
needs `nixbld` group membership.

The RPMs are deliberate: Fedora's own packaging (the F44 packaging
change; flakes are on by default in its `/etc/nix/nix.conf`), not the
upstream curl or Determinate installers, so nix upgrades ride the
image's own dnf transactions with no second update channel. `nix` is
the metapackage: it requires `nix-system` (the nixbld build users,
which in turn pull `nix-filesystem`). `nix-daemon` and `nix-legacy`
are named explicitly although weak deps would bring them: the daemon
is the point of this mode and must not silently ride out through a
weak-dep change, and `nix-legacy` (`nix-shell` for `shell.nix`
projects) is load-bearing for devshell use.

The three Fedora modes, for the record, because the choice is
load-bearing on bootc:

- **Multi-user daemon** (this image): `nix` + `nix-daemon`. Builds and
  store writes go through `nix-daemon` running as root; clients talk to
  it over a socket and are untrusted by default (`trusted-users =
  root`). Needs a real `/nix`.
- **Single-user rootful** (`nix --exclude nix-daemon`): no daemon, but
  every nix-using user must join the `nixbld` group — an extra
  per-user step that contradicts the no-setup premise above.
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
   (this feature's `files/usr/lib/tmpfiles.d/nix-var.conf`) recreates
   `/nix/store` (1775 root:nixbld) and the store-internal directories
   through the mount, and the packaged `nix-filesystem.conf` /
   `nix-daemon.conf` tmpfiles rules land in the same place.

Consequences worth knowing:

- The store is system state under `/var`: it persists across
  `bootc upgrade` and `bootc rollback` alike. Rolling back swaps the
  nix binary, not the store; user profiles keep their GC roots, so
  nothing needs migrating either way.
- Store growth lives under `/var`, not inside any user's home. User
  profiles, by contrast, are per-user state at
  `~/.local/state/nix/profiles`, so collect occasionally:
  `nix profile wipe-history`, `nix store gc`.

## The daemon and SELinux

`nix-daemon.service` (wanted by `multi-user.target`) runs the daemon at
boot — the packaged README.fedora.md flow. The package also ships
`nix-daemon.socket` for socket activation; this image deliberately
enables the service instead, and the reason is SELinux:

- With the socket unit, PID 1 — `init_t`, confined — must create the
  socket file. Fedora's targeted policy has no rule for `/nix`, so the
  socket directory is `default_t`, and `init_t` may not create sockets
  there: the unit fails with `Result: resources` and an AVC
  `denied { create } ... tclass=sock_file`. Exactly this was measured
  on this host's first boot.
- The known fix is a `var_run_t` file-context rule for the socket
  directory. Shipping it inside the image cannot work, and that was
  measured too:
  `/etc/selinux/targeted/contexts/files/file_contexts.local` is
  generated by libsemanage from the semanage store (under `/var`), and
  any day-2 `semanage fcontext` run regenerates it; the /etc
  three-way merge preserves the host's copy over an image-shipped one
  (host-side semanage runs had already generated it on this host), so
  the rules never arrive. Rules that must live in that file belong to
  the host day-2, not the image.
- The service runs `nix-daemon` as root in `unconfined_service_t`; it
  creates the socket file itself inside the `default_t` directory
  (verified), and unconfined domains are not stopped by the unlabeled
  type. No policy rule is needed anywhere in the normal flow.

Everything else also runs unconfined: user shells write to and execute
the store fine. The one case that can still trip enforcing SELinux is
a systemd unit executing a `/nix/store` binary directly — it fails
with `status=203/EXEC`. If that ever comes up, fix it on the host,
where the semanage store lives:

```
sudo semanage fcontext -a -t bin_t '/nix/store(/.*)?'
sudo restorecon -R /nix/store
```

AVC triage on this host: `journalctl -b -g avc`. The image ships no
auditd and no ausearch, so the kernel prints its audit lines into the
journal; journal rotation bounds how far back the search reaches.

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
AGENTS.md is that per-user choices live in the user's
chezmoi-managed home. If home-manager ever joins, pick one owner per
file: two tools writing the same file fight on every switch.


# Flatpak

GUI applications come from Flathub rather than the image: the uBlue
base shipped flatpak, fedora-bootc does not, so this feature pins it
back in. Users add per-user remotes and installs; nothing is wired
system-side, and no default remote ships (add Flathub with
`flatpak remote-add --user --if-not-exists flathub`).


# User tools

The per-user baseline: zsh (the login shell users opt into with
`chsh`), chezmoi for dotfile management, git (required by the chezmoi
workflow but neither in the base nor a dependency of the chezmoi RPM),
and podman-compose (podman itself ships in the base).

The repository contract — the one nix's boundaries section also leans
on — is that per-user choices live in the user's chezmoi-managed home,
not in the image: plugins, dotfiles, and convenience tools beyond this
baseline are day-2 concerns.
