#!/bin/sh
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# Writes the .env of the production platform from production.env.example, which stays the only list
# of variables (US-5140b): the script carries none.
#
#   setenv.sh [-d digests.env] [-s FILE]
#
# - A secret, annotated in the model `#@ secret hex24|hex32|base64` on the line above it, is drawn
#   with openssl (`rand -hex 24`, `-hex 32`, `-base64 32`), never asked, never written on the output.
#   An empty variable of a secret name (PASSWORD, SECRET, KEY, TOKEN) without annotation stops the
#   script, which names it.
# - A variable the model gives a value keeps it, asked nothing; a variable the model comments stays
#   commented, that is, absent from .env.
# - An empty variable is taken, in this order, from digests.env (-d, as the chain published it), from
#   the environment of the script, then asked, the comment of the model above the question; an empty
#   answer leaves it empty. Without a terminal, a value that is missing stops the script, which names it.
# - Run again on a .env, it keeps every value present, the secrets too — some are read at the first
#   start alone —, adds the variables the model gained, says which, and changes nothing else.
# - -s FILE writes the secrets alone, in the format `kubectl create secret generic --from-env-file`
#   reads, for the Secret that secrets.existingSecret of the chart names.
#
# The file is written 600, whole, by a temporary file and a renaming. It needs openssl, to draw.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
model=$here/production.env.example
out=$here/.env
digests=
secrets_only=no

die() {
	echo "setenv.sh: $1" >&2
	exit 1
}

while getopts d:s: option; do
	case $option in
	d) digests=$OPTARG ;;
	s)
		out=$OPTARG
		secrets_only=yes
		;;
	*) die "usage: setenv.sh [-d digests.env] [-s FILE]" ;;
	esac
done
[ -r "$model" ] || die "$model is not readable"
[ -z "$digests" ] || [ -r "$digests" ] || die "$digests is not readable"

# is_secret_name NAME: whether the name is one of a password, a secret, a key or a token.
is_secret_name() {
	case $1 in
	*PASSWORD | *SECRET | *KEY | *TOKEN) return 0 ;;
	*) return 1 ;;
	esac
}

# lookup FILE NAME: found=1 and value, the first NAME=value line of FILE.
lookup() {
	found=0
	value=
	[ -f "$1" ] || return 0
	while IFS= read -r candidate; do
		case $candidate in
		"$2="*)
			found=1
			value=${candidate#*=}
			return 0
			;;
		esac
	done <"$1"
}

umask 077
tmp=$(mktemp "$out.XXXXXX")
trap 'rm -f "$tmp"' EXIT
existed=no
[ ! -f "$out" ] || existed=yes
names=
added=
unannotated=
missing=
bad=
drawn=0
comment=
form=
newline='
'

printf '%s\n' "# Written by setenv.sh from production.env.example (README.md): keep it readable by its owner alone." >"$tmp"

while IFS= read -r line <&3; do
	case $line in
	"")
		comment=
		form=
		;;
	"#@ secret "*) form=${line#"#@ secret "} ;;
	"#"*) comment=$comment${comment:+$newline}$line ;;
	[A-Z]*=*)
		name=${line%%=*}
		default=${line#*=}
		case $name in
		*[!A-Z0-9_]*) die "$name: not a name of a variable" ;;
		esac
		names="$names
$name"
		lookup "$out" "$name"
		if [ "$found" = 1 ]; then
			printf '%s=%s\n' "$name" "$value" >>"$tmp"
		elif [ -n "$form" ]; then
			case $form in
			hex24) value=$(openssl rand -hex 24) || die "openssl could not draw $name" ;;
			hex32) value=$(openssl rand -hex 32) || die "openssl could not draw $name" ;;
			base64) value=$(openssl rand -base64 32) || die "openssl could not draw $name" ;;
			*)
				bad="$bad $name"
				value=
				;;
			esac
			drawn=$((drawn + 1))
			added="$added $name"
			printf '%s=%s\n' "$name" "$value" >>"$tmp"
		elif [ "$secrets_only" = yes ] && { [ -n "$default" ] || ! is_secret_name "$name"; }; then
			:
		elif [ -n "$default" ]; then
			added="$added $name"
			printf '%s=%s\n' "$name" "$default" >>"$tmp"
		else
			lookup "${digests:-/nonexistent}" "$name"
			given=$found
			if [ "$given" = 0 ]; then
				eval "if [ -n \"\${$name+x}\" ]; then given=1; value=\${$name}; fi"
			fi
			if [ "$given" = 0 ]; then
				if is_secret_name "$name"; then
					unannotated="$unannotated $name"
					value=
				elif [ -t 0 ]; then
					[ -z "$comment" ] || printf '\n%s\n' "$comment"
					printf '%s= ' "$name"
					IFS= read -r value || value=
				else
					missing="$missing $name"
					value=
				fi
			fi
			added="$added $name"
			printf '%s=%s\n' "$name" "$value" >>"$tmp"
		fi
		comment=
		form=
		;;
	*)
		comment=
		form=
		;;
	esac
done 3<"$model"

[ -z "$bad" ] || die "the annotation of$bad is not hex24, hex32 or base64"
[ -z "$unannotated" ] || die "a secret without annotation in the model, nor value:$unannotated"
[ -z "$missing" ] || die "no value, and no terminal to ask it:$missing (give it in the environment, or -d digests.env)"

# What the .env holds that the model does not name stays, after the rest.
if [ -f "$out" ]; then
	while IFS= read -r candidate; do
		case $candidate in
		[A-Z]*=*)
			key=${candidate%%=*}
			case "
$names
" in
			*"
$key
"*) ;;
			*) printf '%s\n' "$candidate" >>"$tmp" ;;
			esac
			;;
		esac
	done <"$out"
fi

chmod 600 "$tmp"
mv -f "$tmp" "$out"
echo "setenv.sh: wrote $out ($drawn secrets drawn, none shown)."
if [ "$existed" = yes ]; then
	echo "setenv.sh: variables added to the existing file:${added:- none}"
fi
