# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Translated subtitles of a take, timed as the French ones the engine wrote.

Usage: ``python3 subtitle_groups.py list <srt>`` numbers the lines of the narration, each a group
of contiguous subtitles; ``python3 subtitle_groups.py fill <srt> <translations.txt> <out.srt>``
spreads each translated line, one per line of the narration, over the subtitles of its group.

The engine cuts a line of the narration into subtitles that follow one another without a gap, and
leaves a gap between two lines: the groups are read back from the times, so that a translation
needs nothing but the take.
"""

import sys
import textwrap
from itertools import pairwise
from pathlib import Path

GAP = 0.08
"""Seconds between two subtitles, under which they belong to the same line of the narration."""

WIDTH = 44
"""The longest subtitle kept on one line, as in the engine."""

Subtitle = tuple[str, str, str]
"""A subtitle: when it starts, when it ends, its text on one line."""


def read(path: str) -> list[Subtitle]:
    """Return the subtitles of an SRT file."""
    subtitles: list[Subtitle] = []
    for block in Path(path).read_text(encoding="utf-8").strip().split("\n\n"):
        lines = block.split("\n")
        start, end = lines[1].split(" --> ")
        subtitles.append((start, end, " ".join(lines[2:])))
    return subtitles


def seconds(stamp: str) -> float:
    """Return the seconds an SRT time counts."""
    hours, minutes, rest = stamp.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest)


def groups(subtitles: list[Subtitle]) -> list[list[Subtitle]]:
    """Return the subtitles by line of the narration."""
    found = [[subtitles[0]]]
    for previous, current in pairwise(subtitles):
        if seconds(current[0]) - seconds(previous[1]) < GAP:
            found[-1].append(current)
        else:
            found.append([current])
    return found


def spread(group: list[Subtitle], text: str) -> list[str]:
    """Return the share of a translated line each subtitle of its group shows.

    A share is in proportion of the time its subtitle lasts, so that the translation is read at
    the pace the voice speaks the original.
    """
    words = text.split()
    total = sum(len(word) + 1 for word in words)
    durations = [seconds(end) - seconds(start) for start, end, _ in group]
    elapsed = 0.0
    taken = 0
    shares: list[str] = []
    for index, duration in enumerate(durations):
        elapsed += duration
        target = total * elapsed / sum(durations)
        piece: list[str] = []
        while taken < len(words) and (
            index == len(group) - 1
            or sum(len(word) + 1 for word in words[: taken + 1]) <= target + 3
            or not piece
        ):
            piece.append(words[taken])
            taken += 1
        line = " ".join(piece)
        if len(line) > WIDTH:
            # Two lines at most: what a third would hold stays on the second.
            first, *rest = textwrap.wrap(line, width=max(len(line) // 2 + 4, 20))
            line = first + ("\n" + " ".join(rest) if rest else "")
        shares.append(line)
    return shares


def fill(source: str, translations: str, target: str) -> int:
    """Write the translated subtitles of a take, and return 1 when a line has no translation."""
    found = groups(read(source))
    with Path(translations).open(encoding="utf-8") as handle:
        texts = [line.rstrip("\n") for line in handle if line.strip()]
    if len(texts) != len(found):
        print(f"{len(texts)} translations for {len(found)} lines of the narration", file=sys.stderr)
        return 1
    blocks: list[str] = []
    for group, text in zip(found, texts, strict=True):
        for (start, end, _), share in zip(group, spread(group, text), strict=True):
            blocks.append(f"{len(blocks) + 1}\n{start} --> {end}\n{share}")
    Path(target).write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    longest = max(len(line) for block in blocks for line in block.split("\n")[2:])
    print(f"{target}: {len(blocks)} subtitles, the longest line of {longest} characters")
    return 0


def main(arguments: list[str]) -> int:
    """List the lines of the narration of a take, or fill them with their translations."""
    match arguments:
        case ["list", source]:
            for number, group in enumerate(groups(read(source)), 1):
                print(f"{number}\t{len(group)}\t" + " ".join(text for _, _, text in group))
            return 0
        case ["fill", source, translations, target]:
            return fill(source, translations, target)
        case _:
            print(
                "usage: subtitle_groups.py list <srt> | fill <srt> <translations.txt> <out.srt>",
                file=sys.stderr,
            )
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
