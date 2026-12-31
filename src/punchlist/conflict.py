"""The lines that show the conflicts of a pull -- each task and task list changed on both sides,
with the version of this machine and the version of Google.

A conflict is one block: a header with the title the last pull brought, the task list in brackets,
or the words `task list` for a task list itself, and the way of the conflict; then the rows. A row
is a mark, a name, the side and the value: ~ for a field that differs, the version of this machine
above that of Google, whose row leaves the mark and the name blank; - for a side that deleted the
task, the task list or the parent of the task; + for a task one side holds under a task the other
side deleted, and for a subtask one side holds under a task the other side made a subtask. In a
task list deleted on one side the tasks changed on the other have a row each:
in one deleted here a title Google gave a task is marked +, the title it had marked -, and a task
with its title and another status, due date, notes or place is marked ~.
The block holds each value whole. A pull prints every line of it at most 80 terminal cells wide: a
header cut to them, and a value too long for its row wrapped into further rows under its first one.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import assert_never

from punchlist.detail import due_day
from punchlist.side import Side
from punchlist.store import MergeConflict, RemovedList, Store, StoredList, list_is_renamed
from punchlist.task import (
    BaseTask,
    Conflict,
    Mark,
    Task,
    TaskStatus,
    based_tasks,
    task_above,
    task_changes,
)
from punchlist.view import cut_row

_WIDTH = 80
_DELETED = "deleted"
_NONE = "(none)"


class ConflictField(Enum):
    """The closed set of the fields two versions of a task can differ in, in the order of the rows;
    a task list has its title alone."""

    TITLE = "title"
    NOTES = "notes"
    DUE = "due"
    STATUS = "status"
    PARENT = "parent"
    PLACE = "place"


class _Whole(Enum):
    """What a row names when it is no field: a task or a task list, held or deleted as a whole."""

    TASK = "task"
    TASK_LIST = "task list"


@dataclass(frozen=True)
class _Version:
    """A task as one side holds it, with every task of its task list there, whether its parent is
    a task the other side deleted, and then the title the last pull brought of that parent."""

    side: Side
    task: Task
    tasks: Sequence[Task]
    parent_is_deleted: bool
    deleted_title: str | None


def _on_one_line(text: str) -> str:
    """The text with its line breaks and tabs as spaces, so it is one row as wide as it counts."""
    return " ".join(text.splitlines()).replace("\t", " ")


def _title(text: str) -> str:
    """The title on one line, `(no title)` for an empty one."""
    return _on_one_line(text) or "(no title)"


@dataclass(frozen=True)
class ConflictRow:
    """One row of a block: its head, which is the mark, the name and the side in columns of one
    width, and the value whole."""

    head: str
    value: str


@dataclass(frozen=True)
class ConflictBlock:
    """One conflict as it is shown, nothing of it cut: the name of the task or the task list, the
    way of the conflict in words and the rows."""

    name: str
    way: str
    rows: tuple[ConflictRow, ...]


def _fitting(text: str, room: int) -> str:
    """The longest start of a text wider than `room` cells that fits them.

    The two spaces added make the text too wide for one cell more, so it is cut there and the mark
    of the cut, taken off again, stands right after `room` cells.
    """
    return cut_row(text + "  ", room + 1)[:-1]


def _parts(value: str, room: int) -> list[str]:
    """The value in parts of at most `room` cells: broken at the last space that fits, and inside a
    word only where no space fits; the spaces at a break are dropped."""
    parts: list[str] = []
    rest = value
    while cut_row(rest, room) != rest:
        start = _fitting(rest, room)
        space = rest.rfind(" ", 0, len(start) + 1)
        end = space if space > 0 and rest[:space].strip(" ") else max(len(start), 1)
        parts.append(rest[:end].rstrip(" "))
        rest = rest[end:].lstrip(" ")
    return [*parts, rest] if rest or not parts else parts


def _wrapped(row: ConflictRow) -> list[str]:
    """The lines of one row: its head before the first part of the value, and blanks as wide as the
    head before each further part."""
    first, *others = _parts(row.value, _WIDTH - len(row.head))
    return [row.head + first, *(" " * len(row.head) + part for part in others)]


def _printed(block: ConflictBlock) -> list[str]:
    """The lines a pull prints for the block: the header, a name too long for it cut so the way
    stays whole, then the lines of each row."""
    tail = f": {block.way}"
    header = cut_row(block.name, _WIDTH - len(tail)) + tail
    return [header, *(line for row in block.rows for line in _wrapped(row))]


def _row(mark: Mark, name: ConflictField | _Whole, side: Side, value: str) -> ConflictRow:
    """One row of a block."""
    return ConflictRow(f"  {mark} {name.value:<9}  {side.value:<12}  ", value)


def _second_row(side: Side, value: str) -> ConflictRow:
    """The second row of a field: its mark and its name blank, its value below the first one."""
    return ConflictRow(f"{'':<15}{side.value:<12}  ", value)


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
    """The title of the parent on that side, `(none)` for a top-level task and for a parent that
    side does not hold, save a deleted one the last pull brought, named by the title it had."""
    parent = next((each for each in version.tasks if each.id == version.task.parent), None)
    if parent is not None:
        return _title(parent.title)
    return _NONE if version.deleted_title is None else _title(version.deleted_title)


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
            return _on_one_line(version.task.notes) or _NONE
        case ConflictField.DUE:
            return due_day(version.task) or _NONE
        case ConflictField.STATUS:
            return _status_word(version.task.status)
        case ConflictField.PARENT:
            return _parent_title(version)
        case ConflictField.PLACE:
            return _place(version)
        case _:
            assert_never(field)


def _changed_rows(field: ConflictField, values: Sequence[tuple[Side, str]]) -> list[ConflictRow]:
    """The rows of a field that differs, one for each side that holds a version, the first with the
    mark and the name of the field."""
    return [
        _row(Mark.CHANGED, field, side, value) if index == 0 else _second_row(side, value)
        for index, (side, value) in enumerate(values)
    ]


def _other_side(side: Side) -> Side:
    """The side across from the one given."""
    match side:
        case Side.HERE:
            return Side.GOOGLE
        case Side.GOOGLE:
            return Side.HERE
        case _:
            assert_never(side)


def _field_rows(field: ConflictField, versions: Sequence[_Version]) -> list[ConflictRow]:
    """The rows of one field; for the parent, where a version stands under a task the other side
    deleted, the task with its parent and below it the parent deleted."""
    under_deleted = [version for version in versions if version.parent_is_deleted]
    if field is not ConflictField.PARENT or not under_deleted:
        return _changed_rows(field, [(each.side, _value(field, each)) for each in versions])
    rows: list[ConflictRow] = []
    for version in under_deleted:
        parent = _parent_title(version)
        held = f"{_title(version.task.title)}, under {parent}"
        deleted = f"{_DELETED}: {parent}"
        rows.append(_row(Mark.ADDED, _Whole.TASK, version.side, held))
        rows.append(_row(Mark.DELETED, field, _other_side(version.side), deleted))
    return rows


def _shown_fields(
    way: Conflict, versions: Sequence[_Version], entry: BaseTask | None
) -> list[ConflictField]:
    """The fields the block shows, the place where there is none.

    With a version on each side they are those that differ and read differently, and with one they
    are those that differ from its entry at the last pull; the parent is one where the way is a
    parent deleted, and the place is none where the way is two levels of subtasks and another
    field differs.
    """
    held = based_tasks(version.task for version in versions)
    compared = held if len(held) == 2 or entry is None else (*held, entry)
    fields = [
        field
        for field in ConflictField
        if (field is ConflictField.PARENT and way is Conflict.PARENT_DELETED)
        or (
            (field, way) != (ConflictField.PLACE, Conflict.NESTED_WITH_SUBTASK)
            and len(compared) == 2
            and _differs(field, compared[0], compared[1])
            and (len(held) == 1 or len({_value(field, version) for version in versions}) == 2)
        )
    ]
    return fields or [ConflictField.PLACE]


def _task_way(way: Conflict, versions: Sequence[_Version]) -> str:
    """The way of the conflict of a task in words, naming the side that deleted a parent."""
    match way:
        case Conflict.CHANGED_ON_BOTH_SIDES | Conflict.DELETED_AT_GOOGLE | Conflict.DELETED_HERE:
            return way.value
        case Conflict.PARENT_DELETED:
            held_here = any(v.side is Side.HERE and v.parent_is_deleted for v in versions)
            return f"under a task deleted {'at Google' if held_here else 'on this machine'}"
        case Conflict.NESTED_WITH_SUBTASK:
            if any(v.side is Side.GOOGLE and v.task.parent is not None for v in versions):
                return "made a subtask at Google, given a subtask on this machine"
            return "made a subtask on this machine, given a subtask at Google"
        case _:
            assert_never(way)


def _below_rows(stored: StoredList, now: StoredList, conflict: MergeConflict) -> list[ConflictRow]:
    """A row for each subtask the merge would leave under the task of the conflict
    (`conflict.below`), marked +, with the side that holds it there and its title and parent."""
    rows: list[ConflictRow] = []
    for task_id in conflict.below:
        for side, tasks in ((Side.GOOGLE, now.tasks), (Side.HERE, stored.tasks)):
            by_id = {task.id: task for task in tasks}
            task = by_id.get(task_id)
            if task is not None and task.parent == conflict.task_id:
                under = by_id.get(task.parent or "")
                parent = _NONE if under is None else _title(under.title)
                held = f"{_title(task.title)}, under {parent}"
                rows.append(_row(Mark.ADDED, _Whole.TASK, side, held))
                break
    return rows


def _versions(stored: StoredList, now: StoredList, task_id: str) -> list[_Version]:
    """The task as each side that holds it does, that of this machine first."""
    titles = {entry.id: entry.title for entry in stored.base or ()}
    sides = ((Side.HERE, stored.tasks, now.tasks), (Side.GOOGLE, now.tasks, stored.tasks))
    versions: list[_Version] = []
    for side, tasks, others in sides:
        for task in (each for each in tasks if each.id == task_id):
            deleted = task.parent in titles and task.parent not in {each.id for each in others}
            title = titles.get(task.parent or "") if deleted else None
            versions.append(_Version(side, task, tasks, deleted, title))
    return versions


def _task_block(held: Store, read: Store, conflict: MergeConflict, task_id: str) -> ConflictBlock:
    """The block of a task, in a task list both sides hold."""
    stored = next(each for each in held.lists if each.task_list.id == conflict.list_id)
    now = next(each for each in read.lists if each.task_list.id == conflict.list_id)
    versions = _versions(stored, now, task_id)
    entry = next((each for each in stored.base or () if each.id == task_id), None)
    way = conflict.conflict
    name = _title(conflict.title if entry is None else entry.title)
    rows: list[ConflictRow] = []
    if way is Conflict.DELETED_HERE:
        rows.append(_row(Mark.DELETED, _Whole.TASK, Side.HERE, _DELETED))
    for field in _shown_fields(way, versions, entry):
        rows.extend(_field_rows(field, versions))
    if way is Conflict.DELETED_AT_GOOGLE:
        rows.append(_row(Mark.DELETED, _Whole.TASK, Side.GOOGLE, _DELETED))
    rows.extend(_below_rows(stored, now, conflict))
    return ConflictBlock(
        f"{name} ({_title(conflict.task_list or '')})", _task_way(way, versions), tuple(rows)
    )


def _held_list_block(stored: StoredList, now: StoredList | None, way: Conflict) -> ConflictBlock:
    """The block of a task list held here, `now` the one of Google, None for one deleted there:
    renamed on both sides, or its title and its tasks changed here."""
    title = stored.task_list.title if stored.base_title is None else stored.base_title
    name = f"{_title(title)} (task list)"
    here = _title(stored.task_list.title)
    if now is not None:
        values = ((Side.HERE, here), (Side.GOOGLE, _title(now.task_list.title)))
        return ConflictBlock(
            name,
            "renamed on this machine and at Google",
            tuple(_changed_rows(ConflictField.TITLE, values)),
        )
    renamed = ((Side.HERE, here),) if list_is_renamed(stored) else ()
    rows = (
        *_changed_rows(ConflictField.TITLE, renamed),
        *(
            _row(change.mark, _Whole.TASK, Side.HERE, _title(change.title))
            for change in task_changes(stored.tasks, stored.base)
        ),
        _row(Mark.DELETED, _Whole.TASK_LIST, Side.GOOGLE, _DELETED),
    )
    return ConflictBlock(name, way.value, rows)


def _marked_titles(gone: RemovedList, tasks: Sequence[Task]) -> list[tuple[Mark, str]]:
    """The tasks Google changed in a task list removed here, each as its mark and its title.

    Against the base kept of it, + is the title of a task Google added or gave that title, - the
    one a task it deleted or retitled had, and ~ that of a task with its title and another status,
    due date, notes, parent or position. With no base kept, + and - are the titles Google holds
    more or fewer of than the store keeps.
    """
    if gone.base is None:
        titles, kept = Counter(task.title for task in tasks), Counter(gone.task_titles)
        return [
            *((Mark.ADDED, each) for each in (titles - kept).elements()),
            *((Mark.DELETED, each) for each in (kept - titles).elements()),
        ]
    before = {entry.id: entry for entry in gone.base}
    now = {entry.id: entry for entry in based_tasks(tasks)}
    return [
        *(
            (Mark.ADDED, each.title)
            for key, each in now.items()
            if key not in before or before[key].title != each.title
        ),
        *(
            (Mark.DELETED, each.title)
            for key, each in before.items()
            if key not in now or now[key].title != each.title
        ),
        *(
            (Mark.CHANGED, each.title)
            for key, each in now.items()
            if key in before and before[key].title == each.title and before[key] != each
        ),
    ]


def _removed_list_block(gone: RemovedList, now: StoredList, way: Conflict) -> ConflictBlock:
    """The block of a task list removed here: the title Google holds where it is another, then a
    row for each task Google changed in it (`_marked_titles`)."""
    title = now.task_list.title
    renamed = ((Side.GOOGLE, _title(title)),) if gone.title and title != gone.title else ()
    rows = (
        _row(Mark.DELETED, _Whole.TASK_LIST, Side.HERE, _DELETED),
        *_changed_rows(ConflictField.TITLE, renamed),
        *(
            _row(mark, _Whole.TASK, Side.GOOGLE, _title(each))
            for mark, each in _marked_titles(gone, now.tasks)
        ),
    )
    return ConflictBlock(f"{_title(gone.title)} (task list)", way.value, rows)


def _list_block(held: Store, read: Store, conflict: MergeConflict) -> ConflictBlock:
    """The block of a task list, held here or removed here."""
    listed = {each.task_list.id: each for each in read.lists}
    stored = next((each for each in held.lists if each.task_list.id == conflict.list_id), None)
    if stored is not None:
        return _held_list_block(stored, listed.get(conflict.list_id), conflict.conflict)
    gone = next(each for each in held.removed if each.id == conflict.list_id)
    return _removed_list_block(gone, listed[conflict.list_id], conflict.conflict)


def conflict_block(held: Store, read: Store, conflict: MergeConflict) -> ConflictBlock:
    """The block of one conflict of the merge of the store `held` with what Google lists, `read`,
    nothing of it cut.

    A task or a task list is named by its title at the last pull, a task added since by the title
    it has. A field reads in words: the due date as its day, the status as open or done, the parent
    by its title, the place as below a task or at the top, and a missing value in brackets. The
    place is shown where the parent or the position differs, or where no other field does.
    """
    if conflict.task_id is None:
        return _list_block(held, read, conflict)
    return _task_block(held, read, conflict, conflict.task_id)


def conflict_lines(held: Store, read: Store, conflicts: Iterable[MergeConflict]) -> list[str]:
    """The lines a pull prints for the conflicts of the merge of the store `held` with what Google
    lists, `read`: the block of each (`conflict_block`), in the order given, each line at most 80
    columns; none for no conflict."""
    return [
        line for conflict in conflicts for line in _printed(conflict_block(held, read, conflict))
    ]
