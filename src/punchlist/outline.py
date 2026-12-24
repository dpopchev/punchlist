"""The outline of punchlist -- the tasks of one task list as the middle column shows them."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace

from punchlist.task import Task, TaskStatus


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


def _placed_under(
    parent: Task, depth: int, children: dict[str, list[Task]]
) -> list[tuple[Task, int]]:
    """The task with its depth, then its subtasks one level deeper."""
    placed = [(parent, depth)]
    for child in _ordered(children.get(parent.id, [])):
        placed.extend(_placed_under(child, depth + 1, children))
    return placed


def _is_top(task: Task, ids: Collection[str]) -> bool:
    """Whether the task has no parent, or a parent that is not among the given tasks."""
    return task.parent is None or task.parent not in ids


def _arranged(tasks: Iterable[Task]) -> list[tuple[Task, int]]:
    """Each task with its depth, in the order of the rows; the one arrangement of both views.

    A task whose parent is not among the tasks stands at the top level, so none is dropped.
    """
    given = list(tasks)
    ids = {task.id for task in given}
    children: dict[str, list[Task]] = {}
    for task in given:
        if not _is_top(task, ids) and task.parent is not None:
            children.setdefault(task.parent, []).append(task)
    placed: list[tuple[Task, int]] = []
    for top in _ordered(task for task in given if _is_top(task, ids)):
        placed.extend(_placed_under(top, 0, children))
    return placed


def outline_of(tasks: Iterable[Task]) -> Outline:
    """The outline of the tasks of one task list, the first row selected.

    A task whose parent is not among the tasks stands at the top level, so none is dropped.
    """
    return Outline(
        tuple(
            Row(task.title, depth, task.status is TaskStatus.COMPLETED)
            for task, depth in _arranged(tasks)
        )
    )


def outline_tasks(tasks: Iterable[Task]) -> tuple[Task, ...]:
    """The tasks in the order of the rows, so the row at an index stands for the task there."""
    return tuple(task for task, _ in _arranged(tasks))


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


def _swapped_positions(tasks: Sequence[Task], first: Task, second: Task) -> tuple[Task, ...]:
    """The tasks with the two given ones holding each other's position, in the order given."""
    places = {first.id: second.position, second.id: first.position}
    return tuple(
        replace(task, position=places[task.id]) if task.id in places else task for task in tasks
    )


def _moved_tasks(tasks: Sequence[Task], index: int, step: int) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` exchanged with its sibling `step` places on.

    The siblings are the tasks under one parent, in the order of the rows; a task whose parent is
    not among the tasks is a top-level one. With no sibling there, or one of the same position,
    nothing is exchanged and the tasks are given back as they were.
    """
    arranged = outline_tasks(tasks)
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    task = arranged[index]
    ids = {each.id for each in tasks}
    parent = None if _is_top(task, ids) else task.parent
    siblings = _ordered(
        each for each in tasks if (None if _is_top(each, ids) else each.parent) == parent
    )
    place = siblings.index(task) + step
    if not 0 <= place < len(siblings) or siblings[place].position == task.position:
        return tuple(tasks)
    return _swapped_positions(tasks, task, siblings[place])


def moved_down_tasks(tasks: Sequence[Task], index: int) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` one place down among its siblings.

    It and the next sibling exchange their positions, so it goes below that sibling and the
    subtasks of that sibling, and its own subtasks, which stand under it, go with it. The tuple
    keeps its order, and the last sibling, a row past the last and a negative one leave the tasks
    as they were.
    """
    return _moved_tasks(tasks, index, 1)


def moved_up_tasks(tasks: Sequence[Task], index: int) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` one place up among its siblings.

    As `moved_down_tasks`, the first sibling being the one it leaves alone.
    """
    return _moved_tasks(tasks, index, -1)
