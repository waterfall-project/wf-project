#!/bin/sh
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The state of the service platform the videos are shot on: `state.sh save <name>` copies its volumes,
# `state.sh restore <name>` puts them back. A scenario that writes is only replayable from the state it
# was written against, so the platform is given that state back before each take.
#
# The platform is stopped for the time of the copy — a volume copied under a running PostgreSQL is not a
# state — then started again with the address of the front of the videos, which its realm is applied with.
#
#   WATERFALL_VIDEOS_HOME        where the states are kept, under states/ (default ~/waterfall-videos)
#   WATERFALL_VIDEOS_REPOSITORY  the worktree whose platform it is (default: the one of this script)
#   WATERFALL_SERVICE_PROJECT    its Compose project (default: the one of the slot of that worktree)
#   WATERFALL_FRONT_ADDRESS      the address of the front, for the browser (default http://localhost:3000)
#   WATERFALL_FRONT_BACKCHANNEL  the same for Keycloak, from its container (default: the same port on
#                                host.docker.internal)
set -eu

usage() {
    echo "usage: state.sh save <name> | restore <name>" >&2
    exit 2
}
[ $# -eq 2 ] || usage
action=$1
name=$2
case $name in
    '' | */* | .*) echo "state.sh: a state is named by one word, not a path: $name" >&2; exit 2 ;;
esac

repository=${WATERFALL_VIDEOS_REPOSITORY:-$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)}
states=${WATERFALL_VIDEOS_HOME:-$HOME/waterfall-videos}/states
state=$states/$name

if [ -z "${WATERFALL_SERVICE_PROJECT:-}" ]; then
    # The slot of the worktree names its project, as make does for service-up (guide, « Commandes »).
    WATERFALL_SERVICE_PROJECT=$(cd "$repository" && python3 tools/src/wftools/launch.py slots which --variables |
        tr ' ' '\n' | sed -n 's/^WATERFALL_SERVICE_PROJECT=//p')
    [ -n "$WATERFALL_SERVICE_PROJECT" ] || {
        echo "state.sh: no Compose project for $repository: run make slot there, or set WATERFALL_SERVICE_PROJECT" >&2
        exit 1
    }
fi
project=$WATERFALL_SERVICE_PROJECT

WATERFALL_FRONT_ADDRESS=${WATERFALL_FRONT_ADDRESS:-http://localhost:3000}
authority=${WATERFALL_FRONT_ADDRESS#*://}
authority=${authority%%/*}
case $authority in
    *:*) backchannel=${WATERFALL_FRONT_ADDRESS%%://*}://host.docker.internal:${authority##*:} ;;
    *) backchannel=${WATERFALL_FRONT_ADDRESS%%://*}://host.docker.internal ;;
esac
WATERFALL_FRONT_BACKCHANNEL=${WATERFALL_FRONT_BACKCHANNEL:-$backchannel}
export WATERFALL_SERVICE_PROJECT WATERFALL_FRONT_ADDRESS WATERFALL_FRONT_BACKCHANNEL

# Refused before the platform is stopped: a wrong name must not cost a restart.
case $action in
    save)
        # A state is what the takes start from: it is never written over, only removed by hand.
        [ ! -e "$state" ] || { echo "state.sh: the state $name exists ($state): remove it first" >&2; exit 1; }
        ;;
    restore)
        [ -d "$state" ] || { echo "state.sh: no state $name under $states" >&2; exit 1; }
        ls "$state"/*.tar > /dev/null 2>&1 || { echo "state.sh: the state $name holds no volume" >&2; exit 1; }
        ;;
    *) usage ;;
esac

make -C "$repository" --no-print-directory service-down
case $action in
    save)
        volumes=$(docker volume ls --quiet --filter "label=com.docker.compose.project=$project")
        [ -n "$volumes" ] || { echo "state.sh: the project $project has no volume" >&2; exit 1; }
        mkdir -p "$state"
        for volume in $volumes; do
            docker run --rm -v "$volume:/v:ro" -v "$state:/out" alpine:3 \
                tar -C /v -cf "/out/${volume#"${project}"_}.tar" .
        done
        # The archives are written by the root of the container: handed back to who keeps them.
        docker run --rm -v "$state:/out" alpine:3 chown -R "$(id -u):$(id -g)" /out
        ;;
    restore)
        # The volumes of the state, not those of the project: a state is put back whole, and a volume a
        # later version added is left as it is.
        for archive in "$state"/*.tar; do
            volume=$(basename "$archive" .tar)
            docker run --rm -v "${project}_$volume:/v" -v "$state:/in:ro" alpine:3 \
                sh -c 'find /v -mindepth 1 -delete && tar -C /v -xpf "/in/$0.tar"' "$volume"
        done
        ;;
esac
make -C "$repository" --no-print-directory service-up
