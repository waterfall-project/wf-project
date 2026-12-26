#!/bin/bash
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The service keycloak-realm (#955): applies the realm of the installation at its start, by the
# command it is given — apply-realm, or what a platform adds to it —, then stays, and applies it
# again whenever the service of the restoration asks, over the database of Keycloak it has just
# restored: the clients, their secrets and the addresses of the front come back to those of the
# installation, the accounts and their passwords stay those of the backup. Given --once first, it
# applies it once and ends, by its status: the Job of the chart after each installation and
# upgrade, on the same path, the administrator of master held without being needed (#6795). Each time,
# the realm is then given the mail server of the deployment, or none (US-5620, mail-server.sh).
#
# A request is a file <name>.request in WATERFALL_REALM_REQUESTS, a folder this service shares with
# the service of the restoration alone; the answer, <name>.done or <name>.failed.
#
# Each time, at its start too, the realm is applied as a temporary administrator that kc.sh
# bootstrap-admin makes here, in a container of its own — the server's holds the port of
# management —, on the database of Keycloak (KC_DB_URL, KC_DB_USERNAME, KC_DB_PASSWORD), the image
# built for --optimized (#991): the administrator of the realm master may be that of a backup, its
# password not the installation's. Restarting keycloak, then keycloak-realm, thus always gives back
# the realm of the installation, a restoration interrupted included. The administrator of master,
# KEYCLOAK_USER, is made again when it is missing — removed by hand (``kcadm.sh``), absent from a backup —
# and given its role, admin of master (US-5060): Keycloak makes it at its first start alone, and
# without it the password below could not be set, and the service would stop at each start. It gets
# back the password of the installation, KEYCLOAK_PASSWORD; then the temporary administrators are
# removed, this one and any a run stopped midway left (below, STALE). Its secret is drawn here, and
# goes to its commands by their environment, never a command line.
#
# At the first start on an empty database, keycloak passes its health check before it has
# migrated its schema, which it only does at its first request; bootstrap-admin, in non-server
# mode, validates the schema instead of migrating it, and refuses while the migration runs
# (#1079). That refusal alone is tried again, every MIGRATION_PAUSE seconds, MIGRATION_ATTEMPTS
# times at most; any other refusal stays immediate.
#
# When the first application fails (#6796), the cause decides. A durable one — a value of
# WATERFALL_KEYCLOAK_RESET_PASSWORD other than true or false, or of the mail server of the realm,
# WATERFALL_KEYCLOAK_SMTP_* (mail-server.sh), missing or wrong, both checked before anything, or a realm
# that keycloak-config-cli could not read or that Keycloak refused (400) — would fail again the same
# way: the service says it and stays, its realm not applied, so not healthy, without starting
# again, until it is corrected and keycloak-realm restarted. Any other — Keycloak or its database
# out of reach, Keycloak restarting, a temporary administrator removed by another application —
# may pass: it is tried again every RETRY_PAUSE seconds, saying so. With --once, either ends it: 2
# for a durable cause, 1 for one that may pass, which the Job tries again.
set -euo pipefail

REQUESTS=${WATERFALL_REALM_REQUESTS:?set WATERFALL_REALM_REQUESTS}
SERVER=${KEYCLOAK_URL:?set KEYCLOAK_URL}
ADMINISTRATOR=${KEYCLOAK_USER:?set KEYCLOAK_USER}
APPLIED=/tmp/realm-applied
# Where kcadm keeps the session of the temporary administrator: removed after each application,
# at the start, and when the service stops.
CONFIG=${TMPDIR:-/tmp}/realm-service.kcadm
# What the identifier of a temporary administrator begins with; then the second it was made at, and
# a part drawn.
TEMPORARY=waterfall-realm-
# How old another temporary administrator must be to be removed, in seconds: younger, it may be that
# of an application still running beside — the Job of the chart and the service of the restoration
# apply the realm at once after an upgrade (#6795) —; older, a run stopped midway left it.
STALE=900
KC=/opt/keycloak/bin/kc.sh
KCADM=/opt/keycloak/bin/kcadm.sh
# What bootstrap-admin says while the schema is still migrating (#1079), and how long it is
# waited for: two minutes, where a migration on an empty database takes some ten seconds.
MIGRATING='Database not up-to-date'
MIGRATION_ATTEMPTS=60
MIGRATION_PAUSE=2
RETRY_PAUSE=10
# What keycloak-config-cli says of a realm it could not read — a file, or a value, wrong — and of
# one Keycloak refused (400), read on keycloak-config-cli 6.6.0 against Keycloak 26.8.2. Not what
# it says of a Keycloak it could not reach, whose token may be refused by a 400 too: "Could not
# connect to keycloak in … seconds: HTTP 400 Bad Request".
REFUSED='Error during Keycloak import: '
REFUSED+='(Unable to parse file|Cannot (create|update|delete) .*(400 Bad Request|Code: 400))'
# Where the output of the command is kept, to read its cause: removed with the session of kcadm.
OUTPUT=${TMPDIR:-/tmp}/realm-service.output
ONCE=
if [ "${1:-}" = --once ]; then
    ONCE=yes
    shift
fi

trap 'rm -f "$CONFIG" "$OUTPUT"' EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

drawn() {
    od -An -tx1 -N"$1" /dev/urandom | tr -d ' \n'
}

# Keycloak in TLS (US-2840): the Java of kcadm, and of keycloak-config-cli that the command runs,
# checks its certificate against the root of the platform, WATERFALL_TLS_AUTHORITY (trust-root.sh,
# beside this script).
trusted=$("$(dirname "$0")/trust-root.sh")
if [ -n "$trusted" ]; then
    export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-}$trusted"
fi

# Removes from master the temporary administrator signed in to kcadm, $1, and every other one older
# than STALE, or whose identifier does not say when it was made: the others first, then itself,
# after which kcadm is refused.
remove_temporaries() {
    local own=$1 clients id client made mine="" left=0 now
    now=$(date +%s)
    clients=$("$KCADM" get clients --config "$CONFIG" --target-realm master \
        -q "clientId=$TEMPORARY" -q search=true --fields id,clientId --format csv --noquotes) \
        || return 1
    while IFS=, read -r id client; do
        case $client in
            "$own") mine=$id ;;
            "$TEMPORARY"*)
                made=${client#"$TEMPORARY"}
                made=${made%%-*}
                # In base 10: a second that begins with 0 is no number in octal.
                if [[ $made =~ ^[0-9]{10}$ ]] && [ $((now - 10#$made)) -lt "$STALE" ]; then
                    continue
                fi
                "$KCADM" delete "clients/$id" --config "$CONFIG" --target-realm master || left=1
                ;;
        esac
    done <<< "$clients"
    [ -n "$mine" ] && "$KCADM" delete "clients/$mine" --config "$CONFIG" --target-realm master \
        || left=1
    return "$left"
}

# Makes the administrator of master, the account KEYCLOAK_USER names (admin, in the Compose and the
# chart of Waterfall, and what their documentation calls it), when it is missing, and gives it its
# role, admin of master, as the temporary administrator signed in to kcadm.
held() {
    local found
    found=$("$KCADM" get users --config "$CONFIG" --target-realm master \
        -q "username=$ADMINISTRATOR" -q exact=true --fields id --format csv --noquotes) || return 1
    if [ -z "$found" ]; then
        "$KCADM" create users --config "$CONFIG" --target-realm master \
            -s "username=$ADMINISTRATOR" -s enabled=true || return 1
        echo "realm-service: the administrator $ADMINISTRATOR of master is made again" >&2
    fi
    "$KCADM" add-roles --config "$CONFIG" --target-realm master --uusername "$ADMINISTRATOR" \
        --rolename admin
}

# Makes the temporary administrator $1, of secret $2, trying again while Keycloak's schema is
# still migrating (#1079). What bootstrap-admin writes is shown when it fails.
bootstrapped() {
    local client=$1 secret=$2 attempt=0 output
    until output=$(TEMPORARY_ID=$client TEMPORARY_SECRET=$secret "$KC" bootstrap-admin service \
            --optimized --no-prompt --client-id:env=TEMPORARY_ID \
            --client-secret:env=TEMPORARY_SECRET 2>&1)
    do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge "$MIGRATION_ATTEMPTS" ] || ! grep -q "$MIGRATING" <<< "$output"; then
            printf '%s\n' "$output" >&2
            return 1
        fi
        echo "realm-service: the schema of Keycloak is still migrating, trying again ($attempt)" >&2
        sleep "$MIGRATION_PAUSE"
    done
}

# Holds what the realm reads of the deployment before it is applied: « Mot de passe oublié » is true
# or false (US-5060), else keycloak-config-cli could not read the realm, whatever is tried again; and
# its mail server is whole (US-5620), mail-server.sh naming what is not. « Mot de passe oublié » without
# a mail server is applied, and said: its mail will not leave.
settled() {
    case ${WATERFALL_KEYCLOAK_RESET_PASSWORD-} in
        true | false) ;;
        *)
            echo "realm-service: WATERFALL_KEYCLOAK_RESET_PASSWORD is" \
                "'${WATERFALL_KEYCLOAK_RESET_PASSWORD-}', not true or false" >&2
            return 1
            ;;
    esac
    "$(dirname "$0")/mail-server.sh" >/dev/null || return 1
    if [ "$WATERFALL_KEYCLOAK_RESET_PASSWORD" = true ] \
            && [ -z "${WATERFALL_KEYCLOAK_SMTP_HOST:-}" ]; then
        echo "realm-service: WATERFALL_KEYCLOAK_RESET_PASSWORD is true without" \
            "WATERFALL_KEYCLOAK_SMTP_HOST: the login page offers a forgotten password whose mail" \
            "cannot leave" >&2
    fi
}

# Gives the realm the mail server of the deployment (US-5620), or none, whatever it had, as the
# temporary administrator signed in to kcadm: by its input, never a command line.
mailed() {
    "$(dirname "$0")/mail-server.sh" \
        | "$KCADM" update realms/waterfall --config "$CONFIG" --target-realm master -f -
}

# Applies the realm by the command "$@" as a temporary administrator, then removes it: 0 when it is
# applied, 2 when the command said the realm refused, 1 for any other failure.
applied() {
    local client secret outcome=0
    client="$TEMPORARY$(date +%s)-$(drawn 6)"
    secret=$(drawn 32)
    rm -f "$CONFIG" "$OUTPUT"
    if ! bootstrapped "$client" "$secret"; then
        echo "realm-service: no temporary administrator is made" >&2
        return 1
    fi
    (
        unset KEYCLOAK_USER KEYCLOAK_PASSWORD
        export KEYCLOAK_GRANTTYPE=client_credentials KEYCLOAK_CLIENTID=$client \
            KEYCLOAK_CLIENTSECRET=$secret
        "$@"
    ) 2>&1 | tee "$OUTPUT" >&2 || outcome=1
    if [ "$outcome" = 1 ] && grep -Eq "$REFUSED" "$OUTPUT"; then
        outcome=2
    fi
    if KC_CLI_CLIENT_SECRET=$secret "$KCADM" config credentials --config "$CONFIG" \
            --server "$SERVER" --realm master --client "$client"
    then
        if [ "$outcome" = 0 ]; then
            # The mail server last: its failure leaves the administrator of master restored.
            held && KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD "$KCADM" set-password --config "$CONFIG" \
                --target-realm master --username "$ADMINISTRATOR" && mailed || outcome=1
        fi
        remove_temporaries "$client" || {
            echo "realm-service: a temporary administrator is not removed" >&2
            [ "$outcome" = 0 ] && outcome=1
        }
    else
        echo "realm-service: the temporary administrator $client is not removed" >&2
        [ "$outcome" = 0 ] && outcome=1
    fi
    rm -f "$CONFIG" "$OUTPUT"
    return "$outcome"
}

# Applies the realm the first time, tried again while the cause may pass, unless --once: 0 when it
# is applied, 2 for a durable cause, 1 for one that may pass under --once. Each is said.
first_applied() {
    local outcome
    settled || return 2
    while :; do
        outcome=0
        applied "$@" || outcome=$?
        case $outcome in
            0) return 0 ;;
            2)
                echo "realm-service: the realm is refused (above):" \
                    "trying again would not apply it" >&2
                return 2
                ;;
        esac
        if [ -n "$ONCE" ]; then
            echo "realm-service: the realm is not applied, by a cause that may pass (above)" >&2
            return 1
        fi
        echo "realm-service: the realm is not applied yet, by a cause that may pass (above):" \
            "trying again in $RETRY_PAUSE s" >&2
        sleep "$RETRY_PAUSE"
    done
}

rm -f "$APPLIED" "$CONFIG" "$OUTPUT"
outcome=0
first_applied "$@" || outcome=$?
if [ -n "$ONCE" ]; then
    exit "$outcome"
fi
if [ "$outcome" != 0 ]; then
    # Not restarted: the same files would be refused again. Stays until it is stopped.
    echo "realm-service: the realm is not applied; correct the cause, then restart" \
        "keycloak-realm" >&2
    while :; do
        sleep 3600 &
        wait $! || true
    done
fi
touch "$APPLIED"
while :; do
    for request in "$REQUESTS"/*.request; do
        [ -e "$request" ] || continue
        name=$(basename "$request" .request)
        rm -f "$request"
        echo "realm-service: the realm is applied again ($name)" >&2
        outcome=failed
        if applied "$@"; then
            outcome="done"
        fi
        : > "$REQUESTS/$name.$outcome"
        echo "realm-service: $outcome ($name)" >&2
    done
    sleep 1
done
