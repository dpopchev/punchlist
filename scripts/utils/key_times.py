"""The time the view takes to answer a key, in a real pseudo terminal, on an invented store.

The store holds 20 task lists of 100 tasks unless asked otherwise. The view is started on it, the
focus is put on the tasks, and j and k are pressed in turns of 50, so every press moves the
selection. A time runs from the key written to the first byte the view answers with. The next key
is written once the view has been quiet for a moment. At the end the view is given q.

The view runs in a folder made for the run, with an environment built from that folder alone, so
no file of the user and no setting of the caller is read or written and no address is reached.
"""

import argparse
import contextlib
import fcntl
import math
import os
import pty
import select
import struct
import subprocess
import sys
import tempfile
import termios
import time
from collections.abc import Sequence
from pathlib import Path

from punchlist.store import Store, StoredList, save_store, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

_PRESSES_ONE_WAY = 50
_START_QUIET_SECONDS = 1.0
_QUIET_SECONDS = 0.05
_ANSWER_SECONDS = 60.0
_STOP_SECONDS = 10.0


def _title(number: int) -> str:
    """The title of the task of that number: most short, some long, some not plain ASCII."""
    if number % 13 == 5:
        wide = "\u4e88\u5b9a\u8868\u3092\u78ba\u8a8d\u3059\u308b "
        return f"Task {number} {wide * 3}"
    if number % 11 == 4:
        return f"Task {number} \u00e9crire \u00e0 Zo\u00eb, na\u00efve caf\u00e9"
    if number % 5 == 3:
        return f"Task {number} " + "with a title that does not fit its column " * 2
    return f"Task {number} of the day"


def _task(list_number: int, number: int) -> Task:
    """One invented task: a third completed, some subtasks, some with notes of ten lines."""
    done = number % 3 == 2
    parent = f"t{list_number}-{number - 1}" if number % 7 == 1 else None
    notes = "\n".join(f"Line {line} of the notes" for line in range(10)) if number % 10 == 0 else ""
    return Task(
        id=f"t{list_number}-{number}",
        title=_title(number),
        notes=notes,
        status=TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION,
        due=None,
        completed="2026-01-01T00:00:00.000Z" if done else None,
        updated="",
        parent=parent,
        position=f"{number:020d}",
        hidden=False,
        links=(),
    )


def invented_store(lists: int, tasks: int) -> Store:
    """A store of `lists` task lists of `tasks` tasks each."""
    return Store(
        tuple(
            StoredList(
                TaskList(f"l{n}", f"Task list {n}", ""),
                tuple(_task(n, number) for number in range(tasks)),
            )
            for n in range(lists)
        )
    )


def percentile(times: Sequence[float], of_hundred: int) -> float:
    """The smallest of the times that `of_hundred` of a hundred of them do not pass."""
    ordered = sorted(times)
    return ordered[max(math.ceil(of_hundred * len(ordered) / 100), 1) - 1]


def summary_line(times: Sequence[float]) -> str:
    """The median, the 95th and the 99th of a hundred of the times in seconds, in milliseconds."""
    median, high, highest = (percentile(times, of) * 1000 for of in (50, 95, 99))
    return f"{len(times)} keys: median {median:.0f} ms, 95th {high:.0f} ms, 99th {highest:.0f} ms"


def pressed_keys(presses: int) -> str:
    """The keys pressed: j and k in turns of 50, so each moves in a task list of over 50 tasks."""
    turn = "j" * _PRESSES_ONE_WAY + "k" * _PRESSES_ONE_WAY
    return (turn * (presses // len(turn) + 1))[:presses]


def view_environment(folder: Path) -> dict[str, str]:
    """The whole environment of the view: every folder and file it names is inside `folder`."""
    return {
        "HOME": str(folder),
        "XDG_CACHE_HOME": str(folder / "cache"),
        "XDG_CONFIG_HOME": str(folder / "config"),
        "XDG_DATA_HOME": str(folder / "data"),
        "XDG_STATE_HOME": str(folder / "state"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "client.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "store.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "token.json"),
        "LANG": "C.UTF-8",
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
    }


def _read_until_quiet(terminal: int, quiet: float) -> None:
    """Read what the view writes until it has written nothing for `quiet` seconds."""
    while select.select([terminal], [], [], quiet)[0]:
        os.read(terminal, 65536)


def _answer_seconds(terminal: int, key: str) -> float:
    """Write the key and give the seconds until the first byte of the answer."""
    start = time.perf_counter()
    os.write(terminal, key.encode())
    if not select.select([terminal], [], [], _ANSWER_SECONDS)[0]:
        raise RuntimeError(f"the view did not answer {key!r}")
    seconds = time.perf_counter() - start
    _read_until_quiet(terminal, _QUIET_SECONDS)
    return seconds


def _stop(view: subprocess.Popen[bytes], terminal: int) -> None:
    """Give the view q and read what it still writes; one that has not ended then is killed."""
    deadline = time.monotonic() + _STOP_SECONDS
    # A view that has ended already refuses the write and the read of its terminal.
    with contextlib.suppress(OSError):
        os.write(terminal, b"q")
        while view.poll() is None and time.monotonic() < deadline:
            _read_until_quiet(terminal, _QUIET_SECONDS)
    with contextlib.suppress(subprocess.TimeoutExpired):
        view.wait(max(deadline - time.monotonic(), 0))
    if view.poll() is None:
        view.kill()
        view.wait()


def answer_times(folder: Path, store: Store, keys: str, *, columns: int, rows: int) -> list[float]:
    """Start the view over the store saved in `folder` and give the seconds each key took.

    Raises RuntimeError when the view draws nothing or does not answer a key, and OSError when it
    has ended before the last key.
    """
    folder = folder.resolve()
    save_store(folder / "store.json", store, write_text=write_store_text)
    terminal, side = pty.openpty()
    fcntl.ioctl(side, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
    view = subprocess.Popen(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        stdin=side,
        stdout=side,
        stderr=side,
        cwd=folder,
        env=view_environment(folder),
        start_new_session=True,
    )
    os.close(side)
    try:
        if not select.select([terminal], [], [], _ANSWER_SECONDS)[0]:
            raise RuntimeError("the view drew nothing")
        _read_until_quiet(terminal, _START_QUIET_SECONDS)
        _answer_seconds(terminal, "l")
        return [_answer_seconds(terminal, key) for key in keys]
    finally:
        _stop(view, terminal)
        os.close(terminal)


def main(argv: Sequence[str] | None = None) -> None:
    """Measure and print the median, the 95th and the 99th of a hundred."""
    parser = argparse.ArgumentParser(description="Time the answers of the view to j and k.")
    parser.add_argument("--lists", type=int, default=20)
    parser.add_argument("--tasks", type=int, default=100)
    parser.add_argument("--presses", type=int, default=200)
    parser.add_argument("--columns", type=int, default=110)
    parser.add_argument("--rows", type=int, default=40)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:
        times = answer_times(
            Path(folder),
            invented_store(args.lists, args.tasks),
            pressed_keys(args.presses),
            columns=args.columns,
            rows=args.rows,
        )
    print(summary_line(times))


if __name__ == "__main__":
    main()
