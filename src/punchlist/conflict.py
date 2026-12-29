"""The lines that show the conflicts of a pull -- each task and task list changed on both sides,
with the version of this machine and the version of Google.

A conflict is one block: a header with the title the last pull brought, the task list in brackets,
or the words `task list` for a task list itself, and the way of the conflict; then the rows of the
fields that differ, the version of this machine above that of Google. A row is a mark, the field,
the side and the value: ~ for a field that differs, - for a side that deleted, + for a task one
side holds under a task the other side deleted. Every line fits 80 columns.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import assert_never

from punchlist.detail import due_day
from punchlist.store import MergeConflict, Store, list_is_renamed
from punchlist.task import BaseTask, Conflict, Mark, Task, TaskStatus, based_tasks, task_above
from punchlist.view import cut_row

_WIDTH = 80
_DELETED = "deleted"


class ConflictField(Enum):
    """The closed set of the fields two versions of a task can differ in, in the order of the rows;
    a task list has its title alone."""

    TITLE = "title"
    NOTES = "notes"
    DUE = "due date"
    STATUS = "status"
    PARENT = "parent"
    PLACE = "place"


class _Side(Enum):
    """The two sides of a conflict, each as its rows name it."""

    HERE = "this machine"
    GOOGLE = "Google"


@dataclass(frozen=True)
class _Version:
    """A task as one side holds it, with every task of its task list there, and whether its parent
    is a task the other side deleted."""

    side: _Side
    task: Task
    tasks: Sequence[Task]
    parent_is_deleted: bool


def _on_one_line(text: str) -> str:
    """The text with its line breaks and tabs as spaces, so it is one row as wide as it counts."""
    return " ".join(text.splitlines()).replace("\t", " ")


def _title(text: str) -> str:
    """The title on one line, `no title` for an empty one."""
    return _on_one_line(text) or "no title"


def _header(name: str, way: str) -> str:
    """The header of a block; a name too long for the line is cut, so the way stays whole."""
    tail = f": {way}"
    return cut_row(name, _WIDTH - len(tail)) + tail


def _row(mark: Mark, side: _Side, value: str, field: ConflictField | None = None) -> str:
    """One row of a block, cut to the width; no field for a side that deleted the whole."""
    name = "" if field is None else field.value
    return cut_row(f"  {mark} {name:<8}  {side.value:<12}  {value}", _WIDTH)


def _differs(field: ConflictField, one: BaseTask, other: BaseTask) -> bool:
    """Whether the two hold the field differently; the place differs with the parent too."""
    match field:
        case ConflictField.TITLE:
            return one.title != other.title
        case ConflictField.NOTES:
            return one.notes != other.notes
        case ConflictField.DUE:
            return one.due != other.due
        case ConflictField.STATUS:
            return one.status is not other.status
        case ConflictField.PARENT:
            return one.parent != other.parent
        case ConflictField.PLACE:
            return (one.parent, one.position) != (other.parent, other.position)
        case _:
            assert_never(field)


def _status_word(status: TaskStatus) -> str:
    """The status in a word."""
    match status:
        case TaskStatus.NEEDS_ACTION:
            return "open"
        case TaskStatus.COMPLETED:
            return "done"
        case _:
            assert_never(status)


def _parent_title(version: _Version) -> str:
    """The title of the parent on that side, `none` for a top-level task and for a parent that side
    does not hold."""
    parent = next((each for each in version.tasks if each.id == version.task.parent), None)
    return "none" if parent is None else _title(parent.title)


def _place(version: _Version) -> str:
    """The place in words: below the sibling drawn above it, or at the top."""
    above = task_above(version.tasks, version.task)
    return "at the top" if above is None else f"below {_title(above.title)}"


def _value(field: ConflictField, version: _Version) -> str:
    """The value of the field in words."""
    match field:
        case ConflictField.TITLE:
            return _title(version.task.title)
        case ConflictField.NOTES:
            return _on_one_line(version.task.notes) or "none"
        case ConflictField.DUE:
            return due_day(version.task) or "none"
        case ConflictField.STATUS:
            return _status_word(version.task.status)
        case ConflictField.PARENT:
            return _parent_title(version)
        case ConflictField.PLACE:
            return _place(version)
        case _:
            assert_never(field)


def _parent_rows(here: _Version | None, google: _Version | None) -> list[str]:
    """The rows of the parent: + for the side that holds the task under a task the other deleted,
    - for the side that deleted it, and ~ for each version where neither did."""
    rows: list[str] = []
    sides = ((_Side.HERE, here, google), (_Side.GOOGLE, google, here))
    for side, version, other in sides:
        if version is not None and version.parent_is_deleted:
            rows.append(_row(Mark.ADDED, side, _parent_title(version), ConflictField.PARENT))
        elif other is not None and other.parent_is_deleted:
            rows.append(_row(Mark.DELETED, side, _DELETED, ConflictField.PARENT))
        elif version is not None:
            rows.append(_row(Mark.CHANGED, side, _parent_title(version), ConflictField.PARENT))
    return rows


def _field_rows(field: ConflictField, here: _Version | None, google: _Version | None) -> list[str]:
    """The rows of one field, that of this machine first; none for a side with no version."""
    if field is ConflictField.PARENT:
        return _parent_rows(here, google)
    return [
        _row(Mark.CHANGED, version.side, _value(field, version), field)
        for version in (here, google)
        if version is not None
    ]


def _entry_of(version: _Version) -> BaseTask:
    """What the version holds in the fields a conflict compares."""
    (entry,) = based_tasks((version.task,))
    return entry


def _shown_fields(
    way: Conflict, here: _Version | None, google: _Version | None, entry: BaseTask | None
) -> list[ConflictField]:
    """The fields the block shows: those the two versions differ in, or the one version left and
    its entry at the last pull, with the parent where the way is a parent deleted; the place where
    there is none."""
    held = [_entry_of(version) for version in (here, google) if version is not None]
    compared = held if len(held) == 2 or entry is None else [*held, entry]
    fields = [
        field
        for field in ConflictField
        if (field is ConflictField.PARENT and way is Conflict.PARENT_DELETED)
        or (len(compared) == 2 and _differs(field, compared[0], compared[1]))
    ]
    return fields or [ConflictField.PLACE]


def _task_way(way: Conflict, here: _Version | None) -> str:
    """The way of the conflict of a task in words, naming the side that deleted a parent."""
    match way:
        case Conflict.CHANGED_ON_BOTH_SIDES | Conflict.DELETED_AT_GOOGLE | Conflict.DELETED_HERE:
            return way.value
        case Conflict.PARENT_DELETED:
            held_here = here is not None and here.parent_is_deleted
            return f"under a task deleted {'at Google' if held_here else 'here'}"
        case _:
            assert_never(way)


def _version(
    side: _Side, tasks: Sequence[Task], task_id: str, base_ids: set[str], other_ids: set[str]
) -> _Version | None:
    """The task as that side holds it, None where it holds none; `base_ids` are the ids of the last
    pull and `other_ids` those of the other side."""
    task = next((each for each in tasks if each.id == task_id), None)
    if task is None:
        return None
    deleted = task.parent in base_ids and task.parent not in other_ids
    return _Version(side, task, tasks, deleted)


def _task_block(held: Store, read: Store, conflict: MergeConflict, task_id: str) -> list[str]:
    """The block of a task, in a task list both sides hold."""
    stored = next(each for each in held.lists if each.task_list.id == conflict.list_id)
    now = next(each for each in read.lists if each.task_list.id == conflict.list_id)
    entries = {entry.id: entry for entry in stored.base or ()}
    here_ids, google_ids = ({task.id for task in each.tasks} for each in (stored, now))
    here = _version(_Side.HERE, stored.tasks, task_id, set(entries), google_ids)
    google = _version(_Side.GOOGLE, now.tasks, task_id, set(entries), here_ids)
    entry = entries.get(task_id)
    title = conflict.title if entry is None else entry.title
    way = conflict.conflict
    rows = [
        row
        for field in _shown_fields(way, here, google, entry)
        for row in _field_rows(field, here, google)
    ]
    name = f"{_title(title)} ({_title(conflict.task_list or '')})"
    return [
        _header(name, _task_way(way, here)),
        *([_row(Mark.DELETED, _Side.HERE, _DELETED)] if way is Conflict.DELETED_HERE else []),
        *rows,
        *(
            [_row(Mark.DELETED, _Side.GOOGLE, _DELETED)]
            if way is Conflict.DELETED_AT_GOOGLE
            else []
        ),
    ]


def _list_block(held: Store, read: Store, conflict: MergeConflict) -> list[str]:
    """The block of a task list: its title on each side that holds it, a side that deleted it, and
    in the header whether its tasks alone were changed."""
    stored = next((each for each in held.lists if each.task_list.id == conflict.list_id), None)
    now = next((each for each in read.lists if each.task_list.id == conflict.list_id), None)
    title, way = conflict.title, conflict.conflict.value
    if stored is not None:
        title = stored.task_list.title if stored.base_title is None else stored.base_title
        if now is None and not list_is_renamed(stored):
            way = "its tasks changed here, deleted at Google"
    elif now is not None and now.task_list.title == title:
        way = "deleted here, its tasks changed at Google"
    return [
        _header(f"{_title(title)} (task list)", way),
        *(
            _row(Mark.DELETED, side, _DELETED)
            if each is None
            else _row(Mark.CHANGED, side, _title(each.task_list.title), ConflictField.TITLE)
            for side, each in ((_Side.HERE, stored), (_Side.GOOGLE, now))
        ),
    ]


def conflict_lines(held: Store, read: Store, conflicts: Iterable[MergeConflict]) -> list[str]:
    """The lines that show the conflicts of the merge of the store `held` with what Google lists,
    `read`: one block for each, in the order given, none for no conflict.

    A task or a task list is named by its title at the last pull, a task added since by the title
    it has. A field reads in words: the due date as its day, the status as open or done, the parent
    by its title, the place as below a task or at the top, and a value that is empty as none. The
    place is shown where the parent or the position differs, or where no other field does.
    """
    return [
        line
        for conflict in conflicts
        for line in (
            _list_block(held, read, conflict)
            if conflict.task_id is None
            else _task_block(held, read, conflict, conflict.task_id)
        )
    ]
