# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The image `keycloak`, which the chain publishes (US-0430) and the service platform builds
# (US-0350): Keycloak 26 built for PostgreSQL, under /auth, with the extension of Waterfall and its
# themes; the realm, and keycloak-config-cli to apply it. One image, three commands: Keycloak by
# default, `apply-realm` to apply the realm, and `realm-service`, which applies it, then stays and
# applies it again over a database the service of the restoration has restored (#955). No secret is in it (WF-SEC-0010): the database, the
# administrator and the secrets of the clients come at run time. What the development platform adds
# to the realm — its directory, its external provider, their test accounts — never enters it
# (.dockerignore). Every image is pinned by the digest of its index; raise the version of Keycloak
# here and in extension/pom.xml together, and keycloak-config-cli with it.

# The extension, compiled and tested here: no JVM is asked of the workstation. The JDK is 27, but
# the extension targets Java 21 (extension/pom.xml), the Java that runs Keycloak 26.8.3.
# Docker Hub, unless the chain gives the registry of its mirror (docs/dev/README.md, « The chain »).
ARG WATERFALL_MIRROR=
FROM ${WATERFALL_MIRROR}maven:3-eclipse-temurin-27@sha256:d83a21e811015316979636601b39ad091a98b3dd544268e4ebb3521401daa6b4 AS extension
WORKDIR /build
COPY extension/pom.xml ./
# Maven Central is asked here and nowhere else, whenever this layer is replayed (below). The local
# repository of Maven (/root/.m2) is a layer of the image, not a cache mount: a mount is never exported
# to the build cache of GitHub Actions (`mode=max` exports layers), so a fresh runner found it empty,
# while this layer came back CACHED, and `mvn package` downloaded everything again, with no retry, and
# took a 429 (#4790, runs 45722567147 and 45876627630). The layer is replayed, and exposed to Central,
# when it changes (pom.xml, or an instruction above it) and when the cache of GitHub Actions evicted
# it (#5240). The merge queue reads only the cache of its own ref and of main: it replays this layer
# wherever it differs from main's (pom.xml, or an instruction above it): on a branch that has not
# taken back a change of main (#7262), or in a merge group whose pull request changes the Maven base
# image (#7232). Of its jobs, keycloak-image alone then asks Central for keycloak / check, the
# paths, chart and production (#7273). On
# epic/EP-13 the job `cache` of images.yml replays it too from one run to the next, by a mechanism of
# BuildKit not established. The price: locally, the repository is no longer kept from one pom.xml to
# the next, as the old cache mount kept it.
# Resolver 2 settings (Maven 3.10, native HTTP transport): connection twenty seconds, request sixty;
# a failed or refused (429, 502, 503, 504) request is retried six times, the pause growing from ten
# to sixty seconds (10, 20 ... 60, read below). The loop below starts the whole resolution again,
# three times at most, thirty seconds apart:
# in the queue, Central left a build hanging until Maven gave up, five minutes later
# (run 44885271614, 2026-11-21). A new attempt finds in the repository what the previous one downloaded,
# and asks again, by -U, what Central said it did not have: without it, a 404 is cached in the local
# repository and the next attempts fail on it without asking (#5145).
# Each attempt is bounded to 240 s, killed ten seconds later if it ignores the stop (status 124, or 137
# after the kill), and an attempt that expires says so; the plugin is named by its coordinates. This
# bounds and says what was silent, and makes the next refusal name its artifact and its status: the
# cause of #5145 is not established.
# Seen in the queue (#5145): run 45937626405 (2026-11-27) failed its three attempts in 2.3 s each, at
# +2.3, 34.5 and 66.7 s, on "No plugin found for prefix 'dependency'", which does not say what Central
# answered; in run 46177172625 (2026-11-28) the layer wrote nothing from 18:42:23 until the job was
# cancelled at its limit, 19:02:01, and its log does not say why.
# Reproduced locally, against a fake repository (Maven 3.10.0, Resolver 2.0.24, apache transport):
# a 429 is retried six times and none of them is written; the pause is the number of the retry times
# ten seconds, 10, 20 ... 60 s, 210 s in all (ApacheTransporter$ResolverServiceUnavailableRetryStrategy
# .retryInterval, read in the jar; the seven requests timed by the fake repository), and a Retry-After
# of the answer replaces it, one over intervalMax ending the series (timed too: 15 s, six pauses of
# 15 s; 121 s, no retry): a Central that asked 120 s at each retry would hold one artifact twelve
# minutes. A repository that does not answer fails the request after sixty seconds ("Read timed
# out"). A 404 on the plugin asked by its prefix also says
# "No plugin found for prefix", and stays cached in the local repository: the next attempts failed on
# it without asking, and -U asks again.
# Supposed, not seen: that Central refused in those two runs, and, for the silent one, artifact after
# artifact, each refusal retried without a word.
# 240 s: a green layer took 10.9 to 22.1 s in the 41 green jobs keycloak-image of the runs 45937627168
# to 46192108864 (2026-11-27 and 28, queue and dispatch), and 240 s hold a series of 429 without
# Retry-After; a series Central stretches by Retry-After is cut on purpose, the job could not hold
# three. The three attempts, 3 x (240 + 10) + 2 x 30 s, take 810 s at most; the rest of the job, 91 s
# at most in those runs (46025717356): both under the twenty minutes of the job.
# 3.11.0 is written by hand, and Dependabot, which reads extension/pom.xml, does not see it: raise it
# by hand, to the last version that
# https://repo.maven.apache.org/maven2/org/apache/maven/plugins/maven-dependency-plugin/maven-metadata.xml
# gives.
# `dependency:go-offline` resolves the dependencies and the plugins of the lifecycle; the provider of
# surefire is only fetched when a test runs, hence the stub test, so that `package` below, offline,
# finds all it needs; the stub main class does the same for the compiler, which `src/main` empty would
# not run ("No sources to compile"). A missing artifact fails here, in the local build, not in the queue.
ENV MAVEN_OPTS="-Daether.transport.http.connectTimeout=20000 -Daether.transport.http.requestTimeout=60000 \
-Daether.transport.http.retryHandler.count=6 -Daether.transport.http.retryHandler.interval=10000 \
-Daether.transport.http.retryHandler.intervalMax=120000 \
-Daether.transport.http.retryHandler.serviceUnavailable=429,502,503,504"
RUN mkdir -p src/main/java src/test/java && \
    printf 'class WarmUp { }\n' > src/main/java/WarmUp.java && \
    printf 'class WarmUpTest { @org.junit.jupiter.api.Test void warmUp() { } }\n' > src/test/java/WarmUpTest.java && \
    bound=240 && \
    for attempt in 1 2 3; do \
      status=0; \
      timeout -k 10 "$bound" mvn --batch-mode --quiet -U \
        org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline package || status=$?; \
      [ "$status" = 0 ] && rm -rf src target && exit 0; \
      case "$status" in \
        124|137) echo "Maven Central did not give the dependencies within $bound s at attempt $attempt" >&2 ;; \
        *) echo "Maven Central did not give the dependencies at attempt $attempt" >&2 ;; \
      esac; \
      [ "$attempt" = 3 ] || sleep 30; \
    done; exit 1
COPY extension/src ./src
RUN mvn --batch-mode --quiet --offline package

# keycloak-config-cli, in the build nearest to this version of Keycloak it publishes (26.5.5, the last);
# only its jar is taken.
FROM ${WATERFALL_MIRROR}adorsys/keycloak-config-cli:6.6.0-26.8.1@sha256:1fafe0823820981c5d33d0e7682a27a817f4a178ab6933387a5c2fca366f92f2 AS realm-applier

# Keycloak runs as its own unprivileged user, 1000, that of its image, said again at the end of the
# stage: the image never runs as root, whatever its base sets.
FROM ${WATERFALL_MIRROR}keycloak/keycloak:26.8.3-0@sha256:d4b6ba7b426d96b94d4b47d631d6eaa435c86a4857785491522aec92c51bc222 AS production
COPY --from=extension /build/target/waterfall-keycloak-extension.jar /opt/keycloak/providers/
COPY themes/ /opt/keycloak/themes/
# Liquibase, which migrates the schema of Keycloak at its start, otherwise asks config.liquibase.com
# for the settings of its analytics, and would send them there: a component of the platform asks for
# no server outside its network (WF-CMP-0030, US-3010). Set in the image, it holds wherever the image
# runs — Keycloak of the Compose, of the chart, of both tests of restoration — whatever their variables.
ENV LIQUIBASE_ANALYTICS_ENABLED=false
# The options Keycloak fixes at build time: started with --optimized, it does not rebuild. Under
# /auth, where the front end of the platform serves it (EP-03, "Déploiement de démonstration").
# Its metrics, and those of the events of the users (US-4410), on its interface of management, at
# /auth/metrics, which Prometheus collects: the sign-ins, counted by keycloak_user_events_total
# under event="login", a refused one with the reason in its label error, a successful one with
# error="". The events counted are a setting of the start, not of the build: login alone, given
# here so that it holds wherever the image runs. Keycloak 26.8 knows no event login_error: the
# refusals of a sign-in are the events login in error (read on this image, 2026-12-09).
ENV KC_EVENT_METRICS_USER_EVENTS=login
RUN /opt/keycloak/bin/kc.sh build --db=postgres --health-enabled=true --http-relative-path=/auth \
    --metrics-enabled=true --event-metrics-user-enabled=true
COPY --from=realm-applier /app/keycloak-config-cli.jar /opt/keycloak-config-cli/keycloak-config-cli.jar
COPY realm/ /opt/keycloak/realm/
COPY apply-realm.sh /opt/keycloak/bin/apply-realm
COPY realm-service.sh /opt/keycloak/bin/realm-service
COPY trust-root.sh /opt/keycloak/bin/trust-root.sh
COPY mail-server.sh /opt/keycloak/bin/mail-server.sh
USER 1000
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
