FROM scratch AS ctx
COPY build_files /build_files
COPY features /features
# The public key must exist at build time: build.sh installs it into the
# image to pair with the shipped signature enforcement policy.
COPY cosign.pub /cosign.pub

# Official Fedora bootc base, pinned to a Fedora major release. Rebuilds
# track that release's point updates (new kernels, firmware, security
# fixes); bump the major only after the new Fedora release goes GA — until
# then its tag tracks rawhide composes. See AGENTS.md ("Rebase onto a new
# base") for the release procedure.
FROM quay.io/fedora/fedora-bootc:45

# Version of the base image (e.g. "45.20261217.0"). CI extracts it from the
# base image's org.opencontainers.image.version label and passes it via
# --build-arg so build.sh can stamp a dated version into os-release; the
# fedora-bootc os-release itself carries only VERSION_ID. Empty for local
# builds: build.sh then falls back to os-release.
ARG BASE_VERSION=""

LABEL org.opencontainers.image.title="blue-ibex" \
      org.opencontainers.image.description="Personal bootc OS image" \
      org.opencontainers.image.source="https://github.com/ubnt-intrepid/blue-ibex"

# Cache mounts speed up repeat local builds; the tmpfs keeps build-time
# scratch out of the image. Neither leaks into the final image.
# PYTHONDONTWRITEBYTECODE keeps the runner's stdlib imports from
# rewriting the base's .pyc caches into the image layer: without it the
# shipped pycs would differ from the base's for exactly the modules
# build.py imports.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    env BASE_VERSION="${BASE_VERSION}" PYTHONDONTWRITEBYTECODE=1 \
        python3 /ctx/build_files/build.py

RUN bootc container lint
