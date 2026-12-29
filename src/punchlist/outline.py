"""The outline of punchlist -- the tasks of one task list as the middle column shows them."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from punchlist.task import Task, TaskStatus, arranged_tasks


@dataclass(frozen=True)
class Row:
    """One line of the outline: a title, its depth under the top level, and whether it is done."""

    title: str
    depth: int
    done: bool


@dataclass(frozen=True)
class Outline:
    """The rows of the tasks of a task list, in order, and the index of the selected one."""

    rows: tuple[Row, ...] = ()
    selected: int = 0


def outline_of(tasks: Iterable[Task], *, show_completed: bool = True) -> Outline:
    """The outline of the tasks of one task list, the first row selected.

    A task `shown_tasks` leaves out is left out. The subtasks of a parent that is not shown stand
    together at the top level, not indented, where that parent would stand among the open tasks, so
    no shown task is dropped.
    """
    return Outline(
        tuple(
            Row(task.title, depth, task.status is TaskStatus.COMPLETED)
            for task, depth in arranged_tasks(tasks, show_completed=show_completed)
        )
    )


def outline_tasks(tasks: Iterable[Task], *, show_completed: bool = True) -> tuple[Task, ...]:
    """The shown tasks in the order of the rows, so the row at an index stands for the task there.

    A task `shown_tasks` leaves out is left out. The subtasks of a parent that is not shown stand
    together at the top level, as in the rows.
    """
    return tuple(task for task, _ in arranged_tasks(tasks, show_completed=show_completed))


def selected_task(outline: Outline, tasks: Sequence[Task]) -> Task | None:
    """The task at the selected index of the tasks, None when there is none there."""
    if not outline.rows or outline.selected >= len(tasks):
        return None
    return tasks[outline.selected]


def moved_down_outline(outline: Outline) -> Outline:
    """The outline with the selection one row down, kept on the last row."""
    last = max(len(outline.rows) - 1, 0)
    return Outline(outline.rows, min(outline.selected + 1, last))


def moved_up_outline(outline: Outline) -> Outline:
    """The outline with the selection one row up, kept on the first row."""
    return Outline(outline.rows, max(outline.selected - 1, 0))


def outline_lines(outline: Outline) -> list[str]:
    """One line per row: the selection mark, two spaces per depth, the done mark, the title.

    An outline with no row gives no line.
    """
    return [
        ("> " if index == outline.selected else "  ")
        + "  " * row.depth
        + ("[x] " if row.done else "[ ] ")
        + row.title
        for index, row in enumerate(outline.rows)
    ]
