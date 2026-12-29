# SPDX-License-Identifier: GPL-3.0-or-later
# Preparation tools stay in this service, never in the iOS runtime container.
# Use the Actions image's own fwprep to prepare the matching Sileo bootstrap.
FROM ghcr.io/tiann/idroid@sha256:622e8578b73f3752e09918595520360efe93912f87ae9930ac8ad06f3974eabe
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
