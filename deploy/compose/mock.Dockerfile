# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The fake back — of the public demonstration (compose.demo.yaml), of the development platform
# (compose.dev.yaml) and, as a proxy, of the paths (compose.paths.yaml, compose.service.yaml):
# Prism, installed once in the image rather than fetched by npx at every start, from the lock file
# beside it (prism/package-lock.json), which holds its dependencies by their integrity hash and the
# overrides of the front for the two it flags (frontend/pnpm-workspace.yaml). The version is the
# one the Makefile pins (PRISM_VERSION, from frontend/package.json):
# tools/tests/test_buildsources.py holds that the lock names it, and the build stops when the lock
# installs another. The contract it serves, waterfall.mock.json, is mounted, never baked in. Same
# base image as the front, pinned by digest.
# Docker Hub, unless the chain gives the registry of its mirror (docs/dev/README.md, « The chain »).
ARG WATERFALL_MIRROR=
FROM ${WATERFALL_MIRROR}node:26-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33

ARG PRISM_VERSION
WORKDIR /opt/prism
COPY prism/package.json prism/package-lock.json ./
RUN test -n "$PRISM_VERSION" \
    && npm ci --omit=dev --ignore-scripts --no-audit --no-fund \
    && test "$(node -p "require('@stoplight/prism-cli/package.json').version")" = "$PRISM_VERSION" \
    && npm cache clean --force
ENV PATH="/opt/prism/node_modules/.bin:${PATH}"

USER 1000:1000
EXPOSE 4010
CMD ["prism", "mock", "/contract/waterfall.mock.json", "--host", "0.0.0.0", "--port", "4010"]
