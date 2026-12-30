# SPDX-License-Identifier: GPL-3.0-or-later
# Preparation tools stay in this service, never in the iOS runtime container.
# Use the same v0.14.1 runtime and package helper as Actions.
FROM ghcr.io/tiann/idroid@sha256:ffe7651031f31c814cc27ab924d362965ea05995c702e3c3081f917cbb5ce432 AS prepare
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      curl unzip util-linux openjdk-17-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY scripts/download.sh scripts/prepare-apk.sh scripts/prepare-kernel.sh scripts/prepare-ios.sh \
     scripts/prepare-sileo.sh scripts/StageSileo.java scripts/stage-graphics.sh ./scripts/
COPY vendor/ ./vendor/
COPY docker/compose-prepare.sh ./docker/compose-prepare.sh
RUN bash docker/compose-prepare.sh

# No firmware installation, Docker socket or guest boot. Publish into the shared
# components volume; Compose starts the unmodified Actions image only after this exits.
ENTRYPOINT ["/bin/cp", "-a", "/output/.", "/runtime/"]
CMD []

# Backport Mesa's AArch64 feature query: a VM may expose a CPU name but mask SVE.
FROM ubuntu:24.04 AS lavapipe
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      build-essential ca-certificates curl patch xz-utils meson ninja-build pkg-config \
      python3-mako python3-packaging python3-ply python3-yaml \
      llvm-18-dev libdrm-dev libelf-dev libexpat1-dev zlib1g-dev libzstd-dev \
      bison flex glslang-tools \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/lib/llvm-18/bin:${PATH}"
WORKDIR /src
COPY scripts/download.sh ./scripts/download.sh
COPY docker/build-compose-lavapipe.sh docker/mesa-aarch64-cpu-features.patch ./docker/
RUN bash docker/build-compose-lavapipe.sh

# Keep the Ubuntu graphics host outside the pinned iOS container, as in Actions.
# Only its Lavapipe driver differs: it includes the upstream CPU-feature fix.
FROM ubuntu:24.04 AS graphics
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      libvulkan1 mesa-vulkan-drivers libllvm18 tini \
    && rm -rf /var/lib/apt/lists/*
COPY --from=lavapipe /output/ /
COPY --from=prepare /output/opt/idroid/gpu/ /opt/idroid/gpu/
COPY vendor/README.md vendor/linux-arm64.tar.gz /usr/share/doc/idroid/vendor/
COPY docs/compose-gpu-sigill.md /usr/share/doc/idroid/mesa/README.md
COPY docker/compose-gpu-start.sh /opt/idroid/compose-gpu-start.sh
WORKDIR /opt/idroid/gpu
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/bin/bash", "/opt/idroid/compose-gpu-start.sh"]
CMD []
