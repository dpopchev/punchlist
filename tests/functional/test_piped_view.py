"""The waits of `piped_view` for the view of the real command: a view that draws the wrong thing
still fails its test, and says what was on the screen.

The view runs over an invented store inside a temporary folder; it is given no address and reaches
none. A test that needs a wait to run out gives a short limit, and none measures a time.
"""

from pathlib import Path

import pytest
from piped_view import run_view

from punchlist.store import Store, StoredList, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_NEVER = "a text the view never draws"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A folder with a store of one task titled Alpha."""
    task = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
    store = Store((StoredList(TaskList("l1", "Errands", ""), (task,)),))
    write_store_text(tmp_path / "state" / "store.json", store_to_text(store))
    return tmp_path


def _failure(folder: Path, keys: str, within: float = 60.0) -> str:
    """What the wait for a text never drawn says, after those keys were sent to the first frame."""
    with pytest.raises(AssertionError) as raised:
        run_view(folder, [("Alpha", keys), (_NEVER, "")], within=within)
    return str(raised.value)


def test_a_view_that_ended_without_the_text_fails_and_says_its_status(folder: Path) -> None:
    said = f"the view ended with the status 0 before it drew {_NEVER!r}"
    assert _failure(folder, "q").startswith(said)


def test_a_view_that_runs_and_never_draws_the_text_fails_at_the_limit(folder: Path) -> None:
    said = f"the view did not draw {_NEVER!r} within 5 seconds"
    assert _failure(folder, "", within=5).startswith(said)


def test_the_failure_shows_what_was_on_the_screen(folder: Path) -> None:
    assert "Alpha" in _failure(folder, "q").partition("on the screen:\n")[2]
