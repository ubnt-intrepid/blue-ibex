FROM scratch AS ctx
COPY build_files /build_files
COPY profiles /profiles
COPY system_files /system_files
# The public key must exist at build time: build.sh installs it into the
# image to pair with the shipped signature enforcement policy.
COPY cosign.pub /cosign.pub

FROM ghcr.io/ublue-os/base-main:latest

# Select the desktop profile to build. Defaults to Sway.
ARG PROFILE=sway

LABEL org.opencontainers.image.title="blue-ibex" \
      org.opencontainers.image.description="Personal Universal Blue bootc image (${PROFILE} profile)" \
      org.opencontainers.image.source="https://github.com/ubnt-intrepid/blue-ibex"

RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    PROFILE="${PROFILE}" /ctx/build_files/build.sh

RUN bootc container lint
