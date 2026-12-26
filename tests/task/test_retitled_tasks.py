"""The change of the title of a task: the title alone changes, no clock, no other task."""

import pytest

from punchlist.task import Link, Task, TaskStatus, retitled_tasks

pytestmark = pytest.mark.model


def _task(
    id: str, position: str, parent: str | None = None, *, hidden: bool = False, done: bool = False
) -> Task:
    """An invented task whose title is its id, with every other field filled."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    link = Link("email", "mail", "https://example.invalid/mail")
    due = "2026-02-01T00:00:00.000Z"
    return Task(id, id, "notes", status, due, completed, "u", parent, position, hidden, (link,))


# Drawn: a, a1, b; h is hidden and no row.
_TASKS = (_task("b", "3"), _task("h", "2", hidden=True), _task("a1", "1", "a"), _task("a", "1"))


def _titles(tasks: tuple[Task, ...]) -> list[str]:
    """The titles in the order of the tuple."""
    return [task.title for task in tasks]


class TestTheRowRetitled:
    def test_the_task_of_the_row_takes_the_title(self) -> None:
        assert _titles(retitled_tasks(_TASKS, 0, "Zed")) == ["b", "h", "a1", "Zed"]

    def test_a_row_below_a_subtree_reaches_the_task_drawn_there(self) -> None:
        assert _titles(retitled_tasks(_TASKS, 2, "Zed")) == ["Zed", "h", "a1", "a"]

    def test_a_subtask_is_reached(self) -> None:
        assert _titles(retitled_tasks(_TASKS, 1, "Zed")) == ["b", "h", "Zed", "a"]

    def test_the_hidden_task_is_never_reached(self) -> None:
        assert all(retitled_tasks(_TASKS, row, "Zed")[1] == _TASKS[1] for row in range(3))

    def test_nothing_but_the_title_of_that_task_changes(self) -> None:
        task = retitled_tasks((_task("a", "1", done=True),), 0, "Zed")[0]
        assert task == Task(
            "a",
            "Zed",
            "notes",
            TaskStatus.COMPLETED,
            "2026-02-01T00:00:00.000Z",
            "2026-01-02T10:00:00.000Z",
            "u",
            None,
            "1",
            False,
            (Link("email", "mail", "https://example.invalid/mail"),),
        )

    def test_the_other_tasks_are_the_same_in_the_same_order(self) -> None:
        kept = [task for task in retitled_tasks(_TASKS, 0, "Zed") if task.title != "Zed"]
        assert kept == list(_TASKS[:3])


class TestTheTasksAsTheyWere:
    def test_a_row_past_the_last_changes_nothing(self) -> None:
        assert retitled_tasks(_TASKS, 3, "Zed") == _TASKS

    def test_a_negative_row_changes_nothing(self) -> None:
        assert retitled_tasks(_TASKS, -1, "Zed") == _TASKS

    def test_the_title_it_holds_already_changes_nothing(self) -> None:
        assert retitled_tasks(_TASKS, 0, "a") == _TASKS

    def test_no_task_changes_nothing(self) -> None:
        assert retitled_tasks((), 0, "Zed") == ()
