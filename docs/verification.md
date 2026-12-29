# Local verification

CI is the canonical build path; a local build exists to verify a
change before pushing. Build the image, run the container checks
against it, then — after deploying — the host checks. The rules for
working on this repository live in [AGENTS.md](../AGENTS.md); this
document is the checklist.

## Build

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.

## Container checks

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash
```

The general package inventory is intentionally not repeated here. Each
change should prove the behavior it modifies: build-time assertions cover
initramfs and package-manager deltas, while only the affected host
surface belongs in the relevant change-specific check below.

## Change-specific container checks

Run these only when changing the named area.

### Packages or package removal

```bash
# Verify only the package or set whose behavior is changing.
rpm -q sway foot waybar  # replace with the package names under test
```

For package removals, also verify the corresponding leave-in or absent
behavior on a booted host. The package inventory in
`build_files/packages.txt` and `build_files/packages-remove.txt` is the
source of truth; do not maintain a historical inventory here.

For the host native-build baseline:

```bash
rpm -q libatomic gcc gcc-c++ make patch glibc-devel openssl-devel \
    zlib-ng-compat-devel readline-devel sqlite-devel bzip2-devel \
    xz-devel libffi-devel gdbm-devel libuuid-devel ncurses-devel
echo 'int main(void){return 0;}' | cc -x c - -o /tmp/cc-smoke \
    && /tmp/cc-smoke \
    && echo cc-ok
```

### Login, PAM, or YubiKey

```bash
rpm -q greetd tuigreet pam-u2f pamu2fcfg
systemctl is-enabled greetd.service
systemctl is-enabled kmsconvt@tty1.service
grep 'substack *password-auth' /etc/pam.d/greetd /etc/pam.d/login
! grep pam_oo7 /etc/pam.d/login
cat /etc/greetd/config.toml
cat /usr/lib/tmpfiles.d/tuigreet.conf
```

See [login.md](login.md) and [users.md](users.md) for the host-side
PAM, enrollment, keyring and console checks.

### Fonts or theming

```bash
ls -l /usr/share/fonts/moralerspace-argon-hw/
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
cat /etc/dconf/db/local.d/00-theme
ls -l /etc/dconf/db/local
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/foot/foot.ini
```

### Nix

```bash
rpm -q nix nix-daemon nix-legacy
systemctl is-enabled nix.mount var-nix.service nix-daemon.service
```

Then run `nix store info` and the SELinux/PATH checks from [nix.md](nix.md)
on a booted host.

### Japanese keyboard or kmscon

```bash
cat /etc/vconsole.conf
loadkeys -b jp106-nocaps >/dev/null && echo keymap-ok
cat /etc/kmscon/kmscon.conf
```

## Host checks

The console login and hardware checks require a booted host. Run only
the subsection relevant to the change.

### Login and YubiKey

For login or authentication changes:

```bash
systemctl status greetd.service                    # active, tuigreet on VT 1
# The greeter is the verification point for the YubiKey factor's UX
# (docs/users.md): pick the user, and the pam_u2f cue and PIN prompt
# must render inside tuigreet; touch completes the login with no
# password typed.
# The fallback console: Ctrl-Alt-F2 spawns the kmscon console (logind
# autovt). It must render the Ayu Mirage background (#242936, not
# black) — palette=custom silently falling back to the legacy palette
# is the failure mode to catch by eye — and starting sway from there
# still takes `kmscon-launch-gui start-sway` (kmscon owns the GPU
# while it runs; docs/login.md). Expect a lid-close suspend to land on
# swaylock (swayidle's before-sleep hook) after resume.
# Keyring unlocked with no password typed: after a YubiKey login
# (docs/users.md) the daemon logs "Unlocking session keyring with
# systemd credential"; the login collection must read unlocked.
busctl --user get-property org.freedesktop.secrets \
    /org/freedesktop/secrets/collection/login \
    org.freedesktop.Secret.Collection Locked      # -> "b false"
# The pcsc-lite-ccid pin, end to end (docs/users.md): with a YubiKey
# inserted, pcscd must see the reader and the OpenPGP application must
# list. Without the driver this fails with "no smart card readers".
ykman openpgp info
```

### Nix

For Nix, mount or SELinux changes:

```bash
systemctl status nix-daemon.service
nix store info                                    # as any user: "Store URL: daemon"
journalctl -b -g avc                              # diagnose SELinux failures only
```

## Local build vs published image

CI publishes a different format from a local build: the rechunk step
prunes `/sysroot` and re-splits the rootfs into per-package layers, so
the published image is plain (non-OSTree) — deployable with `bootc`
1.1+ and consumable by `rpm-ostree`, but not byte-comparable to a
local layered build. Unchanged packages reuse identical layers across
builds, and removed-package bytes stop shipping in the published
image. The mechanics and measured effect live in
[deploy.md](deploy.md); if a registry-less deploy of a local build is
ever needed, the procedure is there too
([Emergency deploy without registry access](deploy.md#emergency-deploy-without-registry-access)).
