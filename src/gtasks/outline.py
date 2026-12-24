"""The outline of gtasks -- the tasks of one task list as the screen shows them, in their order."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass

from gtasks.task import Task, TaskStatus

NO_TASKS = "This task list holds no task."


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


def _ordered(tasks: Iterable[Task]) -> list[Task]:
    """The tasks by position compared as text, a tie settled by id."""
    return sorted(tasks, key=lambda task: (task.position, task.id))


def _rows_under(parent: Task, depth: int, children: dict[str, list[Task]]) -> list[Row]:
    """The row of the task, then those of its subtasks one level deeper."""
    rows = [Row(parent.title, depth, parent.status is TaskStatus.COMPLETED)]
    for child in _ordered(children.get(parent.id, [])):
        rows.extend(_rows_under(child, depth + 1, children))
    return rows


def _is_top(task: Task, ids: Collection[str]) -> bool:
    """Whether the task has no parent, or a parent that is not among the given tasks."""
    return task.parent is None or task.parent not in ids


def outline_of(tasks: Iterable[Task]) -> Outline:
    """The outline of the tasks of one task list, the first row selected.

    A task whose parent is not among the tasks stands at the top level, so none is dropped.
    """
    given = list(tasks)
    ids = {task.id for task in given}
    children: dict[str, list[Task]] = {}
    for task in given:
        if not _is_top(task, ids) and task.parent is not None:
            children.setdefault(task.parent, []).append(task)
    rows: list[Row] = []
    for top in _ordered(task for task in given if _is_top(task, ids)):
        rows.extend(_rows_under(top, 0, children))
    return Outline(tuple(rows))


def moved_down_outline(outline: Outline) -> Outline:
    """The outline with the selection one row down, kept on the last row."""
    last = max(len(outline.rows) - 1, 0)
    return Outline(outline.rows, min(outline.selected + 1, last))


def moved_up_outline(outline: Outline) -> Outline:
    """The outline with the selection one row up, kept on the first row."""
    return Outline(outline.rows, max(outline.selected - 1, 0))


def outline_lines(outline: Outline) -> list[str]:
    """One line per row: the selection mark, two spaces per depth, the done mark, the title.

    An outline with no row gives the one line NO_TASKS.
    """
    if not outline.rows:
        return [NO_TASKS]
    return [
        ("> " if index == outline.selected else "  ")
        + "  " * row.depth
        + ("[x] " if row.done else "[ ] ")
        + row.title
        for index, row in enumerate(outline.rows)
    ]
