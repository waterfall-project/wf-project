# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The process apart that reads a workbook deposited, under a limit of its memory (US-5100).

Started by ``opened_workbook`` (``interface/workbook_reading``), with the end of a socket and the
limit, it runs ``serve_reading``. It imports the opener alone, not the interface of the exchanges
whole, whose other files bring the database, the tables and the formats: imported whole, a process
holds some 190 MiB of address space, and takes near two seconds, where the process apart, ready,
holds 83 and takes a fifth of a second (measured on 2026-12-19). So the package ``interface`` is
registered bare, its ``__init__`` left unrun, and only the files the reading imports — the opener,
the hardened parser, the damages — are loaded, from where they lie.
"""

import importlib
import sys
import types
from pathlib import Path

_INTERFACE = "waterfall.core.exchanges.interface"
_READING = f"{_INTERFACE}.workbook_reading"


def main(arguments: list[str]) -> None:
    """Read the workbook the process that serves gives, by the socket and under the limit named."""
    descriptor, limit = (int(argument) for argument in arguments)
    package = types.ModuleType(_INTERFACE)
    package.__path__ = [str(Path(__file__).with_name("interface"))]
    sys.modules[_INTERFACE] = package
    importlib.import_module(_READING).serve_reading(descriptor, limit)


if __name__ == "__main__":
    main(sys.argv[1:])
