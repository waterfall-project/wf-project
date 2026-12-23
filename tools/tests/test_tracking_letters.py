# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A lot cut with a letter from b to z in the tracking table of an epic (US-5010, #6831)."""

from typing import TYPE_CHECKING

from test_tracking import Issue, changed_lines

if TYPE_CHECKING:
    from pathlib import Path

LETTER_BODY = """\
## Ordre de réalisation

| # | US | Statut | Lot | Dépend de | Pas avec | État du lot | PR | Modèle |
|---|---|---|---|---|---|---|---|---|
| 1 | US-5010 #6665 | en cours | lot unique (#6700) | — | — | fusionné | #6701 | opus |
|   |   |   | US-5010b #6763 | US-5010 | — | fusionné | #6764 | sonnet |
|   |   |   | US-5010c #6786 | US-5010b | — | à faire | — | sonnet |
| 2 | US-1120 #2000 | en cours | L1 #2001 | — | — | fusionné | #2002 | opus |
|   |   |   | L2 #2003 | US-1120/L1 | — | fusionné | #2004 | opus |
|   |   |   | L2c #2005 | US-1120/L2 | — | à faire | — | sonnet |

## Constats ouverts

Aucun constat.
"""


def test_a_lot_cut_with_a_letter_after_b_is_found(tmp_path: Path) -> None:
    """US-5010: US-5010c and US-1120/L2c, a letter from b to z, go to « en cours »."""
    issue = Issue(tmp_path, LETTER_BODY)
    for lot in ("US-5010c", "US-1120/L2c"):
        assert issue.run("--lot", lot, "--state", "en cours")[0] == 0
    changed = [after for _, after in changed_lines(LETTER_BODY, issue.body)]
    assert [line.split("|")[4].strip() for line in changed] == ["US-5010c #6786", "L2c #2005"]
    assert [line.split("|")[7].strip() for line in changed] == ["en cours", "en cours"]
    code, message = issue.run("--lot", "US-5010A", "--state", "en cours")
    assert code != 0
    assert "from b to z" in message
