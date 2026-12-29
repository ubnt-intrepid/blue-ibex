# Login: change-specific checks

Run these when changing this feature. The global build and container
procedures live in
[docs/verification.md](../../docs/verification.md); the host-side
YubiKey enrollment and authselect wiring are
[YubiKey](../yubikey/README.md) story.

## Container

```bash
rpm -q greetd tuigreet
systemctl is-enabled greetd.service
systemctl is-enabled kmsconvt@tty1.service
grep 'substack *password-auth' /etc/pam.d/greetd /etc/pam.d/login
! grep pam_oo7 /etc/pam.d/login
cat /etc/greetd/config.toml
cat /usr/lib/tmpfiles.d/tuigreet.conf
cat /etc/kmscon/kmscon.conf
```

## Host

Requires a booted host:

```bash
systemctl status greetd.service                    # active, tuigreet on VT 1
# YubiKey greeter UX is change-specific to features/yubikey.
# The fallback console: Ctrl-Alt-F2 spawns the kmscon console (logind
# autovt). It must render the Ayu Mirage background (#242936, not
# black) — palette=custom silently falling back to the legacy palette
# is the failure mode to catch by eye — and starting sway from there
# still takes `kmscon-launch-gui start-sway` (kmscon owns the GPU
# while it runs; the README). Expect a lid-close suspend to land on
# swaylock (swayidle's before-sleep hook) after resume.
# Keyring unlocked with no password typed: after a YubiKey login
# the daemon logs "Unlocking session keyring with systemd credential";
# the login collection must read unlocked.
busctl --user get-property org.freedesktop.secrets \
    /org/freedesktop/secrets/collection/login \
    org.freedesktop.Secret.Collection Locked      # -> "b false"
```
