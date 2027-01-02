"""The view of punchlist -- the focused column, what each column has selected, the field of the
detail selected, the moves, the change of the status of the selected task, the adding of a task by
the title typed, the adding of a task list by the title typed, the edit of the title of the
selected task or task list and of the field of the detail selected, the making of the selected task
a subtask or a top-level task again, the deletion of the selected task or task list, the undoing
of the last change of the run, the scroll of the detail and the link of the selected task that
is opened in a browser."""

import re
import textwrap
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import Enum
from typing import Protocol, assert_never

from punchlist.after_done import AfterDone
from punchlist.detail import DetailField, detail_lines, due_day, field_line, field_lines
from punchlist.links import opens_in_browser, task_links
from punchlist.outline import (
    Outline,
    moved_down_outline,
    moved_up_outline,
    outline_lines,
    outline_of,
    outline_tasks,
)
from punchlist.overview import (
    Overview,
    moved_down_overview,
    moved_up_overview,
    overview_lines,
    overview_of,
)
from punchlist.store import (
    SaveStore,
    Store,
    StoredList,
    StoreError,
    moved_down_store,
    moved_up_store,
    with_added_list,
    with_added_task,
    with_dated_task,
    with_indented_task,
    with_moved_down_task,
    with_moved_up_task,
    with_noted_task,
    with_outdented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, due_of_day


class Column(Enum):
    """The three columns of the view, from the left."""

    LISTS = "lists"
    TASKS = "tasks"
    DETAIL = "detail"


@dataclass(frozen=True)
class View:
    """The focused column, by index the selected task list and the selected task, the field
    of the detail selected, and whether the completed tasks are shown.

    The indices are read against the store, so the view holds no title, no task and no line.
    `show_completed` is the setting of that name, read once at the entry point and kept for the
    run; every row the view reads is a row of the tasks `shown_tasks` gives for it.

    `detail_top` is the index of the first row of the detail that a scroll key set, or None
    where no scroll key was pressed since another key: the detail then follows the field selected.
    """

    focus: Column = Column.LISTS
    list_selected: int = 0
    task_selected: int = 0
    field_selected: DetailField = DetailField.TITLE
    show_completed: bool = True
    detail_top: int | None = None


@dataclass(frozen=True)
class Arrangement:
    """The view and the store after a key that arranges the task lists."""

    view: View
    store: Store


def _moved_task_list(
    view: View,
    store: Store,
    save: SaveStore,
    moved: Callable[[Store, int], Store],
    step: int,
) -> Arrangement:
    """The arrangement after the selected task list moved by `moved`, saved when it moved.

    The selection follows the task list by `step`.
    """
    arranged = moved(store, view.list_selected)
    if arranged == store:
        return Arrangement(view, store)
    save(arranged)
    return Arrangement(replace(view, list_selected=view.list_selected + step), arranged)


def _row_of(view: View, store: Store, task_id: str) -> int:
    """The row of the column of the tasks of the selected task list where the task stands.

    A task the column no longer shows, as an open one marked done while the completed tasks are
    not shown, has no row: the row of the view stays, kept on the last row there is.
    """
    shown = outline_tasks(store.lists[view.list_selected].tasks, show_completed=view.show_completed)
    ids = [task.id for task in shown]
    return ids.index(task_id) if task_id in ids else min(view.task_selected, max(len(ids) - 1, 0))


class _TaskChange(Protocol):
    """A change of the task in a row of a task list, as the store gives it: the row of the tasks
    that `show_completed` says are shown."""

    def __call__(
        self, store: Store, list_index: int, task_index: int, /, *, show_completed: bool
    ) -> Store: ...


def _changed_task(
    view: View,
    store: Store,
    save: SaveStore,
    changed: _TaskChange,
) -> Arrangement:
    """The arrangement after the selected task changed by `changed`, saved when it changed.

    The selection follows the task to the row where it stands after the change.
    """
    task = _selected_task(view, store)
    arranged = changed(
        store, view.list_selected, view.task_selected, show_completed=view.show_completed
    )
    if task is None or arranged == store:
        return Arrangement(view, store)
    save(arranged)
    return Arrangement(replace(view, task_selected=_row_of(view, arranged, task.id)), arranged)


def move_selected_down(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Move the selected entry of the focused column one place down: change, save whole, follow.

    With the focus on the tasks it is the selected task, one place down among the tasks of its own
    group, open or completed, under its parent, its subtasks with it; with the focus on the task
    lists it is the selected task list; with the focus on the detail nothing moves. On the last
    place of its group and with nothing selected nothing changes and nothing is saved. The moved
    entry stays selected, and the other selections and the field of the detail are kept. Raises
    what `save` raises, StoreError or OSError; the caller then goes on with the view and the store
    it had.
    """
    match view.focus:
        case Column.LISTS:
            return _moved_task_list(view, store, save, moved_down_store, 1)
        case Column.TASKS:
            return _changed_task(view, store, save, with_moved_down_task)
        case Column.DETAIL:
            return Arrangement(view, store)
        case _:
            assert_never(view.focus)


def move_selected_up(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Move the selected entry of the focused column one place up: change, save whole, follow.

    As `move_selected_down`, the first place being the one it leaves alone.
    """
    match view.focus:
        case Column.LISTS:
            return _moved_task_list(view, store, save, moved_up_store, -1)
        case Column.TASKS:
            return _changed_task(view, store, save, with_moved_up_task)
        case Column.DETAIL:
            return Arrangement(view, store)
        case _:
            assert_never(view.focus)


def _staying_on_row(before: Arrangement, after: Arrangement) -> Arrangement:
    """The arrangement after a change with the selection kept on the row it was on.

    The row count is as it was, so the row is still there; the title of the detail is selected
    when another task stands on it now.
    """
    if after.store == before.store:
        return after
    held = _selected_task(before.view, before.store)
    now = _selected_task(before.view, after.store)
    kept = (
        before.view
        if held == now or now is None
        else replace(before.view, field_selected=DetailField.TITLE)
    )
    return Arrangement(kept, after.store)


def _shown_ids(view: View, store: Store) -> list[str]:
    """The ids of the tasks of the selected task list in the rows of its column, in order."""
    stored = _stored_list(view, store)
    shown = outline_tasks(stored.tasks, show_completed=view.show_completed) if stored else ()
    return [task.id for task in shown]


def _kept_in_rows(after: Arrangement) -> Arrangement:
    """The arrangement with the selected row kept on the last row there is, row 0 for none.

    A row moved to another task has the title of its detail selected.
    """
    last = max(len(_shown_ids(after.view, after.store)) - 1, 0)
    if after.view.task_selected <= last:
        return after
    kept = replace(after.view, task_selected=last, field_selected=DetailField.TITLE)
    return Arrangement(kept, after.store)


def toggle_selected_task(
    view: View, store: Store, save: SaveStore, after_done: AfterDone
) -> Arrangement:
    """Give the selected task the other status, open or completed: change, save whole, select.

    Only with the focus on the tasks and a task selected; with the focus on the task lists or on
    the detail, on a task list that shows no task, on a row that is not there and on a store with
    no task list nothing changes and nothing is saved. The task goes below the open ones when it
    was marked done and back among them at the place its position gives when it was opened again,
    the positions untouched. With `after_done` follow the selection goes with the task, to the row
    where it stands; with stay it stays on the row, so the task that takes that row is selected.
    A task that is no longer shown after the change, an open one marked done while the completed
    tasks are not shown, has no row to follow: the selection stays on the row, kept on the last
    row there is, whatever `after_done` says. The other selections and the field of the detail are
    kept. Raises what `save` raises, StoreError or OSError; the caller then goes on with the view
    and the store it had.
    """
    match view.focus:
        case Column.TASKS:
            task = _selected_task(view, store)
            followed = _changed_task(view, store, save, with_toggled_task)
        case Column.LISTS | Column.DETAIL:
            return Arrangement(view, store)
        case _:
            assert_never(view.focus)
    if (
        task is not None
        and followed.store != store
        and task.id not in _shown_ids(followed.view, followed.store)
    ):
        return _kept_in_rows(_staying_on_row(Arrangement(view, store), followed))
    match after_done:
        case AfterDone.FOLLOW:
            return followed
        case AfterDone.STAY:
            return _staying_on_row(Arrangement(view, store), followed)
        case _:
            assert_never(after_done)


def indent_selected_task(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Make the selected task the last subtask of the top-level task above it: change, save, follow.

    Only with the focus on the tasks and a task selected that can be one (`indented_tasks`): not the
    first of its task list, not a task that has a subtask, not a subtask. With the focus on the task
    lists or on the detail, and for those tasks, nothing changes and nothing is saved. The task
    stays selected, the row it stands in after the change, and the other selections and the field
    of the detail are kept. Raises what `save` raises, StoreError or OSError; the caller then goes
    on with the view and the store it had.
    """
    match view.focus:
        case Column.TASKS:
            return _changed_task(view, store, save, with_indented_task)
        case Column.LISTS | Column.DETAIL:
            return Arrangement(view, store)
        case _:
            assert_never(view.focus)


def outdent_selected_task(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Make the selected subtask a top-level task below its former parent: change, save, follow.

    As `indent_selected_task`, for a subtask alone: a task drawn at the top level changes nothing
    and saves nothing.
    """
    match view.focus:
        case Column.TASKS:
            return _changed_task(view, store, save, with_outdented_task)
        case Column.LISTS | Column.DETAIL:
            return Arrangement(view, store)
        case _:
            assert_never(view.focus)


# The most characters a title holds: the limit of a title at Google.
TITLE_LIMIT = 1024

# Gives the id of a task added on this machine, one that no task holds; the entry binds it.
NewId = Callable[[], str]


def new_task_title(typed: str) -> str | None:
    """The title from the text typed, of a new task or an edit, None when it holds only spaces.

    The spaces around the text are dropped and the spaces inside it kept; a text longer than the
    limit of a title is cut to it, and a cut that ends in a space drops it.
    """
    title = typed.strip()[:TITLE_LIMIT].rstrip()
    return title or None


def opens_title_row(view: View, store: Store) -> bool:
    """Whether o and O open the row for a title: the focus is on the tasks of a task list.

    A task list that shows no task, as one with none or with hidden tasks alone, takes its first
    task there too. With the focus on the task lists or on the detail, and in a store with no task
    list, no row opens.
    """
    match view.focus:
        case Column.TASKS:
            return _stored_list(view, store) is not None
        case Column.LISTS | Column.DETAIL:
            return False
        case _:
            assert_never(view.focus)


def added_task(
    view: View, store: Store, save: SaveStore, new_id: NewId, typed: str, *, below: bool
) -> Arrangement:
    """Add a task of the title typed below or above the selected one: change, save whole, follow.

    The task is open, under the parent of the selected task, and has the id `new_id` gives; the
    selected task list takes its first task when it shows none. A title that is empty or holds
    spaces alone and a row that does not open (`opens_title_row`) leave the view and the store as
    they were, nothing is saved and `new_id` is not asked; a place that is none leaves them so
    too, after the id was asked. The new task is selected, the title of its detail selected, and
    the other selections are kept. Raises what `save` raises, StoreError or OSError; the caller
    then goes on with the view and the store it had.
    """
    title = new_task_title(typed)
    if title is None or not opens_title_row(view, store):
        return Arrangement(view, store)
    task_id = new_id()
    arranged = with_added_task(
        store,
        view.list_selected,
        view.task_selected,
        title=title,
        task_id=task_id,
        below=below,
        show_completed=view.show_completed,
    )
    if arranged == store:
        return Arrangement(view, store)
    save(arranged)
    selected = _row_of(view, arranged, task_id)
    return Arrangement(
        replace(view, task_selected=selected, field_selected=DetailField.TITLE), arranged
    )


def title_to_edit(view: View, store: Store) -> str | None:
    """The title the row opened by i holds: that of the selected task or of the selected task list.

    With the focus on the tasks it is the title of the selected task, whole as the store holds
    it; with the focus on the task lists it is that of the selected task list. With the focus on
    the detail, on a task list that shows no task and in a store with no task list there is none,
    and no row opens.
    """
    match view.focus:
        case Column.TASKS:
            task = _selected_task(view, store)
            return None if task is None else task.title
        case Column.LISTS:
            stored = _stored_list(view, store)
            return None if stored is None else stored.task_list.title
        case Column.DETAIL:
            return None
        case _:
            assert_never(view.focus)


def _held_title(view: View, store: Store) -> str | None:
    """The title the row of an edit opened with: as `title_to_edit`, or in the detail that of the
    selected task while its title is the field selected."""
    edit = field_to_edit(view, store)
    return None if edit is None or edit.field is not DetailField.TITLE else edit.text


def edited_title(view: View, store: Store, save: SaveStore, typed: str) -> Arrangement:
    """Give the selected task or task list the title typed: change, save whole, follow.

    The title is that of `new_task_title`. With the focus on the detail it is the selected task
    that takes it, while its title is the field selected. A text that is the title it was opened
    with, as it stands, a title that is empty or only spaces, a title the store holds already
    after its spaces are dropped, and a view that opens no row for a title leave the view and the
    store as they were and save nothing. The selections and the field of the detail are kept, and
    the task stays selected. Raises what `save` raises, StoreError or OSError; the caller then
    goes on with the view and the store it had.
    """
    title = new_task_title(typed)
    held = _held_title(view, store)
    if title is None or held is None or typed == held:
        return Arrangement(view, store)
    match view.focus:
        case Column.TASKS | Column.DETAIL:
            return _changed_task(
                view,
                store,
                save,
                lambda held, list_index, row, *, show_completed: with_retitled_task(
                    held, list_index, row, title, show_completed=show_completed
                ),
            )
        case Column.LISTS:
            arranged = with_retitled_list(store, view.list_selected, title)
            if arranged == store:
                return Arrangement(view, store)
            save(arranged)
            return Arrangement(view, arranged)
        case _:
            assert_never(view.focus)


@dataclass(frozen=True)
class FieldEdit:
    """What i, or Enter in the detail, edits: the field and the text it opens with.

    The title and the due date are typed on the bottom row, opened holding the text; the notes
    open in the editor, given the text.
    """

    field: DetailField
    text: str


def field_to_edit(view: View, store: Store) -> FieldEdit | None:
    """What i edits: the title of the selected task or task list, or the field of the detail.

    With the focus on the tasks or on the task lists it is the title `title_to_edit` gives. With
    the focus on the detail it is the selected field of the selected task: its title, its notes
    whole, or its due date as a day, empty for none. Where there is no task or task list to edit,
    as with the focus on the detail of a task list that shows no task, there is none.
    """
    match view.focus:
        case Column.TASKS | Column.LISTS:
            title = title_to_edit(view, store)
            return None if title is None else FieldEdit(DetailField.TITLE, title)
        case Column.DETAIL:
            task = _selected_task(view, store)
            if task is None:
                return None
            match view.field_selected:
                case DetailField.TITLE:
                    return FieldEdit(DetailField.TITLE, task.title)
                case DetailField.NOTES:
                    return FieldEdit(DetailField.NOTES, task.notes)
                case DetailField.DUE:
                    return FieldEdit(DetailField.DUE, due_day(task))
                case _:
                    assert_never(view.field_selected)
        case _:
            assert_never(view.focus)


def enter_edits(view: View) -> bool:
    """Whether Enter edits the selected field, as i does: with the focus on the detail.

    Elsewhere Enter moves the focus one column to the right, as l does.
    """
    return view.focus is Column.DETAIL


class DueError(ValueError):
    """The text typed for a due date is no day; its text is the one line that says so."""


# A day as it is typed: four digits of the year, two of the month and two of the day.
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

# The most characters of a text typed that the line of its refusal shows whole: those of a day.
_SHOWN_TYPED = 10


def no_day_line(typed: str) -> str:
    """The line that refuses a due date typed that is no day, and says how one is typed.

    A text longer than a day is cut to its start and the mark of a cut, so the line stays in the
    one row under the columns of a terminal 80 wide.
    """
    shown = typed if len(typed) <= _SHOWN_TYPED else f"{typed[: _SHOWN_TYPED - 1]}{ELLIPSIS}"
    return f"{shown} is no day, nothing saved: type YYYY-MM-DD, or nothing for no date."


def due_from_typed(typed: str) -> str | None:
    """The due date in the form of Google of the day typed, None for a text empty or only spaces.

    The spaces around the text are dropped. A day is typed as YYYY-MM-DD and is a day of the
    calendar, so 2027-02-30 is none; the time is midnight UTC, as Google keeps the day alone.
    Raises DueError, its text the line of `no_day_line`, for any other text.
    """
    text = typed.strip()
    if not text:
        return None
    if _DAY.fullmatch(text) is None:
        raise DueError(no_day_line(text))
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise DueError(no_day_line(text)) from None
    return due_of_day(day)


def _edits_field(view: View, store: Store, field: DetailField) -> Task | None:
    """The selected task, where the focus is on the detail and that field is selected."""
    if view.focus is not Column.DETAIL or view.field_selected is not field:
        return None
    return _selected_task(view, store)


def edited_due(view: View, store: Store, save: SaveStore, due: str | None) -> Arrangement:
    """Give the selected task that due date, None taking it away: change, save whole, follow.

    Only with the focus on the detail and its due date selected; elsewhere, and where the task
    holds that day already or holds none and none is given, nothing changes and nothing is saved.
    The day is compared, not the text, so a due date of Google of the same day is kept as it
    was. The selections and the field of the detail are kept. Raises what `save` raises,
    StoreError or OSError; the caller then goes on with the view and the store it had.
    """
    task = _edits_field(view, store, DetailField.DUE)
    if task is None or due_day(task) == (due or "")[:_SHOWN_TYPED]:
        return Arrangement(view, store)
    return _changed_task(
        view,
        store,
        save,
        lambda held, list_index, row, *, show_completed: with_dated_task(
            held, list_index, row, due, show_completed=show_completed
        ),
    )


# The most characters notes hold: the limit of the notes at Google.
NOTES_LIMIT = 8192


def edited_notes(view: View, store: Store, save: SaveStore, saved: str) -> Arrangement:
    """Give the selected task the notes the editor saved: change, save whole, follow.

    Only with the focus on the detail and its notes selected; elsewhere nothing changes and
    nothing is saved. Notes longer than the limit of Google are cut to it; notes equal to those
    the task holds save nothing. The selections and the field of the detail are kept. Raises what
    `save` raises, StoreError or OSError; the caller then goes on with the view and the store it
    had.
    """
    task = _edits_field(view, store, DetailField.NOTES)
    notes = saved[:NOTES_LIMIT]
    if task is None or task.notes == notes:
        return Arrangement(view, store)
    return _changed_task(
        view,
        store,
        save,
        lambda held, list_index, row, *, show_completed: with_noted_task(
            held, list_index, row, notes, show_completed=show_completed
        ),
    )


def deletes_task(view: View, store: Store) -> bool:
    """Whether dd deletes a task: the focus is on the tasks and the selected task list shows one.

    With the focus on the task lists or on the detail, on a task list that shows no task, as one
    with none or with hidden tasks alone, on a row that is not there and in a store with no task
    list there is no task to delete.
    """
    match view.focus:
        case Column.TASKS:
            return _selected_task(view, store) is not None
        case Column.LISTS | Column.DETAIL:
            return False
        case _:
            assert_never(view.focus)


def deleted_task(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Delete the selected task with every task below it: change, save whole, follow the row.

    Only where `deletes_task`; elsewhere nothing changes and nothing is saved. The task goes with
    its subtasks, the tasks not shown too. The selection stays at the row, where the task that took
    it stands, and goes to the last one when the last task was deleted, or to the first row when
    none is left; the title of the detail is selected, and the focus and the selected task list are
    kept. Raises what `save` raises, StoreError or OSError; the caller then goes on with the view
    and the store it had.
    """
    if not deletes_task(view, store):
        return Arrangement(view, store)
    arranged = with_removed_task(
        store, view.list_selected, view.task_selected, show_completed=view.show_completed
    )
    if arranged == store:
        return Arrangement(view, store)
    save(arranged)
    left = len(_shown_ids(view, arranged))
    selected = min(view.task_selected, max(left - 1, 0))
    return Arrangement(
        replace(view, task_selected=selected, field_selected=DetailField.TITLE), arranged
    )


def opens_list_title_row(view: View, store: Store) -> bool:
    """Whether o and O open the row for the title of a task list: the focus is on the task lists.

    A store with no task list takes its first one there too. With the focus on the tasks or on the
    detail the keys add a task, or nothing, and no such row opens.
    """
    match view.focus:
        case Column.LISTS:
            return True
        case Column.TASKS | Column.DETAIL:
            return False
        case _:
            assert_never(view.focus)


def added_list(
    view: View, store: Store, save: SaveStore, new_id: NewId, typed: str, *, below: bool
) -> Arrangement:
    """Add a task list of the title typed below or above the selected one: change, save, follow.

    The title is that of `new_task_title`. The new task list holds no task and has the id `new_id`
    gives; a store with no task list gets its first. A title that is empty or holds spaces alone
    and a row that does not open (`opens_list_title_row`) leave the view and the store as they
    were, nothing is saved and `new_id` is not asked; an id the store holds leaves them so too,
    after the id was asked. The new task list is selected, with its first task and the title of
    its detail, and the focus is kept. Raises what `save` raises, StoreError or OSError; the caller
    then goes on with the view and the store it had.
    """
    title = new_task_title(typed)
    if title is None or not opens_list_title_row(view, store):
        return Arrangement(view, store)
    list_id = new_id()
    arranged = with_added_list(store, view.list_selected, title=title, list_id=list_id, below=below)
    if arranged == store:
        return Arrangement(view, store)
    save(arranged)
    selected = [stored.task_list.id for stored in arranged.lists].index(list_id)
    return Arrangement(
        replace(view, list_selected=selected, task_selected=0, field_selected=DetailField.TITLE),
        arranged,
    )


def deletes_list(view: View, store: Store) -> bool:
    """Whether dd deletes a task list: the focus is on the task lists and one is selected.

    With the focus on the tasks or on the detail, on a row that is not there and in a store with no
    task list there is no task list to delete.
    """
    match view.focus:
        case Column.LISTS:
            return _stored_list(view, store) is not None
        case Column.TASKS | Column.DETAIL:
            return False
        case _:
            assert_never(view.focus)


def list_deletion_question(view: View, store: Store) -> str | None:
    """The line the bottom row asks before dd deletes a task list that holds tasks, else None.

    A task list holds tasks when its tuple does, the tasks not shown too, since they go with it;
    the line gives their number. A task list with no task, and a view where dd deletes none, ask
    nothing.
    """
    stored = _stored_list(view, store)
    if not deletes_list(view, store) or stored is None or not stored.tasks:
        return None
    count = len(stored.tasks)
    tasks = "1 task" if count == 1 else f"{count} tasks"
    return f"Delete this task list with its {tasks}? y deletes, any other key keeps"


def deleted_list(view: View, store: Store, save: SaveStore) -> Arrangement:
    """Delete the selected task list with its tasks: change, save whole, follow the row.

    Only where `deletes_list`; elsewhere nothing changes and nothing is saved. It asks nothing:
    the caller asks first where `list_deletion_question` gives a line. The selection stays at the
    row, where the task list that took it stands, and goes to the last one when the last task list
    was deleted, or to the first row when none is left; the first task and the title of the detail
    are selected, and the focus is kept. Raises what `save` raises, StoreError or OSError; the
    caller then goes on with the view and the store it had.
    """
    if not deletes_list(view, store):
        return Arrangement(view, store)
    arranged = with_removed_list(store, view.list_selected)
    if arranged == store:
        return Arrangement(view, store)
    save(arranged)
    selected = min(view.list_selected, max(arranged.list_count - 1, 0))
    return Arrangement(
        replace(view, list_selected=selected, task_selected=0, field_selected=DetailField.TITLE),
        arranged,
    )


# The view and the store as they were before each change this run saved, the oldest first.
Past = tuple[Arrangement, ...]


def recorded_change(past: Past, before: Arrangement, after: Arrangement) -> Past:
    """The past with `before` at its end when the change gave another store, else as it was.

    A change that left the store as it was saved nothing, so there is nothing to take back.
    """
    return past if after.store == before.store else (*past, before)


def undone_change(view: View, store: Store, save: SaveStore, past: Past) -> Arrangement:
    """Take back the last change of the past: its store saved whole, its view as it was.

    The store comes back whole, the base and the base title included, so the count of the changes
    made on this machine is what it was. With an empty past nothing changes and nothing is saved.
    Raises what `save` raises, StoreError or OSError; the caller then goes on with the view, the
    store and the past it had.
    """
    if not past:
        return Arrangement(view, store)
    save(past[-1].store)
    return past[-1]


def without_last_change(past: Past) -> Past:
    """The past with its last change dropped, an empty past staying empty."""
    return past[:-1]


def followed_view(view: View, before: Store, after: Store) -> View:
    """The view over the store `after` with what it had selected over `before` still selected.

    For a change that can add, move and take away task lists and tasks anywhere, as the choice of a
    version for a conflict. The selected task list and the selected task are followed by their ids
    to the rows where they stand; one that is gone leaves its row to the one that took it, or to
    the last one there is, a task list then with its first task, and another task with the title of
    its detail selected and no scroll of it. The focus is kept, but it goes left where its column
    has nothing left to select: from the detail to the tasks with no task, and to the task lists
    with no task list.
    """
    held, task = _stored_list(view, before), _selected_task(view, before)
    ids = [stored.task_list.id for stored in after.lists]
    if held is None or held.task_list.id not in ids:
        moved = replace(
            view,
            list_selected=min(view.list_selected, max(len(ids) - 1, 0)),
            task_selected=0,
            field_selected=DetailField.TITLE,
            detail_top=None,
        )
    else:
        moved = replace(view, list_selected=ids.index(held.task_list.id))
        row = 0 if task is None else _row_of(moved, after, task.id)
        moved = replace(moved, task_selected=row)
        now = _selected_task(moved, after)
        if task is None or now is None or now.id != task.id:
            moved = replace(moved, field_selected=DetailField.TITLE, detail_top=None)
    if not after.lists:
        return replace(moved, focus=Column.LISTS)
    if moved.focus is Column.DETAIL and _selected_task(moved, after) is None:
        return replace(moved, focus=Column.TASKS)
    return moved


def pushed_view(view: View, before: Store, after: Store) -> View:
    """The view over the store `after` a push left, with what it had selected over `before`.

    A task or a task list made at Google is given another id in the same row, so where the one
    selected is gone and each task list holds as many tasks as before, the view stays as it is.
    Else it is followed by the ids (`followed_view`), as where another punch changed the store.
    """
    held, task = _stored_list(view, before), _selected_task(view, before)
    ids = {stored.task_list.id for stored in after.lists}
    ids |= {each.id for stored in after.lists for each in stored.tasks}
    renamed = (held is not None and held.task_list.id not in ids) or (
        task is not None and task.id not in ids
    )
    counts = [len(stored.tasks) for stored in before.lists]
    if renamed and counts == [len(stored.tasks) for stored in after.lists]:
        return view
    return followed_view(view, before, after)


@dataclass(frozen=True)
class LinkToOpen:
    """The address of a link that may be handed to a browser."""

    address: str


# The line under the columns where the selected task has no link.
NO_LINK_LINE = "The task has no link."


def _in_one_row(address: str) -> str:
    """The address with each character that is not printed as a question mark."""
    return "".join(char if char.isprintable() else "?" for char in address)


def opened_line(address: str) -> str:
    """The line that names the address handed to the browser."""
    return f"Opened {address}"


def unopened_line(address: str) -> str:
    """The line that says the address was handed to no browser."""
    return f"No browser could open {address}"


def asked_line(address: str) -> str:
    """The line that says the terminal was asked to copy the address; it may not have done it."""
    return f"Asked the terminal to copy {address}"


def link_to_open(
    view: View, store: Store, number: int, refused: str = "Not opened"
) -> LinkToOpen | str | None:
    """What g then x, or g then y, does with the link of that number, counted from 1, of the
    selected task.

    With the focus on the tasks or on the detail and a task selected it is the address to hand
    over, or the line that says why none is: the task has no link, it has fewer links than the
    number, or the address is neither http nor https, a line that opens with `refused`. None, so
    nothing is done, with the focus on the task lists and with no task selected.
    """
    task = _selected_task(view, store)
    if view.focus is Column.LISTS or task is None:
        return None
    links = task_links(task)
    if not links:
        return NO_LINK_LINE
    if not 1 <= number <= len(links):
        count = "1 link" if len(links) == 1 else f"{len(links)} links"
        return f"The task has {count}, no link {number}."
    address = links[number - 1].link
    if not opens_in_browser(address):
        return f"{refused}, not http or https: {_in_one_row(address)}"
    return LinkToOpen(address)


def unsaved_line(error: OSError | StoreError) -> str:
    """The line that says the change was not saved and the store is as it was, and then why.

    The two facts stand first, so the row under the columns, which cuts a line at its end, keeps
    them and cuts the cause, which can hold a path of any length.
    """
    return f"Change not saved, the store is as it was: {error}."


def _stored_list(view: View, store: Store) -> StoredList | None:
    """The task list the view has selected, None when the store holds none there."""
    if view.list_selected >= len(store.lists):
        return None
    return store.lists[view.list_selected]


def _overview(view: View, store: Store) -> Overview:
    """The overview of the store with the selection of the view."""
    return replace(overview_of(store), selected=view.list_selected)


def _outline(view: View, store: Store) -> Outline:
    """The outline of the selected task list with the selected task of the view."""
    stored = _stored_list(view, store)
    return replace(
        outline_of(stored.tasks if stored else (), show_completed=view.show_completed),
        selected=view.task_selected,
    )


def _selected_task(view: View, store: Store) -> Task | None:
    """The task the view has selected, None when the selected task list shows none."""
    stored = _stored_list(view, store)
    shown = outline_tasks(stored.tasks, show_completed=view.show_completed) if stored else ()
    if view.task_selected >= len(shown):
        return None
    return shown[view.task_selected]


def _with_list_selected(view: View, selected: int) -> View:
    """The view with another task list selected: its first task, the title of its detail."""
    if selected == view.list_selected:
        return view
    return replace(view, list_selected=selected, task_selected=0, field_selected=DetailField.TITLE)


def _with_task_selected(view: View, selected: int) -> View:
    """The view with another task selected, the title of its detail selected."""
    if selected == view.task_selected:
        return view
    return replace(view, task_selected=selected, field_selected=DetailField.TITLE)


# The fields of the detail in the order j moves through them.
_FIELDS = tuple(DetailField)


def _with_field_moved(view: View, store: Store, step: int) -> View:
    """The view with the field `step` places on selected, kept on the first and on the last.

    With no task selected there is no field to move to, and the view stays.
    """
    if _selected_task(view, store) is None:
        return view
    place = min(max(_FIELDS.index(view.field_selected) + step, 0), len(_FIELDS) - 1)
    return replace(view, field_selected=_FIELDS[place])


def moved_down_view(view: View, store: Store) -> View:
    """The view after j: the selection of the focused column one down, or the next field.

    A selection stays on its last entry, and the detail on its last field. Another task list
    brings its first task and the title of its detail; another task brings the title of its
    detail.
    """
    match view.focus:
        case Column.LISTS:
            return _with_list_selected(view, moved_down_overview(_overview(view, store)).selected)
        case Column.TASKS:
            return _with_task_selected(view, moved_down_outline(_outline(view, store)).selected)
        case Column.DETAIL:
            return _with_field_moved(view, store, 1)
        case _:
            assert_never(view.focus)


def moved_up_view(view: View, store: Store) -> View:
    """The view after k: the selection of the focused column one up, or the field before.

    A selection stays on its first entry, and the detail on its title.
    """
    match view.focus:
        case Column.LISTS:
            return _with_list_selected(view, moved_up_overview(_overview(view, store)).selected)
        case Column.TASKS:
            return _with_task_selected(view, moved_up_outline(_outline(view, store)).selected)
        case Column.DETAIL:
            return _with_field_moved(view, store, -1)
        case _:
            assert_never(view.focus)


def moved_right_view(view: View, store: Store) -> View:
    """The view after l or Enter: the focus one column to the right, every selection kept.

    From the task lists the focus goes to the tasks of the selected task list, one that shows no
    task too, as one with none or with hidden tasks alone, so o and O can add its first task. From
    the tasks it goes to the detail of the selected task, and stays where no task is selected.
    The focus stays on the task lists where the store holds none, and on the detail.
    """
    match view.focus:
        case Column.LISTS:
            return (
                replace(view, focus=Column.TASKS) if _stored_list(view, store) is not None else view
            )
        case Column.TASKS:
            return (
                replace(view, focus=Column.DETAIL)
                if _selected_task(view, store) is not None
                else view
            )
        case Column.DETAIL:
            return view
        case _:
            assert_never(view.focus)


def moved_left_view(view: View, store: Store) -> View:
    """The view after h: the focus one column to the left, every selection kept.

    The focus stays on the task lists.
    """
    match view.focus:
        case Column.LISTS:
            return view
        case Column.TASKS:
            return replace(view, focus=Column.LISTS)
        case Column.DETAIL:
            return replace(view, focus=Column.TASKS)
        case _:
            assert_never(view.focus)


def column_lines(view: View, store: Store, column: Column) -> list[str]:
    """The lines of one column: the task lists, the tasks of the selected one, or the detail.

    The detail gives every line, from its title. A task list that shows no task, as one with
    none or with hidden tasks alone, gives no line of tasks and none of detail.
    """
    match column:
        case Column.LISTS:
            return overview_lines(_overview(view, store))
        case Column.TASKS:
            return outline_lines(_outline(view, store))
        case Column.DETAIL:
            task = _selected_task(view, store)
            return [] if task is None else detail_lines(task)
        case _:
            assert_never(column)


ELLIPSIS = "\u2026"


def _cells(char: str) -> int:
    """The terminal cells one character takes: 0 for a combining mark, 2 for a wide one, else 1."""
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def cut_row(row: str, width: int) -> str:
    """The row as it is when it fits `width` cells, else cut to `width` cells ending in the mark.

    The mark is the one character U+2026, the one Textual draws on the edge of a frame. A wide
    character that would cross the end is dropped. A width of 0 or less leaves nothing. Each
    character of ASCII takes one cell, so a row of them alone is cut by its length, unmeasured.
    """
    if row.isascii():
        if len(row) <= width:
            return row
        return row[: width - 1] + ELLIPSIS if width > 0 else ""
    if sum(_cells(char) for char in row) <= width:
        return row
    kept, used = "", 0
    for char in row:
        if used + _cells(char) > width - 1:
            break
        kept, used = kept + char, used + _cells(char)
    return kept + ELLIPSIS if width > 0 else ""


def wrapped_rows(line: str, width: int) -> list[str]:
    """The rows one line of the detail takes at `width`: the line itself when it fits.

    A longer line breaks at its spaces, and a word longer than the width is broken where the row
    ends; a row after the first keeps the indentation of the line, so a line of the notes stays
    under the name of its field. A width of 0 or less, before the first layout, keeps the line
    whole. Characters are counted, not cells, so a wide character may still be wrapped where it
    is drawn.
    """
    if width <= 0 or len(line) <= width:
        return [line]
    indent = line[: len(line) - len(line.lstrip(" "))]
    rows = textwrap.wrap(
        line, width, subsequent_indent=indent if len(indent) < width else "", break_on_hyphens=False
    )
    return rows or [line]


def column_rows(view: View, store: Store, column: Column, width: int) -> list[str]:
    """The rows one column draws at `width` cells: the lists and the tasks cut, the detail wrapped.

    A row of the lists and of the tasks counts whole against the width, its selection mark, its
    indentation and its done mark with it. A line of the detail is never cut: it is wrapped into
    rows of the width (`wrapped_rows`), so the window of the column counts the rows it draws.
    """
    lines = column_lines(view, store, column)
    match column:
        case Column.LISTS | Column.TASKS:
            return [cut_row(line, width) for line in lines]
        case Column.DETAIL:
            return [row for line in lines for row in wrapped_rows(line, width)]
        case _:
            assert_never(column)


def detail_row(view: View, store: Store, width: int) -> int:
    """The index of the row of the detail at `width` where the selected field starts.

    It is the first row of the name of the field, after the rows every line above it wraps into;
    0 where no task is selected.
    """
    task = _selected_task(view, store)
    if task is None:
        return 0
    above = detail_lines(task)[: field_line(task, view.field_selected)]
    return sum(len(wrapped_rows(line, width)) for line in above)


@dataclass(frozen=True)
class Edges:
    """The titles of the two edges of the frame: the top one and the bottom one, "" for none."""

    top: str = ""
    bottom: str = ""


def frame_titles(view: View, store: Store) -> Edges:
    """The titles of the edges: the selected task list on the top, the selected task below.

    Each is given whole, the frame cuts it to its width. A task list that shows no task has no
    title on the bottom edge, and a store with no task list none on either.
    """
    stored = _stored_list(view, store)
    task = _selected_task(view, store)
    return Edges(
        "" if stored is None else stored.task_list.title,
        "" if task is None else task.title,
    )


def focused_row(view: View) -> int:
    """The index of the row drawn highlighted in the focused column, as `selected_row` gives it."""
    return selected_row(view, view.focus)


def selected_row(view: View, column: Column) -> int:
    """The index of the row a column has selected, whether it has the focus or not.

    The selected task list, the selected task, or 0 for the detail, whose selected row depends on
    the width it wraps at and is given by `selected_row_at`.
    """
    match column:
        case Column.LISTS:
            return view.list_selected
        case Column.TASKS:
            return view.task_selected
        case Column.DETAIL:
            return 0
        case _:
            assert_never(column)


def selected_row_at(view: View, store: Store, column: Column, width: int) -> int:
    """The index of the row a column has selected among the rows it draws at `width`.

    The selected task list and the selected task, as `selected_row` gives them; in the detail the
    row where the selected field starts (`detail_row`).
    """
    match column:
        case Column.LISTS | Column.TASKS:
            return selected_row(view, column)
        case Column.DETAIL:
            return detail_row(view, store, width)
        case _:
            assert_never(column)


def window_row_at(view: View, store: Store, column: Column, width: int) -> int:
    """The row a column's window follows at `width`: its selected row (`selected_row_at`), except
    for the detail the focus has left, which is drawn from its first row, so 0.

    With the focus on the detail the window keeps the field selected in sight; once the focus is on
    the tasks or the task lists, the detail is drawn from its title, as before the focus first
    moved onto it.
    """
    if column is Column.DETAIL and view.focus is not Column.DETAIL:
        return 0
    return selected_row_at(view, store, column, width)


@dataclass(frozen=True)
class Window:
    """The rows of a column that are shown, and the index of the first one among all its rows."""

    top: int
    rows: tuple[str, ...]


def window_top(count: int, selected: int, height: int, top: int) -> int:
    """The index of the first row shown, for a column of `count` rows at `height` rows.

    The window of the last `top` moves only when the selection would leave it, by as many rows as
    that takes, as vim scrolls; a selection past the rows stands on the last one. A column that
    fits the height has the top 0, and the top never leaves empty rows below the last one. With no
    height, as before the first layout, the top is kept. The same arguments again give the same
    top, so a paint repeated changes nothing.
    """
    if height <= 0:
        return max(top, 0)
    last = min(max(selected, 0), count - 1)
    if last < top:
        top = last
    elif last >= top + height:
        top = last - height + 1
    return min(max(top, 0), max(count - height, 0))


def shown_window(rows: Sequence[str], selected: int, height: int, top: int) -> Window:
    """The window over the rows of a column: the rows shown at `height`, from the top it gives.

    The top comes from `window_top`; with no height no row is shown.
    """
    first = window_top(len(rows), selected, height, top)
    return Window(first, tuple(rows[first : first + max(height, 0)]))


class Scroll(Enum):
    """The scrolls of the detail, each the move of one key: a row or half a column, down or up."""

    ROW_DOWN = "row_down"
    ROW_UP = "row_up"
    HALF_DOWN = "half_down"
    HALF_UP = "half_up"


def clamped_top(count: int, height: int, top: int) -> int:
    """The index of the first row shown for `count` rows at `height` rows, `top` kept as far as
    it leaves a row at the first place and no empty row below the last one. With no height, as
    before the first layout, the top is kept."""
    if height <= 0:
        return max(top, 0)
    return min(max(top, 0), max(count - height, 0))


def scrolled_top(count: int, height: int, top: int, scroll: Scroll) -> int:
    """The index of the first row shown after the scroll, for `count` rows at `height` rows.

    A row scrolls by one row and half a column by half the height, at least one row. The top
    stops at the first row and at the last that leaves no empty row below the rows. With no
    height, as before the first layout, the top is kept.
    """
    if height <= 0:
        return max(top, 0)
    match scroll:
        case Scroll.ROW_DOWN:
            step = 1
        case Scroll.ROW_UP:
            step = -1
        case Scroll.HALF_DOWN:
            step = max(height // 2, 1)
        case Scroll.HALF_UP:
            step = -max(height // 2, 1)
        case _:
            assert_never(scroll)
    return clamped_top(count, height, top + step)


def detail_rows_of(view: View, store: Store, width: int, field: DetailField) -> range:
    """The indices of the rows of the detail at `width` that belong to the field.

    The rows of the lines of the field (`field_lines`) after the rows every line above it wraps
    into; empty where no task is selected.
    """
    task = _selected_task(view, store)
    if task is None:
        return range(0)
    lines = detail_lines(task)
    span = field_lines(task, field)
    first = sum(len(wrapped_rows(line, width)) for line in lines[: span.start])
    count = sum(len(wrapped_rows(line, width)) for line in lines[span.start : span.stop])
    return range(first, first + count)


def _field_at(view: View, store: Store, width: int, row: int) -> DetailField:
    """The field whose rows hold the row of the detail; the last field for a row past them."""
    for field in _FIELDS:
        if row in detail_rows_of(view, store, width, field):
            return field
    return _FIELDS[-1]


def scrolled_view(
    view: View, store: Store, size: tuple[int, int], top: int, scroll: Scroll
) -> View:
    """The view after a scroll key: the detail moved from the first row shown, `top`.

    `size` is the width and the height of the detail. Only with the focus on the detail and rows
    that do not all fit the height does it scroll; otherwise the view is as it was. The field
    selected stays in view, one of its rows at least: when the scroll takes every row of it out,
    the field of the first row shown is selected after a scroll down, that of the last row shown
    after a scroll up. The view keeps the top it is given until another key is pressed.
    """
    width, height = size
    rows = len(column_rows(view, store, Column.DETAIL, width))
    if view.focus is not Column.DETAIL or height <= 0 or rows <= height:
        return view
    first = scrolled_top(rows, height, top, scroll)
    shown = range(first, first + height)
    own = detail_rows_of(view, store, width, view.field_selected)
    if own.start < shown.stop and shown.start < own.stop:
        return replace(view, detail_top=first)
    edge = shown.start if own.stop <= shown.start else shown.stop - 1
    return replace(view, detail_top=first, field_selected=_field_at(view, store, width, edge))
