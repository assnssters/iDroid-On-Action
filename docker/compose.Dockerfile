# SPDX-License-Identifier: GPL-3.0-or-later
# Keep the Sileo-compatible fwprep paired with its matching prebuilt kernel.
FROM ghcr.io/tiann/idroid@sha256:622e8578b73f3752e09918595520360efe93912f87ae9930ac8ad06f3974eabe AS upstream

# The prebuilt graphics host requires Ubuntu 24.04's newer glibc.
FROM ubuntu:24.04 AS runtime
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      ca-certificates zlib1g libstdc++6 python3 python3-pil python3-wsproto \
      tini libvulkan1 mesa-vulkan-drivers \
    && rm -rf /var/lib/apt/lists/*
COPY --from=upstream /usr/local/bin/fwprep /usr/local/bin/fwprep
COPY --from=upstream /usr/share/doc/idroid/ /usr/share/doc/idroid/

FROM runtime AS prepare
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      curl unzip openjdk-17-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY scripts/download.sh scripts/prepare-kernel.sh scripts/StageSileo.java ./scripts/
COPY vendor/ ./vendor/
COPY docker/compose-prepare.sh ./docker/compose-prepare.sh
RUN bash docker/compose-prepare.sh

FROM runtime
COPY --from=prepare /output/ /
COPY docker/compose-start.sh /opt/idroid/compose-start.sh
VOLUME ["/data"]
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/bin/bash", "/opt/idroid/compose-start.sh"]
