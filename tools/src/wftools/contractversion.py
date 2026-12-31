# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Write the version of the contract where the service reads the one it serves (US-5320, #6815).

Usage: ``python -m wftools.contractversion BUNDLE OUTPUT``, where BUNDLE is the bundled contract;
OUTPUT, a Python module, is written by ``make generate-server-models`` next to the models of the
service, and checked up to date with them (``make server-models-up-to-date``): ``info.version`` is
written once, in the contract, which the image of the service does not carry.
"""

import argparse
import re
import sys
from pathlib import Path
from typing import cast

import yaml

FORM = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
"""The form `UserSelf.contract_version` has in the contract."""

MODULE = """\
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
\"""The version of the contract, ``info.version``: written by ``make generate-server-models``.\"""

CONTRACT_VERSION = "{version}"
"""


def render(contract: str) -> str:
    """Give the module that names the version of a contract, written in YAML."""
    version = cast("dict[str, dict[str, object]]", yaml.safe_load(contract))["info"]["version"]
    if not isinstance(version, str) or FORM.fullmatch(version) is None:
        message = f"info.version is not three numbers: {version!r}"
        raise ValueError(message)
    return MODULE.format(version=version)


def main(arguments: list[str]) -> int:
    """Write the module of the version of the contract given."""
    parser = argparse.ArgumentParser(
        prog="wftools.contractversion",
        description="Write the version of the contract where the service reads it.",
    )
    parser.add_argument("bundle", type=Path, help="the bundled contract")
    parser.add_argument("output", type=Path, help="the module to write")
    options = parser.parse_args(arguments)
    contract = cast("Path", options.bundle).read_text(encoding="utf-8")
    cast("Path", options.output).write_text(render(contract), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
