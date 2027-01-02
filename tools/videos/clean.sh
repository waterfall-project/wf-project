#!/bin/sh
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only

# The take of a scenario without its burnt-in subtitles, for a player that shows its own (a .srt by
# language): clean.sh <scenario> writes renders/<scenario>/<scenario>-clean.mp4 under the home of the
# videos (WATERFALL_VIDEOS_HOME, default ~/waterfall-videos).
#
# The image is encoded again from the frames the engine kept, as the engine does but for the subtitles;
# the sound is the one of the take, copied, so that both versions are heard the same.
set -eu

[ $# -eq 1 ] || { echo "usage: clean.sh <scenario>" >&2; exit 2; }
name=$1
take=${WATERFALL_VIDEOS_HOME:-$HOME/waterfall-videos}/renders/$name
[ -f "$take/$name.mp4" ] && [ -f "$take/frames.txt" ] || { echo "clean.sh: no take of $name under $take" >&2; exit 1; }

# To the millisecond below: the copied sound must not outlast the image.
seconds=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$take/$name.mp4")
ffmpeg -v error -y -f concat -safe 0 -i "$take/frames.txt" -i "$take/$name.mp4" \
    -filter_complex "[0:v]fps=30,scale=1920:1080:flags=lanczos,format=yuv420p[v]" \
    -map "[v]" -map 1:a -c:a copy -c:v libx264 -crf 18 -preset medium \
    -t "$seconds" -movflags +faststart "$take/$name-clean.mp4"
echo "$take/$name-clean.mp4"
