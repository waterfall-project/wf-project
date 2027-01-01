# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5320] The version of the contract, written where the service reads it (#6815)."""

from typing import TYPE_CHECKING

import pytest

from wftools import contractversion

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5320")


def test_the_module_names_the_version_of_the_contract_given(tmp_path: Path) -> None:
    bundle, output = tmp_path / "bundle.yaml", tmp_path / "version.py"
    bundle.write_text("info:\n  title: Waterfall\n  version: 12.3.45\n", encoding="utf-8")
    assert contractversion.main([str(bundle), str(output)]) == 0
    assert output.read_text(encoding="utf-8").endswith('\nCONTRACT_VERSION = "12.3.45"\n')


@pytest.mark.parametrize("version", ["1.14", "1.14.0-rc1", "'1.14.0\\n'", "null"])
def test_a_version_the_contract_would_not_let_served_is_refused(version: str) -> None:
    with pytest.raises(ValueError, match=r"info\.version is not three numbers"):
        contractversion.render(f"info:\n  version: {version}\n")
