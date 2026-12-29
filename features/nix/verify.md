# Nix: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

```bash
rpm -q nix nix-daemon nix-legacy
systemctl is-enabled nix.mount var-nix.service nix-daemon.service
```

## Host

For mount or SELinux changes, on a booted host:

```bash
systemctl status nix-daemon.service
nix store info                                    # as any user: "Store URL: daemon"
journalctl -b -g avc                              # diagnose SELinux failures only
```

Then run the PATH and profile checks from the README.
