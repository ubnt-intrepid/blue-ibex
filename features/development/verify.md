# Native build baseline: change-specific checks

Run these when changing this feature. The global build and container
procedures live in [docs/verification.md](../../docs/verification.md).

## Container

```bash
rpm -q libatomic gcc gcc-c++ make patch glibc-devel openssl-devel \
    zlib-ng-compat-devel readline-devel sqlite-devel bzip2-devel \
    xz-devel libffi-devel gdbm-devel libuuid-devel ncurses-devel
echo 'int main(void){return 0;}' | cc -x c - -o /tmp/cc-smoke \
    && /tmp/cc-smoke \
    && echo cc-ok
```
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
