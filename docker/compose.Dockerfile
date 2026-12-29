# SPDX-License-Identifier: GPL-3.0-or-later
# Preparation tools stay in this service, never in the iOS runtime container.
# Use the Actions image's own fwprep to prepare the matching Sileo bootstrap.
FROM ghcr.io/tiann/idroid@sha256:622e8578b73f3752e09918595520360efe93912f87ae9930ac8ad06f3974eabe AS prepare
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      curl unzip openjdk-17-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY scripts/download.sh scripts/prepare-kernel.sh scripts/StageSileo.java ./scripts/
COPY vendor/ ./vendor/
COPY docker/compose-prepare.sh ./docker/compose-prepare.sh
RUN bash docker/compose-prepare.sh

# No firmware installation, Docker socket or guest boot. Publish into the shared
# components volume; Compose starts the unmodified Actions image only after this exits.
ENTRYPOINT ["/bin/cp", "-a", "/output/.", "/runtime/"]
CMD []

# Actions runs this host on Ubuntu 24.04, outside the pinned iOS container.
FROM ubuntu:24.04 AS graphics
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      libvulkan1 mesa-vulkan-drivers tini \
    && rm -rf /var/lib/apt/lists/*
COPY --from=prepare /output/opt/idroid/gpu/ /opt/idroid/gpu/
COPY vendor/README.md vendor/linux-arm64.tar.gz /usr/share/doc/idroid/vendor/
COPY docker/compose-gpu-start.sh /opt/idroid/compose-gpu-start.sh
WORKDIR /opt/idroid/gpu
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/bin/bash", "/opt/idroid/compose-gpu-start.sh"]
CMD []
