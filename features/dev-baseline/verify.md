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
