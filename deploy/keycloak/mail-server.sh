#!/bin/bash
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The mail server of the realm waterfall (US-5620), for realm-service, beside which it is, and which
# holds it before anything is applied, then gives it to the realm by kcadm. Writes on its output the
# representation of a realm that has this server alone, in JSON, from the variables named after those
# of the alerts
# (deploy/compose/alertmanager.sh): WATERFALL_KEYCLOAK_SMTP_HOST (host:port of the server),
# WATERFALL_KEYCLOAK_SMTP_FROM, WATERFALL_KEYCLOAK_SMTP_REQUIRE_TLS (true by default), and, when the
# server asks to sign in, WATERFALL_KEYCLOAK_SMTP_USER and WATERFALL_KEYCLOAK_SMTP_PASSWORD. Without a
# host, an empty one: the realm has none, and loses the one it had. A value that is not what it must be
# is refused, with 2, naming its variable, never saying the password.
#
# TLS required: STARTTLS, without which Keycloak sends nothing; on the port 465, whose servers speak
# TLS from the first byte, TLS at once, as Alertmanager does there.
#
# The bounds are Keycloak's, read on Keycloak 26.8.3 on 2026-12-26: 64 characters before the @ of
# the sender and 63 by label of its domain, which it refuses; 255 for each value, the column of its
# database, beyond which it answers « Database operation failed », that the service would try again
# without end.
#
# Every character of a text but the letters and the digits is written \uXXXX, so that a password goes
# through whole, whatever it holds and whatever the locale of Java. It is not a value of the realm
# file: keycloak-config-cli 6.6.0 replaces again a $(env:…) that a value holds, fails on one that
# begins with { or [, and writes in its log a value it cannot read (seen on 2026-12-26).
set -euo pipefail
export LC_ALL=C.UTF-8

refuse() {
    echo "mail-server: $1 must be $2" >&2
    exit 2
}

# The text $1, between the quotes of a string of JSON.
escaped() {
    local text=$1 index character code
    for ((index = 0; index < ${#text}; index++)); do
        character=${text:index:1}
        if [[ $character == [A-Za-z0-9] ]]; then
            printf '%s' "$character"
            continue
        fi
        printf -v code '%d' "'$character"
        if [ "$code" -ge 65536 ]; then
            code=$((code - 65536))
            printf '\\u%04x\\u%04x' $((55296 + code / 1024)) $((56320 + code % 1024))
        else
            printf '\\u%04x' "$code"
        fi
    done
}

host=${WATERFALL_KEYCLOAK_SMTP_HOST:-}
sender=${WATERFALL_KEYCLOAK_SMTP_FROM:-}
tls=${WATERFALL_KEYCLOAK_SMTP_REQUIRE_TLS:-true}
user=${WATERFALL_KEYCLOAK_SMTP_USER:-}
password=${WATERFALL_KEYCLOAK_SMTP_PASSWORD:-}

if [ -z "$host" ]; then
    echo '{"smtpServer": {}}'
    exit 0
fi

port=${host##*:}
if ! [[ $host =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?:[0-9]{1,5}$ ]] \
        || ((10#$port < 1 || 10#$port > 65535 || ${#host} - ${#port} > 256)); then
    refuse WATERFALL_KEYCLOAK_SMTP_HOST "the address and the port of a mail server, host:port"
fi
# As strict as Keycloak, which would refuse the realm for a dot too many.
word='[A-Za-z0-9_%+-]+'
label='[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
before=${sender%@*}
if ! [[ $sender =~ ^$word(\.$word)*@$label(\.$label)*$ ]] || ((${#before} > 64 || ${#sender} > 255))
then
    refuse WATERFALL_KEYCLOAK_SMTP_FROM \
        "an e-mail address: 64 characters at most before the @, 63 by label of its domain, 255 in all"
fi
starttls=false
ssl=false
case $tls in
    true) if ((10#$port == 465)); then ssl=true; else starttls=true; fi ;;
    false) ;;
    *) refuse WATERFALL_KEYCLOAK_SMTP_REQUIRE_TLS "true or false" ;;
esac
if [[ $user == *[[:cntrl:]]* ]] || ((${#user} > 255)); then
    refuse WATERFALL_KEYCLOAK_SMTP_USER "a single line of 255 characters at most"
fi
if [[ $password == *[[:cntrl:]]* ]] || ((${#password} > 255)); then
    refuse WATERFALL_KEYCLOAK_SMTP_PASSWORD "a single line of 255 characters at most"
fi
if [ -n "$user" ] && [ -z "$password" ]; then
    refuse WATERFALL_KEYCLOAK_SMTP_PASSWORD "set when WATERFALL_KEYCLOAK_SMTP_USER is"
elif [ -z "$user" ] && [ -n "$password" ]; then
    refuse WATERFALL_KEYCLOAK_SMTP_USER "set when WATERFALL_KEYCLOAK_SMTP_PASSWORD is"
fi

printf '{"smtpServer": {"host": "%s", "port": "%d", "from": "%s", "starttls": "%s", "ssl": "%s"' \
    "${host%:*}" "$((10#$port))" "$(escaped "$sender")" "$starttls" "$ssl"
if [ -n "$user" ]; then
    printf ', "auth": "true", "user": "%s", "password": "%s"' \
        "$(escaped "$user")" "$(escaped "$password")"
else
    printf ', "auth": "false"'
fi
printf '}}\n'
