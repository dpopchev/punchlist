"""The real punch pull keeps what Google lists in a file beside the store while a conflict waits.

The command runs in a subprocess with every path in a temporary folder, against the stand-in of the
functional tests on the loopback, over an invented store.
"""

from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving

from punchlist.store import Store, StoredList, pulled_store, store_from_text, with_retitled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_ALPHA = Task(
    "a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "00000010", False, ()
)
_PULLED = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_ALPHA,)),)))


def _met_a_conflict(google: Google, folder: Path) -> Punch:
    """The machine after a pull that met Alpha retitled here and at Google."""
    google.tasks["l1"][0]["title"] = "Alpha at Google"
    punch = machine(google, folder, with_retitled_task(_PULLED, 0, 0, "Alpha here"))
    status = punch("pull").returncode
    if status != 1:
        raise RuntimeError(f"punch pull ended with the status {status} where a conflict gives 1")
    return punch


def _files(folder: Path) -> list[str]:
    """The names of the files in the folder of the store."""
    return sorted(path.name for path in (folder / "state").iterdir())


def test_a_pull_that_meets_a_conflict_keeps_what_google_lists_beside_the_store(
    tmp_path: Path,
) -> None:
    for google in serving({"l1": "Errands"}, {"l1": (_ALPHA,)}):
        _met_a_conflict(google, tmp_path)
        kept = store_from_text((tmp_path / "state" / "store.google.json").read_text("utf-8"))
        assert [task.title for task in kept.lists[0].tasks] == ["Alpha at Google"]


@pytest.mark.parametrize("option", ["--mine", "--theirs", "--force"])
def test_a_pull_that_leaves_no_conflict_removes_it(tmp_path: Path, option: str) -> None:
    for google in serving({"l1": "Errands"}, {"l1": (_ALPHA,)}):
        punch = _met_a_conflict(google, tmp_path)
        kept = _files(tmp_path)
        punch("pull", option)
        assert (kept, _files(tmp_path)) == (
            ["store.google.json", "store.json", "token.json"],
            ["store.json", "token.json"],
        )
