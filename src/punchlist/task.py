"""The tasks of a task list -- the Task type, its status and links, its form of Google, which of
them are shown, and the order of the shown ones under a parent, the open ones first and the
completed ones below them, with the moves among the siblings
and the change of a task to the other status, the change of its title, of its notes and of its due
date, a task made the last subtask of the top-level task above it or a top-level task again below
its parent, a task added among its siblings, the position of a task between two others, with the
base of a pull -- the tasks as the last pull brought them -- and the count of the tasks changed
since, the body of the PATCH that sends a task changed here, the body of the POST that makes a
task added here, the removal of a task with the tasks below it, and the merge of the tasks of a
task list by a pull, which keeps the changes made here, takes those of Google and names each task
changed on both sides as a conflict.

An entry of the base holds the title, the notes and the due date of its task, so a change of any
of them made on this machine counts, and a store written before an entry held one reads it as
the task holds it."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from typing import assert_never


class TaskError(ValueError):
    """An item of the tasks answer does not hold a task."""


class TaskStatus(StrEnum):
    """The two statuses of a task, each the word Google gives."""

    NEEDS_ACTION = "needsAction"
    COMPLETED = "completed"


@dataclass(frozen=True)
class Link:
    """A link attached to a task: its type, its description and its address."""

    type: str
    description: str
    link: str


@dataclass(frozen=True)
class Task:
    """One thing to do, as Google gives it; times and position stay the text of Google.

    The position is compared as text among the siblings under one parent, so it is kept as is.
    """

    id: str
    title: str
    notes: str
    status: TaskStatus
    due: str | None
    completed: str | None
    updated: str
    parent: str | None
    position: str
    hidden: bool
    links: tuple[Link, ...]


def _text(raw: Mapping[str, object], key: str, what: str) -> str:
    """The text at `key`, empty when absent; raises TaskError when it is no text."""
    value = raw.get(key, "")
    if not isinstance(value, str):
        raise TaskError(f"the {what} has a {key} that is no text")
    return value


def _text_or_none(raw: Mapping[str, object], key: str) -> str | None:
    """The text at `key`, None when absent or null; raises TaskError when it is no text."""
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TaskError(f"the task has a {key} that is no text")
    return value


def _link_from_json(raw: object) -> Link:
    """Build a link from one item of the links; raises TaskError for a value of no shape."""
    if not isinstance(raw, dict):
        raise TaskError("a link of the task is no object")
    return Link(
        _text(raw, "type", "link"), _text(raw, "description", "link"), _text(raw, "link", "link")
    )


def _status_from_json(raw: Mapping[str, object]) -> TaskStatus:
    """The status at `status`, needsAction when absent; raises TaskError outside the enum."""
    word = raw.get("status", TaskStatus.NEEDS_ACTION.value)
    try:
        return TaskStatus(word)
    except ValueError:
        raise TaskError(f"the task has the status {word!r}, which Google does not give") from None


def task_from_json(raw: object) -> Task:
    """Build the task from one item of the tasks answer; the other keys of Google are dropped.

    Raises TaskError for a value that is no object, an item with no id, a status outside the
    enum, a value of the wrong type, links that are no list or a link that is no object.
    """
    if not isinstance(raw, dict):
        raise TaskError("the task is no object")
    identity = raw.get("id")
    if not isinstance(identity, str) or not identity:
        raise TaskError("the task has no id")
    hidden = raw.get("hidden", False)
    if not isinstance(hidden, bool):
        raise TaskError("the task has a hidden that is no bool")
    links = raw.get("links", [])
    if not isinstance(links, list):
        raise TaskError("the links of the task are no list")
    return Task(
        id=identity,
        title=_text(raw, "title", "task"),
        notes=_text(raw, "notes", "task"),
        status=_status_from_json(raw),
        due=_text_or_none(raw, "due"),
        completed=_text_or_none(raw, "completed"),
        updated=_text(raw, "updated", "task"),
        parent=_text_or_none(raw, "parent"),
        position=_text(raw, "position", "task"),
        hidden=hidden,
        links=tuple(_link_from_json(link) for link in links),
    )


def task_to_json(task: Task) -> dict[str, object]:
    """The keys of Google for the task, every one written, None kept."""
    return {
        "id": task.id,
        "title": task.title,
        "notes": task.notes,
        "status": task.status.value,
        "due": task.due,
        "completed": task.completed,
        "updated": task.updated,
        "parent": task.parent,
        "position": task.position,
        "hidden": task.hidden,
        "links": [
            {"type": link.type, "description": link.description, "link": link.link}
            for link in task.links
        ],
    }


def _ordered(tasks: Iterable[Task]) -> list[Task]:
    """The tasks by position compared as text, a tie settled by id."""
    return sorted(tasks, key=lambda task: (task.position, task.id))


def _grouped(tasks: Iterable[Task]) -> list[Task]:
    """The open tasks by position, then the completed tasks by position; the order of the column.

    Position is compared as text and a tie is settled by id, within each of the two groups. The
    one order the column draws under one parent, the top level included; it writes nothing.
    """
    return sorted(
        tasks, key=lambda task: (task.status is TaskStatus.COMPLETED, task.position, task.id)
    )


def _placed_under(
    parent: Task, depth: int, children: dict[str, list[Task]]
) -> list[tuple[Task, int]]:
    """The task with its depth, then its subtasks one level deeper, open ones first."""
    placed = [(parent, depth)]
    for child in _grouped(children.get(parent.id, [])):
        placed.extend(_placed_under(child, depth + 1, children))
    return placed


def shown_tasks(tasks: Iterable[Task], *, show_completed: bool = True) -> list[Task]:
    """The tasks the view shows, in the order given; the one home of that rule.

    A completed task is shown when `show_completed` is true, whether Google marks it hidden or not,
    since Google marks hidden what its own clients complete. An open task is shown unless Google
    marks it hidden. A subtask of a task not shown is kept, its `parent` naming a task no longer
    shown. The tasks not shown stay in the store; they are only not given here.
    """
    return [
        task
        for task in tasks
        if (show_completed if task.status is TaskStatus.COMPLETED else not task.hidden)
    ]


def _home(task: Task, stored: Collection[str]) -> str | None:
    """The id of the parent a task stands under, None at the top level.

    A parent the store holds is the home of its subtasks whether it is shown or not; a parent the
    store does not hold leaves its subtask at the top level.
    """
    return task.parent if task.parent in stored else None


def _place_key(task: Task) -> tuple[bool, str, str]:
    """The key a task is placed by among the top-level tasks: its group, position and id."""
    return (task.status is TaskStatus.COMPLETED, task.position, task.id)


def arranged_tasks(tasks: Iterable[Task], *, show_completed: bool = True) -> list[tuple[Task, int]]:
    """Each shown task with its depth, in the order of the rows; the one arrangement of both views.

    Under each parent, the top level included, the open tasks come first by position and the
    completed ones below them by position, a completed parent standing below with all its
    subtasks. A task `shown_tasks` leaves out is left out. The subtasks of a parent that is not
    shown stand together at the top level, among the open tasks at the position of that parent,
    in their own order and not indented, whatever the status of that parent; a task whose parent
    the store does not hold stands at the top level by its own place, so no shown task is
    dropped.
    """
    held = list(tasks)
    stored = {task.id: task for task in held}
    given = shown_tasks(held, show_completed=show_completed)
    shown = {task.id for task in given}
    children: dict[str, list[Task]] = {}
    tops: list[Task] = []
    for task in given:
        home = _home(task, stored)
        if home is None:
            tops.append(task)
        else:
            children.setdefault(home, []).append(task)
    units = [(_place_key(top), _placed_under(top, 0, children)) for top in tops]
    for parent, subtasks in children.items():
        if parent not in shown:
            standing = [
                placed for each in _grouped(subtasks) for placed in _placed_under(each, 0, children)
            ]
            units.append(((False, stored[parent].position, parent), standing))
    return [placed for _, unit in sorted(units, key=lambda unit: unit[0]) for placed in unit]


def _swapped_positions(tasks: Sequence[Task], first: Task, second: Task) -> tuple[Task, ...]:
    """The tasks with the two given ones holding each other's position, in the order given."""
    places = {first.id: second.position, second.id: first.position}
    return tuple(
        replace(task, position=places[task.id]) if task.id in places else task for task in tasks
    )


def _under_parent_of(tasks: Sequence[Task], task: Task, *, show_completed: bool) -> list[Task]:
    """The shown tasks under the parent of `task`, `task` among them, in no order.

    A task `shown_tasks` leaves out is never one. The subtasks of a parent that is not shown are
    siblings of one another and of no top-level task; a task whose parent the store does not hold
    is a top-level one.
    """
    stored = {each.id for each in tasks}
    shown = shown_tasks(tasks, show_completed=show_completed)
    return [each for each in shown if _home(each, stored) == _home(task, stored)]


def _siblings(tasks: Sequence[Task], task: Task, *, show_completed: bool) -> list[Task]:
    """The shown tasks under the parent of `task`, `task` among them, by position alone.

    The two groups are not told apart, so the neighbors of a position are those the store gives.
    """
    return _ordered(_under_parent_of(tasks, task, show_completed=show_completed))


def _column_siblings(tasks: Sequence[Task], task: Task, *, show_completed: bool) -> list[Task]:
    """The shown tasks under the parent of `task`, `task` among them, in the order of the rows.

    The open ones come first and the completed ones below them, each group by position.
    """
    return _grouped(_under_parent_of(tasks, task, show_completed=show_completed))


def task_above(tasks: Sequence[Task], task: Task) -> Task | None:
    """The sibling drawn right above `task` in its column, None for the first one of its parent.

    The siblings are those shown with the completed tasks shown, the open ones first, a subtask
    standing among the subtasks of its parent alone. A task the view hides is placed among them
    where it would be drawn, and is itself never the one above another.
    """
    shown = _under_parent_of(tasks, task, show_completed=True)
    siblings = _grouped([*(each for each in shown if each.id != task.id), task])
    place = siblings.index(task)
    return siblings[place - 1] if place > 0 else None


def _moved_tasks(
    tasks: Sequence[Task], index: int, step: int, *, show_completed: bool
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` exchanged with its sibling `step` places on.

    The row is a row of the shown tasks. The siblings are the shown tasks under one parent, in the
    order of the rows, so a task not shown is never one; the siblings of a subtask of a parent that
    is not shown are its other subtasks and no top-level task. The sibling must be of the same
    status: the last open task has none below it and the first completed task none above it, so a
    task never passes the other group.
    With no sibling there, or one of the same position, nothing is exchanged and the tasks are
    given back as they were. A hidden task, and a task of the other group between the two by
    position, keeps its position, and only the two exchanged change.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    task = arranged[index]
    siblings = _column_siblings(tasks, task, show_completed=show_completed)
    place = siblings.index(task) + step
    if not 0 <= place < len(siblings) or siblings[place].position == task.position:
        return tuple(tasks)
    if siblings[place].status is not task.status:
        return tuple(tasks)
    return _swapped_positions(tasks, task, siblings[place])


def moved_down_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` one place down among its siblings.

    It and the next shown sibling of its own group, open or completed, exchange their positions, a
    hidden one or one of the other group between them standing still, so it goes below that
    sibling and the subtasks of that sibling, and its own subtasks, which stand under it, go with
    it. The tuple keeps its order, and the last shown sibling of its group, a row past the last
    and a negative one leave the tasks as they were.
    """
    return _moved_tasks(tasks, index, 1, show_completed=show_completed)


def moved_up_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` one place up among its siblings.

    As `moved_down_tasks`, the first sibling of its group being the one it leaves alone.
    """
    return _moved_tasks(tasks, index, -1, show_completed=show_completed)


def toggled_task(task: Task) -> Task:
    """The task with the other status: open becomes completed, completed becomes open.

    The completed time is kept as it is: a completed task made open keeps the time it had, so
    marked done again it gets that time back, and an open task made completed keeps the time it
    holds, none when it never had one, since the clock is not read on this machine. A completed
    task that Google marked hidden is no longer hidden once opened, as at Google, so it stays
    shown. Every other field stays as it was.
    """
    match task.status:
        case TaskStatus.NEEDS_ACTION:
            return replace(task, status=TaskStatus.COMPLETED)
        case TaskStatus.COMPLETED:
            return replace(task, status=TaskStatus.NEEDS_ACTION, hidden=False)
        case _:
            assert_never(task.status)


def toggled_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` given the other status.

    The row is a row of the shown tasks, so a task not shown is never reached; its subtasks and its
    parent keep their status. The tuple keeps its order and every other task, and a row past the
    last and a negative one leave the tasks as they were.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    chosen = arranged[index]
    return tuple(toggled_task(task) if task.id == chosen.id else task for task in tasks)


def retitled_tasks(
    tasks: Sequence[Task], index: int, title: str, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` given that title, and no other field changed.

    The row is a row of the shown tasks, so a task not shown is never reached. The tuple keeps its
    order and every other task, the position and the updated time of the task included, since the
    clock is not read on this machine. A row past the last, a negative one and a title the task
    holds already leave the tasks as they were. The title is taken as given: dropping its spaces
    is the work of the view.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    chosen = arranged[index]
    return tuple(replace(task, title=title) if task.id == chosen.id else task for task in tasks)


def noted_tasks(
    tasks: Sequence[Task], index: int, notes: str, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` given those notes, and no other field changed.

    As `retitled_tasks`: a task not shown is never reached, the order, the position and the
    updated time stay, and a row that is not there and notes the task holds already leave the tasks
    as they were. The notes are taken as given: their limit is the work of the view.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    chosen = arranged[index]
    return tuple(replace(task, notes=notes) if task.id == chosen.id else task for task in tasks)


def dated_tasks(
    tasks: Sequence[Task], index: int, due: str | None, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` given that due date, None for none.

    As `retitled_tasks`: a task not shown is never reached, the order, the position and the
    updated time stay, and a row that is not there and a due date the task holds already leave the
    tasks as they were. The due date is taken as given, in the form of Google (`due_of_day`).
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    chosen = arranged[index]
    return tuple(replace(task, due=due) if task.id == chosen.id else task for task in tasks)


def due_of_day(day: date) -> str:
    """The due date of Google for that day: midnight UTC, as Google gives it.

    Google keeps the day alone and discards the time, so the time is always midnight.

    >>> due_of_day(date(2027, 1, 15))
    '2027-01-15T00:00:00.000Z'
    """
    return f"{day.isoformat()}T00:00:00.000Z"


def subtree_ids(tasks: Iterable[Task], root: str) -> set[str]:
    """The id of the task `root` and the ids of every task below it, by the parent each names.

    A task not shown is one below it as well as a shown one, whatever stands between them.
    """
    children: dict[str, list[str]] = {}
    for task in tasks:
        if task.parent is not None:
            children.setdefault(task.parent, []).append(task.id)
    found = {root}
    pending = [root]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in found:
                found.add(child)
                pending.append(child)
    return found


def removed_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks without the one in the row at `index` and every task below it.

    The row is a row of the shown tasks, so a task not shown is never reached, but its subtasks are
    those of the parent they name: the ones not shown below the task go with it, so no task is left
    naming a parent that is gone. The other tasks keep their order and every field, the positions
    of the siblings included. A row past the last and a negative one leave the tasks as they were.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    gone = subtree_ids(tasks, arranged[index].id)
    return tuple(task for task in tasks if task.id not in gone)


# The symbols of a position, in the order they sort as text: the digits of Google and the full
# stop, which sorts below them and is one a position Google gives never holds.
_SYMBOLS = ".0123456789"

# The symbol a position grows by when it has no bound above, or is cut between two next ones.
_MIDDLE = "5"


def _is_position(text: str) -> bool:
    """Whether the text holds symbols of a position alone, the empty text included."""
    return all(char in _SYMBOLS for char in text)


def _rank(text: str, index: int) -> int:
    """The rank of the symbol of the text at the index, 0 past its end."""
    return _SYMBOLS.index(text[index]) if index < len(text) else 0


def _between(lower: str, upper: str) -> str | None:
    """A position strictly between `lower` and `upper`, where `lower` sorts before `upper`.

    It keeps what both begin with and then takes a symbol between theirs; where theirs are next to
    each other it takes the symbol of `lower` and follows what `lower` has left with the middle
    symbol. The position never ends in the full stop, so a place is left above it and below it.
    """
    shared = 0
    while shared < len(upper) and _rank(lower, shared) == _SYMBOLS.index(upper[shared]):
        shared += 1
    if shared == len(upper):
        return None
    low, high = _rank(lower, shared), _SYMBOLS.index(upper[shared])
    if high - low > 1:
        return upper[:shared] + _SYMBOLS[(low + high + 1) // 2]
    return upper[:shared] + _SYMBOLS[low] + lower[shared + 1 :] + _MIDDLE


def position_between(lower: str | None, upper: str | None) -> str | None:
    """A position that sorts, as text, strictly after `lower` and strictly before `upper`.

    None for a bound is no bound: a position for a task with no sibling at all, before the first
    one or after the last one. Positions are text of the digits Google gives, compared as text, so
    a shorter text sorts before a longer one it begins; the full stop is added below the digits so
    that a place is left under the first position of Google, which is a run of zeros. The position
    given never ends in the full stop, so a place is left above it and below it, and no position
    of another task changes. None when no text sorts between: the bounds are equal or in the wrong
    order, a bound holds another symbol, or the upper one is the lower one and full stops.
    """
    low = lower or ""
    if not _is_position(low) or not _is_position(upper or ""):
        return None
    if upper is None:
        return low + _MIDDLE
    return _between(low, upper) if low < upper else None


def _with_parent_and_position(
    tasks: Sequence[Task], chosen: Task, parent: str | None, position: str | None
) -> tuple[Task, ...]:
    """The tasks with `chosen` given that parent and position; as they were for a position none."""
    if position is None:
        return tuple(tasks)
    return tuple(
        replace(task, parent=parent, position=position) if task.id == chosen.id else task
        for task in tasks
    )


def indented_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the one in the row at `index` made the last subtask of the task above it.

    The row is a row of the shown tasks. The task above is the shown top-level sibling just before
    the task in the order of the rows, open ones first, whatever row it stands in, so a subtask of
    that task drawn between them is passed and a task not shown is never it. The task takes the id
    of that task as its parent and a position after every subtask it holds, the ones not shown too,
    made by `position_between`; no other task changes. Google keeps one level, so the tasks come
    back as they were for a row that is not there, a task that has a parent, a task that has a
    subtask, the ones not shown too, the first shown sibling, which has no task above it, a task
    above that has a parent itself, and a place that is none.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    task = arranged[index]
    siblings = _column_siblings(tasks, task, show_completed=show_completed)
    place = siblings.index(task)
    if task.parent is not None or place == 0 or any(each.parent == task.id for each in tasks):
        return tuple(tasks)
    above = siblings[place - 1]
    if above.parent is not None:
        return tuple(tasks)
    last = max((each.position for each in tasks if each.parent == above.id), default=None)
    return _with_parent_and_position(tasks, task, above.id, position_between(last, None))


def outdented_tasks(
    tasks: Sequence[Task], index: int, *, show_completed: bool = True
) -> tuple[Task, ...]:
    """The tasks with the subtask in the row at `index` made a top-level task below its parent.

    The row is a row of the shown tasks. The task loses its parent and takes a position, made by
    `position_between`, that sorts just after its former parent and before the next shown top-level
    task by position, so it is drawn right after the former parent and what is left of its
    subtasks when both hold the same status, and else at its place by position in its own group;
    no other task changes. The tasks come back as they were for a row that is not there, a task
    drawn at the top level, a subtask whose parent is hidden among them, and a place that is none.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    task = arranged[index]
    shown = {each.id: each for each in shown_tasks(tasks, show_completed=show_completed)}
    parent = shown.get(task.parent) if task.parent is not None else None
    if parent is None:
        return tuple(tasks)
    siblings = _siblings(tasks, parent, show_completed=show_completed)
    place = siblings.index(parent)
    after = siblings[place + 1].position if place + 1 < len(siblings) else None
    return _with_parent_and_position(tasks, task, None, position_between(parent.position, after))


def _new_task(task_id: str, title: str, parent: str | None, position: str) -> Task:
    """An open task made on this machine: no notes, no time of any kind, no link."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


def added_tasks(
    tasks: Sequence[Task],
    index: int,
    *,
    title: str,
    task_id: str,
    below: bool,
    show_completed: bool = True,
) -> tuple[Task, ...]:
    """The tasks with a new open task of that title and id beside the one in the row at `index`.

    The row is a row of the shown tasks. The new task has the parent of that task and a position
    that sorts, among its shown siblings by position, just below it (`below`) or just above it, so
    the column draws it, being open, right after the task and its subtasks, or right before it,
    when that task is open too, and among the open tasks at that place by position when it is
    completed. It is the last of the
    tuple, and no other task changes, not even in its position. It holds no notes, no time and no
    link: the clock is not read on this machine. A task list that shows no task, as one with none
    or with hidden tasks alone, gets its first task at the top level at row 0. A row that is not
    there, an id the tasks hold, and a place that is none, as beside a sibling of the same
    position, give the tasks as they were.
    """
    arranged = [task for task, _ in arranged_tasks(tasks, show_completed=show_completed)]
    if any(task.id == task_id for task in tasks):
        return tuple(tasks)
    if not arranged:
        return (*tasks, _new_task(task_id, title, None, _MIDDLE))
    if not 0 <= index < len(arranged):
        return tuple(tasks)
    task = arranged[index]
    siblings = _siblings(tasks, task, show_completed=show_completed)
    place = siblings.index(task)
    before = siblings[place - 1].position if place > 0 else None
    after = siblings[place + 1].position if place + 1 < len(siblings) else None
    position = (
        position_between(task.position, after) if below else position_between(before, task.position)
    )
    if position is None:
        return tuple(tasks)
    return (*tasks, _new_task(task_id, title, task.parent, position))


@dataclass(frozen=True)
class BaseTask:
    """What a change made on this machine can differ in, of one task as the last pull gave it.

    The id, the status, the parent, the position, the title, the notes and the due date; the
    completed time is not kept, since it follows the status at Google and adds nothing to what is
    seen.
    """

    id: str
    status: TaskStatus
    parent: str | None
    position: str
    title: str
    notes: str
    due: str | None


def base_task_to_json(entry: BaseTask) -> dict[str, object]:
    """The keys of one entry of a base, every one written, a parent and a due date of None kept."""
    return {
        "id": entry.id,
        "status": entry.status.value,
        "parent": entry.parent,
        "position": entry.position,
        "title": entry.title,
        "notes": entry.notes,
        "due": entry.due,
    }


def base_task_from_json(raw: object, held: Mapping[str, Task]) -> BaseTask:
    """Build one entry of a base from its keys.

    An entry with no title key, no notes key or no due key, as a store wrote it before that part
    was kept, takes the part of the task `held` gives for its id, as it stands, since none could
    be changed on this machine then; for an id it has no task for, the title and the notes are
    empty and the due date is None. Raises TaskError for a value that is no object, an entry with
    no id, a status outside the enum, a parent, a position, a title or notes that are no text, or
    a due date that is neither text nor None.
    """
    if not isinstance(raw, dict):
        raise TaskError("an entry of the base is no object")
    identity = raw.get("id")
    if not isinstance(identity, str) or not identity:
        raise TaskError("an entry of the base has no id")
    position = raw.get("position")
    if not isinstance(position, str):
        raise TaskError("an entry of the base has a position that is no text")
    parent = raw.get("parent")
    if parent is not None and not isinstance(parent, str):
        raise TaskError("an entry of the base has a parent that is no text")
    try:
        status = TaskStatus(raw.get("status"))
    except ValueError:
        raise TaskError("an entry of the base has a status Google does not give") from None
    task = held.get(identity)
    title = raw.get("title", "" if task is None else task.title)
    if not isinstance(title, str):
        raise TaskError("an entry of the base has a title that is no text")
    notes = raw.get("notes", "" if task is None else task.notes)
    if not isinstance(notes, str):
        raise TaskError("an entry of the base has notes that are no text")
    due = raw.get("due", None if task is None else task.due)
    if due is not None and not isinstance(due, str):
        raise TaskError("an entry of the base has a due date that is no text")
    return BaseTask(identity, status, parent, position, title, notes, due)


def _based(task: Task) -> BaseTask:
    """The entry of the task in a base."""
    return BaseTask(
        task.id, task.status, task.parent, task.position, task.title, task.notes, task.due
    )


def based_tasks(tasks: Iterable[Task]) -> tuple[BaseTask, ...]:
    """The base of the tasks, one entry each, in the order given."""
    return tuple(_based(task) for task in tasks)


def task_patch_json(task: Task, entry: BaseTask) -> dict[str, object]:
    """The body of the PATCH that gives Google the fields of the task that differ from its entry.

    Of the title, the notes, the due date and the status, each that differs is a key of Google,
    a due date taken away as None, empty notes as the empty text. A task opened again is sent
    with the completed time None too, so Google keeps no completed time on an open task (R-0003);
    a task marked done is sent with its status alone, Google setting the time. The hidden flag,
    which Google alone writes, the updated time, the links, the parent and the position, which
    Google changes by a move alone, are never in it, and a task as its entry gives an empty body.
    """
    body: dict[str, object] = {}
    if task.title != entry.title:
        body["title"] = task.title
    if task.notes != entry.notes:
        body["notes"] = task.notes
    if task.due != entry.due:
        body["due"] = task.due
    if task.status is not entry.status:
        body["status"] = task.status.value
        if task.status is TaskStatus.NEEDS_ACTION:
            body["completed"] = None
    return body


def task_insert_json(task: Task) -> dict[str, object]:
    """The body of the POST that makes the task, added on this machine, at Google.

    The title always, the notes when there are some, the due date when there is one, and the status
    for a task marked done after it was added, Google setting the completed time. The id, which
    Google gives, the parent and the position, which the query of the request names and Google
    sets, the times, the hidden flag and the links are never in it.
    """
    body: dict[str, object] = {"title": task.title}
    if task.notes:
        body["notes"] = task.notes
    if task.due is not None:
        body["due"] = task.due
    if task.status is TaskStatus.COMPLETED:
        body["status"] = task.status.value
    return body


class Mark(StrEnum):
    """The three marks of a change made on this machine: added, changed and deleted."""

    ADDED = "+"
    CHANGED = "~"
    DELETED = "-"


@dataclass(frozen=True)
class TaskChange:
    """One change of a task against the base: its mark and the title of the task.

    The title is the one the task holds, and for a task deleted the one its entry in the base held.
    """

    mark: Mark
    title: str


def task_changes(tasks: Iterable[Task], base: Sequence[BaseTask] | None) -> tuple[TaskChange, ...]:
    """The changes the tasks hold against the base, none for no base: the one home of what a task
    change is.

    A change is a task that differs from its entry in the base or has none, and an entry that has
    no task. One per task, so a moved pair is two and a change undone is none. A task with no
    entry in the base is one added on this machine since the base was written, marked ADDED
    whatever is done to it after, one that differs from its entry is CHANGED, whatever the
    difference: its status, its parent, its position, its title, its notes or its due date. An
    entry with no task is one deleted on this machine, marked DELETED with the title of the entry:
    a task deleted with its subtasks is one change for each, and a task added and then deleted has
    no entry and holds none. The changes come added first, then changed, in the order of the
    tasks, then deleted, in the order of the base. A task list with no base holds none.
    """
    if base is None:
        return ()
    held = list(tasks)
    entries = {entry.id: entry for entry in base}
    ids = {task.id for task in held}
    added = [TaskChange(Mark.ADDED, task.title) for task in held if task.id not in entries]
    changed = [
        TaskChange(Mark.CHANGED, task.title)
        for task in held
        if task.id in entries and entries[task.id] != _based(task)
    ]
    deleted = [TaskChange(Mark.DELETED, entry.title) for entry in base if entry.id not in ids]
    return (*added, *changed, *deleted)


class Conflict(StrEnum):
    """The closed set of the ways a task is changed on both sides since the last pull: changed
    here and at Google, changed here and deleted at Google, deleted here and changed at Google, a
    task that would stand under a parent deleted on the other side, and a task that would be a
    subtask with a subtask of its own."""

    CHANGED_ON_BOTH_SIDES = "changed on this machine and at Google"
    DELETED_AT_GOOGLE = "changed on this machine and deleted at Google"
    DELETED_HERE = "deleted on this machine and changed at Google"
    PARENT_DELETED = "under a parent deleted on the other side"
    NESTED_WITH_SUBTASK = "a subtask on one side with a subtask on the other"


@dataclass(frozen=True)
class TaskConflict:
    """One task changed on both sides since the last pull: the way, its title -- the one it holds
    here, that of its entry for a task deleted here, that of Google for one added there -- and its
    id, the same on both sides and in the base. `below` holds the ids of the subtasks the merge
    would leave under it where a side makes it a subtask itself, none for any other conflict."""

    conflict: Conflict
    title: str
    task_id: str
    below: tuple[str, ...] = ()


@dataclass(frozen=True)
class MergedTasks:
    """The tasks of a task list as a pull that keeps the changes made here leaves them, with their
    base and the conflicts, none when the two sides changed different tasks."""

    tasks: tuple[Task, ...]
    base: tuple[BaseTask, ...]
    conflicts: tuple[TaskConflict, ...] = ()


@dataclass(frozen=True)
class _Kept:
    """A task a merge keeps: the task, its entry, None for a task added here, and whether it is
    the one held here."""

    task: Task
    entry: BaseTask | None
    from_here: bool


def _merged_task(
    task: Task, entry: BaseTask | None, google: Task | None
) -> _Kept | Conflict | None:
    """What a merge keeps of a task held here, `entry` its entry in the base and `google` the task
    of its id Google lists: the task kept, None for none, or the way it is a conflict.

    A task as its entry is Google's with its entry, none where Google deleted it. A task changed
    or added here is kept with the entry it had while Google holds that entry, or holds none of a
    task added here; where Google holds it as it stands here Google's is taken with its entry, so
    a change Google took and the store did not is none. Else it is a conflict.
    """
    mine = _based(task)
    if entry is not None and mine == entry:
        return None if google is None else _Kept(google, _based(google), from_here=False)
    if google is None:
        return _Kept(task, None, from_here=True) if entry is None else Conflict.DELETED_AT_GOOGLE
    theirs = _based(google)
    if theirs == mine:
        return _Kept(google, theirs, from_here=False)
    if entry is not None and theirs == entry:
        return _Kept(task, entry, from_here=True)
    return Conflict.CHANGED_ON_BOTH_SIDES


def merged_tasks(
    tasks: Iterable[Task], base: Sequence[BaseTask], listed: Iterable[Task]
) -> MergedTasks:
    """The tasks of a task list a pull leaves that keeps the changes made here and takes those of
    Google: `tasks` the tasks held, `base` the base of the last pull, `listed` what Google lists.

    A task is the same task by its id, and changed on a side when it differs from its entry in a
    field the base keeps (`task_changes`). A task changed on neither side or at Google alone is
    Google's, with its entry; one Google deleted is gone with its entry; one Google added comes
    after the tasks held, in the order Google lists them, with its entry. A task changed, added or
    deleted here is kept as it is, with the entry it had, while Google holds that entry unchanged;
    where Google holds the task as it stands here -- its title, notes, due date, status, parent and
    position -- Google's is taken with its entry, so it is no change left (S-0050#1), and a task
    deleted on both sides is gone with its entry. Every other task changed on both sides is a
    conflict: changed here and at Google, changed here and deleted at Google, deleted here and
    changed at Google; and so is a task that would stand under a parent of the base the merge does
    not hold, where the task is kept from here or its parent was deleted here, its parent not a
    conflict itself. A parent the base does not hold, one Google did not list, is not one deleted.
    A task Google alone lists under a parent Google deleted is none. A task that would be a subtask
    and hold a subtask is a conflict too, where it or one of those below it is kept from here,
    Google keeping one level of subtasks. The tasks keep the order they are held in, so the changes
    they hold come in the same order; a task taken is Google's whole, its hidden flag, its times
    and its links included. The conflicts come in the order of the tasks held, then of the base,
    then those of a parent deleted, then those of two levels.
    """
    held = list(tasks)
    there = {task.id: task for task in listed}
    entries = {entry.id: entry for entry in base}
    ids = {task.id for task in held}
    merged: list[Task] = []
    kept: dict[str, BaseTask] = {}
    here: set[str] = set()
    clashing: set[str] = set()
    conflicts: list[TaskConflict] = []
    for task in held:
        match _merged_task(task, entries.get(task.id), there.get(task.id)):
            case None:
                pass
            case Conflict() as conflict:
                conflicts.append(TaskConflict(conflict, task.title, task.id))
                clashing.add(task.id)
            case _Kept() as result:
                merged.append(result.task)
                if result.entry is not None:
                    kept[task.id] = result.entry
                if result.from_here:
                    here.add(task.id)
            case _ as never:
                assert_never(never)
    gone_here: set[str] = set()
    for entry in base:
        google = there.get(entry.id)
        if entry.id in ids or google is None:
            continue
        if _based(google) != entry:
            conflicts.append(TaskConflict(Conflict.DELETED_HERE, entry.title, entry.id))
            clashing.add(entry.id)
            continue
        kept[entry.id] = entry
        gone_here.add(entry.id)
    for google in there.values():
        if google.id not in entries and google.id not in ids:
            merged.append(google)
            kept[google.id] = _based(google)
    present = {task.id for task in merged}
    conflicts.extend(
        TaskConflict(Conflict.PARENT_DELETED, task.title, task.id)
        for task in merged
        if task.parent in entries
        and task.parent not in present
        and task.parent not in clashing
        and (task.id in here or task.parent in gone_here)
    )
    below: dict[str, tuple[str, ...]] = {}
    for task in sorted(merged, key=lambda task: (task.position, task.id)):
        if task.parent is not None:
            below[task.parent] = (*below.get(task.parent, ()), task.id)
    nested = {task.id for task in (*held, *there.values()) if task.parent is not None}
    conflicts = [
        replace(each, below=below[each.task_id])
        if each.task_id in below and each.task_id in nested
        else each
        for each in conflicts
    ]
    conflicts.extend(
        TaskConflict(Conflict.NESTED_WITH_SUBTASK, task.title, task.id, below[task.id])
        for task in merged
        if task.parent in present
        and task.id in below
        and (task.id in here or not here.isdisjoint(below[task.id]))
    )
    order = [entry.id for entry in base if entry.id in kept]
    order.extend(key for key in kept if key not in entries)
    return MergedTasks(tuple(merged), tuple(kept[key] for key in order), tuple(conflicts))
