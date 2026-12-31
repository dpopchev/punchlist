"""The view of the real command run over the store of a folder, its keys sent through a pipe, shared
by the functional tests of the conflicts in the view.

The keys go one write at a time, each sent once the text the one before it brings is drawn; what the
view drew is read from its standard error with the escape sequences taken out. The folder is one
`google_standin.machine` made; the view is given no address, and it reaches none.
"""

import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

_ESCAPES = re.compile(r"\x1b\[[0-9;?>=]*[ -/]*[@-~]|\x1b[=>]")
# The most seconds the view takes to draw a first part, and those with nothing more that end a wait.
_DRAWN_WITHIN, _QUIET_AFTER = 20.0, 2.0


def run_view(
    folder: Path, steps: Sequence[tuple[str, str]], extra: Mapping[str, str] | None = None
) -> tuple[list[bool], int]:
    """Run `punch` over the store of the folder: for each step wait until its text is drawn after
    the keys of the step before, then send its keys. Whether each text was drawn, and the exit
    status; the wait ends early once a text was not drawn. `extra` adds variables to the view's
    environment or replaces them."""
    state = folder / "state"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(state / "token.json"),
        "PUNCHLIST_STORE_PATH": str(state / "store.json"),
        **(extra or {}),
    }
    process = subprocess.Popen(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    if process.stdin is None or process.stderr is None:
        raise RuntimeError("the view has no pipes")
    read, chunks = process.stderr.read, list[bytes]()

    def collect() -> None:
        while chunk := read(65536):
            chunks.append(chunk)

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()

    def is_drawn(text: str, since: int) -> bool:
        ends = time.monotonic() + _DRAWN_WITHIN
        count = since
        while time.monotonic() < ends:
            if len(chunks) > count:
                count, ends = len(chunks), time.monotonic() + _QUIET_AFTER
            drawn = b"".join(chunks[since:]).decode("utf-8", errors="replace")
            if text in _ESCAPES.sub("", drawn):
                return True
            time.sleep(0.02)
        return False

    seen: list[bool] = []
    since = 0
    try:
        for text, keys in steps:
            seen.append(is_drawn(text, since))
            if not seen[-1]:
                break
            since = len(chunks)
            process.stdin.write(keys.encode())
        status = process.wait(timeout=_DRAWN_WITHIN) if all(seen) else -1
    finally:
        process.kill()
        process.wait()
        reader.join()
        process.stdin.close()
        process.stderr.close()
    return seen, status
