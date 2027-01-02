"""The view of the real command run over the store of a folder, its keys sent through a pipe, shared
by the functional tests of the conflicts in the view and of the pull and the push from it.

The keys go one write at a time, each sent once the text the one before it brings is drawn; what the
view drew is read from its standard error with the escape sequences taken out. A wait is for that
text and not for a time: the view may draw it in parts, with any pause between them. The folder is
one `google_standin.machine` made; the view reaches no address but one of this machine.
"""

import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

_ESCAPES = re.compile(r"\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b[=>]")
# The move of the cursor to a row and a column, counted from 1, ahead of what is drawn there.
_MOVE = re.compile(r"\x1b\[(\d+);(\d+)H")
# The most seconds one wait lasts, far more than a loaded machine needs: a view that still runs and
# never draws the text fails its test after them.
_WITHIN = 60.0


def _screen(drawn: str) -> str:
    """The rows the terminal shows after all that was drawn, a wide character counted as one."""
    rows = dict[int, str]()
    parts = _MOVE.split(drawn)
    for row, column, text in zip(parts[1::3], parts[2::3], parts[3::3], strict=True):
        shown, start = _ESCAPES.sub("", text).replace("\n", ""), int(column) - 1
        line = rows.get(int(row), "").ljust(start)
        rows[int(row)] = line[:start] + shown + line[start + len(shown) :]
    return "\n".join(rows.get(row, "").rstrip() for row in range(1, max(rows, default=0) + 1))


# A text to wait for and the keys to send once it is drawn, or what is called then and gives them.
Step = tuple[str, str | Callable[[], str]]


def run_view(
    folder: Path,
    steps: Sequence[Step],
    extra: Mapping[str, str] | None = None,
    within: float = _WITHIN,
    after_keys: float = _WITHIN,
) -> tuple[list[bool], int]:
    """Run `punch` over the store of the folder: for each step wait until its text is drawn after
    the keys of the step before, then send its keys. Whether each text was drawn, which is true
    of all once it returns, and the exit status.

    Raises `AssertionError`, saying what was on the screen, where the view ended before a text
    was drawn, or where the text of the last step was not drawn within `within` seconds. Any
    other wait, and the end of the view after the last keys, may take sixty seconds; `after_keys`
    shortens those between the first step and the last, for tests expected to fail there. `extra`
    adds variables to the view's environment or replaces them; with no address of the tasks there,
    it is one of this machine where nothing listens."""
    state = folder / "state"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(state / "token.json"),
        "PUNCHLIST_STORE_PATH": str(state / "store.json"),
        "PUNCHLIST_TASKS_API_URL": "http://127.0.0.1:9/tasks/v1",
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

    def drawn(since: int) -> str:
        return b"".join(chunks[since:]).decode("utf-8", errors="replace")

    def failure(what: str) -> AssertionError:
        return AssertionError(f"{what}; on the screen:\n{_screen(drawn(0))}")

    def wait_for(text: str, since: int, limit: float) -> None:
        ends = time.monotonic() + limit
        while True:
            status = process.poll()
            if status is not None:
                reader.join()  # all that the view drew is read before it is searched
            if text in _ESCAPES.sub("", drawn(since)):
                return
            if status is not None:
                raise failure(f"the view ended with the status {status} before it drew {text!r}")
            if time.monotonic() >= ends:
                raise failure(f"the view did not draw {text!r} within {limit:g} seconds")
            time.sleep(0.02)

    since = 0
    try:
        for number, (text, keys) in enumerate(steps, start=1):
            between = _WITHIN if number == 1 else after_keys
            wait_for(text, since, within if number == len(steps) else between)
            since = len(chunks)
            process.stdin.write((keys if isinstance(keys, str) else keys()).encode())
        try:
            status = process.wait(timeout=_WITHIN)
        except subprocess.TimeoutExpired:
            raise failure(f"the view did not end within {_WITHIN:g} seconds") from None
    finally:
        process.kill()
        process.wait()
        reader.join()
        process.stdin.close()
        process.stderr.close()
    return [True] * len(steps), status
