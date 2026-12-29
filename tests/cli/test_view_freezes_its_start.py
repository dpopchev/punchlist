"""The real punch command freezes the objects alive once its view is ready.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path; it
has no address to reach and opens no browser. It is left with q once it has drawn, and the count
of the frozen objects is printed after it.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

_PROGRAM = """\
import gc
from punchlist.cli import main
try:
    main([])
except SystemExit:
    print(gc.get_freeze_count())
"""


def _frozen_after_punch(folder: Path) -> int:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
    }
    ran = subprocess.run(
        [sys.executable, "-c", _PROGRAM],
        cwd=folder,
        env=env,
        input="q",
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return int(ran.stdout)


def test_the_objects_alive_are_frozen_by_the_end_of_the_run(tmp_path: Path) -> None:
    assert _frozen_after_punch(tmp_path) > 0
