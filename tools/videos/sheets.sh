#!/bin/sh
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# Contact sheets of a take, to judge it without watching it: sheets.sh <scenario> <t1> <t2> … (seconds)
# writes renders/<scenario>/sheets/sheet-N.jpg, six frames a sheet, under the home of the videos
# (WATERFALL_VIDEOS_HOME, default ~/waterfall-videos).
set -eu

[ $# -ge 2 ] || { echo "usage: sheets.sh <scenario> <seconds> [<seconds> …]" >&2; exit 2; }
name=$1
shift
take=${WATERFALL_VIDEOS_HOME:-$HOME/waterfall-videos}/renders/$name
[ -f "$take/$name.mp4" ] || { echo "sheets.sh: no take $take/$name.mp4" >&2; exit 1; }
sheets=$take/sheets
rm -rf "$sheets"
mkdir -p "$sheets"

i=0
for t in "$@"; do
    i=$((i + 1))
    ffmpeg -v error -y -ss "$t" -i "$take/$name.mp4" -frames:v 1 "$sheets/$(printf %03d "$i")-$t.png"
done

# Six frames a sheet, in the order of the times: the positional parameters hold the frames left.
set -- "$sheets"/*.png
j=0
while [ $# -gt 0 ]; do
    j=$((j + 1))
    if [ $# -gt 6 ]; then
        montage "$1" "$2" "$3" "$4" "$5" "$6" -tile 3x2 -geometry 960x540+4+4 "$sheets/sheet-$j.jpg"
        shift 6
    else
        montage "$@" -tile 3x2 -geometry 960x540+4+4 "$sheets/sheet-$j.jpg"
        shift $#
    fi
done
ls "$sheets"/sheet-*
