"""A store that holds two levels of subtasks, as punch 0.1.0 could leave one, is shown as a
conflict by the next pull, also when Google holds nothing new."""

import pytest

from punchlist.pull import pull_outcome
from punchlist.side import Side
from punchlist.store import Store, StoredList, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_ERRANDS = TaskList("l1", "Errands", "")


def _task(task_id: str, position: str, parent: str | None = None) -> Task:
    """An invented open task, its title its id."""
    return Task(
        task_id, task_id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_A, _B = _task("a", "00000010"), _task("b", "00000020")
_SUB = _task("x", "00000001", "b")
_READ = Store((StoredList(_ERRANDS, (_A, _B, _SUB)),))


def _held() -> Store:
    """Bravo nested here over the pull that brought its subtask."""
    base = pulled_store(Store(), _READ).lists[0].base
    return Store((StoredList(_ERRANDS, (_A, _task("b", "5", "a"), _SUB), base),))


def test_it_ends_with_the_status_of_a_conflict() -> None:
    assert pull_outcome(_held(), _READ, force=False).status == 1


@pytest.mark.parametrize(("side", "parents"), [(Side.HERE, "a--"), (Side.GOOGLE, "--b")])
def test_a_side_leaves_one_level(side: Side, parents: str) -> None:
    store = pull_outcome(_held(), _READ, force=False, side=side).store
    tasks = () if store is None else store.lists[0].tasks
    held = {task.id: task.parent or "-" for task in tasks}
    assert "".join(held.get(task_id, "?") for task_id in "bax") == parents
