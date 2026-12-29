"""The real punch push removes the file of what Google listed that a pull kept beside the store.

The command runs in a subprocess with every path in a temporary folder, against the stand-in of the
functional tests on the loopback, over an invented store.
"""

from pathlib import Path

import pytest
from google_standin import machine, serving

from punchlist.store import Store, StoredList, pulled_store, with_retitled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_ALPHA = Task(
    "a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "00000010", False, ()
)
_PULLED = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_ALPHA,)),)))


def _files_after(folder: Path, title: str, *arguments: str) -> tuple[int, list[str]]:
    """The status of a push with the arguments and the files beside the store after it: a pull met
    Alpha retitled here and at Google, then Google was given the title, then the push ran."""
    status = -1
    for google in serving({"l1": "Errands"}, {"l1": (_ALPHA,)}):
        google.tasks["l1"][0]["title"] = "Alpha at Google"
        punch = machine(google, folder, with_retitled_task(_PULLED, 0, 0, "Alpha here"))
        pulled = punch("pull").returncode
        if pulled != 1:
            raise RuntimeError(f"punch pull ended with the status {pulled} and met no conflict")
        google.tasks["l1"][0]["title"] = title
        status = punch("push", *arguments).returncode
    return status, sorted(path.name for path in (folder / "state").iterdir())


_KEPT = ["store.google.json", "store.json", "token.json"]


def test_a_push_that_sends_removes_it(tmp_path: Path) -> None:
    assert _files_after(tmp_path, "Alpha") == (0, ["store.json", "token.json"])


def test_a_dry_run_leaves_it(tmp_path: Path) -> None:
    assert _files_after(tmp_path, "Alpha", "--dry-run") == (0, _KEPT)


def test_a_push_refused_leaves_it(tmp_path: Path) -> None:
    assert _files_after(tmp_path, "Alpha at Google") == (1, _KEPT)
