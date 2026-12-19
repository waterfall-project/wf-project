# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The process apart that reads a workbook deposited, under a limit of its memory (US-5100).

Started by ``opened_workbook`` (``interface/workbook_reading``), its socket as its standard input
and its limit in ``WATERFALL_WORKBOOK_MEMORY``, it runs ``serve_reading``. It imports the opener
alone, not the interface of the exchanges whole, whose other files bring the database, the tables
and the formats: imported whole, a process holds some 181 MiB of address space, and takes 0.7 s,
where the process apart, ready, holds 83 and takes a fifth of a second (measured on 2026-12-19). So
the package ``interface`` is registered bare, its ``__init__`` left unrun, and only the files the
reading imports — the opener, the hardened parser, the damages — are loaded, from where they lie.
A file among them that imported a name of the package itself would fail here, the process apart
never ready: ``test_workbook_apart`` starts it, and sees it ready and light.
"""

import importlib
import os
import sys
import types
from pathlib import Path

_INTERFACE = "waterfall.core.exchanges.interface"
_READING = f"{_INTERFACE}.workbook_reading"


def main() -> None:
    """Read the workbook the process that serves gives, by its socket and under its limit."""
    limit = int(os.environ["WATERFALL_WORKBOOK_MEMORY"])
    package = types.ModuleType(_INTERFACE)
    package.__path__ = [str(Path(__file__).with_name("interface"))]
    sys.modules[_INTERFACE] = package
    importlib.import_module(_READING).serve_reading(sys.stdin.fileno(), limit)


if __name__ == "__main__":
    main()
