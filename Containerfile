FROM scratch AS ctx
COPY build_files /build_files
COPY system_files /system_files
# The public key must exist at build time: build.sh installs it into the
# image to pair with the shipped signature enforcement policy.
COPY cosign.pub /cosign.pub

FROM ghcr.io/ublue-os/base-main:latest

LABEL org.opencontainers.image.title="blue-ibex" \
      org.opencontainers.image.description="Personal Universal Blue bootc image (Sway desktop, session selected at login)" \
      org.opencontainers.image.source="https://github.com/ubnt-intrepid/blue-ibex"

# Cache mounts speed up repeat local builds; the tmpfs keeps build-time
# scratch out of the image. Neither leaks into the final image.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build_files/build.sh

RUN bootc container lint
