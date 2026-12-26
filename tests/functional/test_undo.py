"""The criterion of S-0026: u undoes the last change made in this run of the view, saved at once.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept, as its text reads
back; never main(). The data is invented. The first task list holds a task with two subtasks and a
hidden third one, and another task, and has a base, as a store a pull left; the second holds none.
The bottom row is the Input with the id `title`.
"""

import asyncio
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import count

import pytest
from textual.widgets import Input, Static

from punchlist.pull import pull_refusal
from punchlist.store import (
    SaveStore,
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
)
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import unsaved_line
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

# The tests of the behavior of u, which fail until the key is bound; the last Task removes it.
_NOT_BOUND = pytest.mark.xfail(strict=True, reason="S-0026: u is not bound to the view yet")


def _task(
    id: str, title: str, position: str, parent: str | None = None, *, hidden: bool = False
) -> Task:
    """An invented open task."""
    return Task(
        id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ()
    )


_TASKS = (
    _task("a", "Alpha", "10"),
    _task("a1", "Alpha one", "10", "a"),
    _task("a2", "Alpha two", "20", "a"),
    _task("a3", "Alpha hidden", "30", "a", hidden=True),
    _task("b", "Bravo", "20"),
)
_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)
_FIRST_FRAME = "> [ ] Alpha\n    [ ] Alpha one\n    [ ] Alpha two\n  [ ] Bravo"
_SYNC_LINE = "Local only: no sync is set up."
_TO_ALPHA = ["l"]
_TO_BRAVO = ["l", "j", "j", "j"]
_DD = ["d", "d"]
_U = ["u"]
# The Given of the criterion: Bravo marked done, then Alpha with its subtasks deleted.
_GIVEN = [*_TO_BRAVO, "x", "k", "k", "k", *_DD]


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


# One change of each kind the view saves today, the keys that make it from the first frame.
_CHANGES = {
    "a task list moved": ["J"],
    "a task moved": [*_TO_ALPHA, "J"],
    "a task marked done": [*_TO_BRAVO, "x"],
    "a task added": [*_TO_ALPHA, "o", *_typed("New"), "enter"],
    "a title of a task edited": [*_TO_ALPHA, "i", *_typed("Zed"), "enter"],
    "a title of a task list edited": ["i", *_typed("Zed"), "enter"],
    "a task deleted": [*_TO_ALPHA, *_DD],
}
_KINDS = pytest.mark.parametrize("keys", list(_CHANGES.values()), ids=list(_CHANGES))
# The kinds the pull guard counts: the move of a task list is none, a pull keeps its place.
_COUNTED = pytest.mark.parametrize(
    "keys",
    [keys for kind, keys in _CHANGES.items() if kind != "a task list moved"],
    ids=[kind for kind in _CHANGES if kind != "a task list moved"],
)


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the bottom edge, the focused column, the bottom row."""

    tasks: str
    detail: str
    bottom: str
    line: str
    focused: str
    title: str | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(
    keys: Sequence[str],
    store: Store = _STORE,
    save: Callable[[list[Store]], SaveStore] = lambda saved: saved.append,
) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved.

    The ids of the tasks added are n1, n2 and so on.
    """
    saved: list[Store] = []
    numbers = count(1)

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, save(saved), lambda: f"n{next(numbers)}")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows = [row for row in app.query("#title").results(Input) if row.display]
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                _text(app, "tasks"),
                _text(app, "detail"),
                str(app.query_one("#frame").border_subtitle or ""),
                _text(app, "sync"),
                focused[0],
                rows[0].value if rows else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _failing_on(call: int) -> Callable[[list[Store]], SaveStore]:
    """A save that keeps what it is given, but says the disk is full from its call-th call on."""

    def make(saved: list[Store]) -> SaveStore:
        calls: list[int] = []

        def save(store: Store) -> None:
            calls.append(1)
            if len(calls) >= call:
                raise OSError("disk full")
            saved.append(store)

        return save

    return make


def _failing_at(call: int) -> Callable[[list[Store]], SaveStore]:
    """A save that keeps what it is given, but says the disk is full at its call-th call only."""

    def make(saved: list[Store]) -> SaveStore:
        calls: list[int] = []

        def save(store: Store) -> None:
            calls.append(1)
            if len(calls) == call:
                raise OSError("disk full")
            saved.append(store)

        return save

    return make


def _last_saved(seen: _Seen) -> Store:
    """The last store saved, the empty store when none was."""
    return seen.saved[-1] if seen.saved else Store()


def _ids(store: Store, index: int = 0) -> list[str]:
    """The ids of the tasks of the task list at `index`, in the order the store holds them."""
    return [task.id for task in store.lists[index].tasks]


def _marked(seen: _Seen) -> str:
    """The title of the task of the row marked in the tasks, none for no row marked."""
    rows = [row for row in seen.tasks.splitlines() if row.startswith(">")]
    return re.sub(r"^>\s*\[.\] ", "", rows[0]) if rows else ""


def _kept(seen: _Seen, store: Store = _STORE) -> Store:
    """The store the scenario left saved, as the file holds it and reads back."""
    return store_from_text(store_to_text((store, *seen.saved)[-1]))


@_NOT_BOUND
class TestUAfterADeleteAndAMark:
    def test_the_deleted_task_is_back_in_its_row_with_its_subtasks(self) -> None:
        tasks = _scenario([*_GIVEN, *_U]).tasks
        assert tasks == "> [ ] Alpha\n    [ ] Alpha one\n    [ ] Alpha two\n  [x] Bravo"

    def test_the_saved_store_holds_the_task_with_its_subtasks_the_hidden_one_too(self) -> None:
        assert _ids(_last_saved(_scenario([*_GIVEN, *_U]))) == ["a", "a1", "a2", "a3", "b"]

    def test_the_task_marked_before_stays_done(self) -> None:
        saved = _last_saved(_scenario([*_GIVEN, *_U]))
        assert saved.lists[0].tasks[4].status is TaskStatus.COMPLETED

    def test_the_task_brought_back_is_selected(self) -> None:
        assert _marked(_scenario([*_GIVEN, *_U])) == "Alpha"

    def test_the_detail_shows_the_task_brought_back(self) -> None:
        assert _scenario([*_GIVEN, *_U]).detail.startswith("Title: Alpha")

    def test_each_change_and_the_undo_is_saved(self) -> None:
        assert len(_scenario([*_GIVEN, *_U]).saved) == 3


class TestUKeepsWhatItDoesNotTouch:
    def test_the_focus_stays_on_the_tasks(self) -> None:
        assert _scenario([*_GIVEN, *_U]).focused == "tasks"

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _scenario([*_GIVEN, *_U]).line == _SYNC_LINE


@_NOT_BOUND
class TestASecondU:
    def test_the_task_marked_is_open_again(self) -> None:
        assert _last_saved(_scenario([*_GIVEN, *_U, *_U])) == _STORE

    def test_the_tasks_are_as_they_were_at_first(self) -> None:
        tasks = _scenario([*_GIVEN, *_U, *_U]).tasks
        assert tasks == "  [ ] Alpha\n    [ ] Alpha one\n    [ ] Alpha two\n> [ ] Bravo"

    def test_four_saves_were_made(self) -> None:
        assert len(_scenario([*_GIVEN, *_U, *_U]).saved) == 4


class TestAUWithNothingToUndo:
    def test_u_on_a_view_not_changed_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, *_U]).saved == ()

    def test_u_on_a_view_not_changed_leaves_the_tasks(self) -> None:
        assert _scenario([*_TO_ALPHA, *_U]).tasks == _FIRST_FRAME

    def test_u_on_a_view_not_changed_leaves_the_focus(self) -> None:
        assert _scenario([*_TO_ALPHA, *_U]).focused == "tasks"

    def test_u_in_a_store_with_no_task_list_saves_nothing(self) -> None:
        assert _scenario(_U, Store()).saved == ()

    def test_u_after_a_title_typed_and_cancelled_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *_typed("New"), "escape", *_U]).saved == ()

    def test_u_after_a_title_saved_as_it_was_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "enter", *_U]).saved == ()

    def test_u_after_a_move_that_moved_nothing_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "K", *_U]).saved == ()

    def test_u_after_a_failed_save_undoes_nothing(self) -> None:
        assert _scenario([*_TO_BRAVO, "x", *_U], save=_failing_on(1)).saved == ()


class TestEveryKindOfChangeIsUndone:
    @_NOT_BOUND
    @_KINDS
    def test_the_store_saved_is_the_store_as_it_was(self, keys: list[str]) -> None:
        assert _last_saved(_scenario([*keys, *_U])) == _STORE

    @_NOT_BOUND
    @_KINDS
    def test_the_text_of_the_store_is_that_of_the_store_as_it_was(self, keys: list[str]) -> None:
        text = store_to_text(_last_saved(_scenario([*keys, *_U])))
        assert text == store_to_text(_STORE)

    @_NOT_BOUND
    @_KINDS
    def test_the_change_and_its_undo_are_two_saves(self, keys: list[str]) -> None:
        assert len(_scenario([*keys, *_U]).saved) == 2

    @_NOT_BOUND
    @_COUNTED
    def test_the_change_counts_none_once_undone(self, keys: list[str]) -> None:
        assert local_change_count(_last_saved(_scenario([*keys, *_U]))) == 0


@_NOT_BOUND
class TestTheSelectionGoesBackToTheViewBeforeTheChange:
    def test_a_task_moved_has_the_tasks_in_their_first_rows(self) -> None:
        assert _scenario([*_TO_ALPHA, "J", *_U]).tasks == _FIRST_FRAME

    def test_a_task_list_moved_has_its_tasks_shown_though_the_selection_moved_since(self) -> None:
        assert _scenario(["J", "k", *_U, "l"]).tasks == _FIRST_FRAME

    def test_a_task_added_is_gone_and_the_task_it_followed_is_selected(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", *_U]
        assert _marked(_scenario(keys)) == "Alpha"

    def test_a_task_added_is_gone_from_the_frame(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", *_U]
        assert _scenario(keys).tasks == _FIRST_FRAME

    def test_a_title_edited_is_the_title_it_was(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *_typed("Zed"), "enter", *_U]).bottom == "Alpha"

    def test_the_view_before_the_change_comes_back_though_the_focus_moved_since(self) -> None:
        assert _scenario([*_TO_BRAVO, "x", "h", *_U]).focused == "tasks"

    def test_the_view_before_the_change_comes_back_though_the_selection_moved_since(self) -> None:
        assert _marked(_scenario([*_TO_BRAVO, "x", "k", "k", *_U])) == "Bravo"

    def test_a_deleted_last_task_is_selected_again(self) -> None:
        assert _marked(_scenario([*_TO_BRAVO, *_DD, *_U])) == "Bravo"


@_NOT_BOUND
class TestSeveralChangesAreUndoneOneByOne:
    def test_three_changes_and_three_us_bring_the_store_back_to_the_first(self) -> None:
        keys = [*_TO_BRAVO, "x", "k", "k", "k", "J", *_DD, *_U, *_U, *_U]
        assert _last_saved(_scenario(keys)) == _STORE

    def test_two_us_of_three_changes_leave_the_first_change(self) -> None:
        keys = [*_TO_BRAVO, "x", "k", "k", "k", "J", *_DD, *_U, *_U]
        assert _scenario(keys).saved[-1].lists[0].tasks[4].status is TaskStatus.COMPLETED

    def test_a_u_more_than_the_changes_made_saves_nothing_more(self) -> None:
        keys = [*_TO_BRAVO, "x", "k", "k", "k", "J", *_DD, *_U, *_U, *_U, *_U, *_U]
        assert len(_scenario(keys).saved) == 6

    def test_a_change_after_a_u_is_undone_by_the_next_u(self) -> None:
        keys = [*_TO_BRAVO, "x", *_U, "k", "x", *_U]
        assert _last_saved(_scenario(keys)) == _STORE

    def test_a_u_after_the_last_change_was_undone_saves_nothing_more(self) -> None:
        assert len(_scenario([*_TO_BRAVO, "x", *_U, *_U]).saved) == 2


class TestAUDoesNotReachBeforeThisRun:
    def test_a_new_run_has_nothing_to_undo(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        assert _scenario([*_TO_ALPHA, *_U], kept).saved == ()

    @_NOT_BOUND
    def test_a_new_run_undoes_only_its_own_change(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        keys = [*_TO_ALPHA, "x", *_U, *_U]
        assert len(_scenario(keys, kept).saved) == 2

    @_NOT_BOUND
    def test_a_new_run_undoes_to_the_store_it_opened_with(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        assert _last_saved(_scenario([*_TO_ALPHA, "x", *_U, *_U], kept)) == kept

    @_NOT_BOUND
    def test_the_undo_holds_after_a_new_run(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD, *_U]))
        assert _scenario(_TO_ALPHA, kept).tasks == _FIRST_FRAME


class TestWhileTheTitleIsTyped:
    def test_u_types_its_letter_in_the_row_of_a_new_task(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *_U]).title == "u"

    def test_u_types_its_letter_in_the_row_of_an_edit(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *_U]).title == "Alphau"

    def test_u_undoes_nothing_while_the_row_is_open(self) -> None:
        assert len(_scenario([*_TO_BRAVO, "x", "o", *_U]).saved) == 1

    def test_the_task_added_is_titled_with_the_letter(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, "o", *_U, "enter"]))
        assert [task.title for task in saved.lists[0].tasks][-1] == "u"

    @_NOT_BOUND
    def test_u_undoes_again_once_the_row_is_closed(self) -> None:
        keys = [*_TO_BRAVO, "x", "o", "escape", *_U]
        assert _last_saved(_scenario(keys)) == _STORE


class TestAPendingDThenU:
    def test_the_u_is_used_up_and_undoes_nothing(self) -> None:
        assert len(_scenario([*_TO_BRAVO, "x", "d", *_U]).saved) == 1

    @_NOT_BOUND
    def test_the_next_u_undoes(self) -> None:
        assert _last_saved(_scenario([*_TO_BRAVO, "x", "d", *_U, *_U])) == _STORE

    def test_no_task_is_deleted(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", *_U]).saved == ()


class TestASaveThatFailsOnTheUndoKeeps:
    def test_the_change_stays(self) -> None:
        seen = _scenario([*_TO_BRAVO, "x", *_U], save=_failing_on(2))
        assert seen.tasks == "  [ ] Alpha\n    [ ] Alpha one\n    [ ] Alpha two\n> [x] Bravo"

    def test_the_store_saved_is_that_of_the_change(self) -> None:
        seen = _scenario([*_TO_BRAVO, "x", *_U], save=_failing_on(2))
        assert len(seen.saved) == 1

    def test_the_line_is_the_line_of_the_sync_again_after_that_undo(self) -> None:
        seen = _scenario([*_TO_BRAVO, "x", *_U, *_U], save=_failing_at(2))
        assert seen.line == _SYNC_LINE


@_NOT_BOUND
class TestASaveThatFailsOnTheUndo:
    def test_the_line_says_the_change_could_not_be_saved(self) -> None:
        seen = _scenario([*_TO_BRAVO, "x", *_U], save=_failing_on(2))
        assert seen.line == unsaved_line(OSError("disk full"))

    def test_the_next_u_tries_again_and_undoes(self) -> None:
        seen = _scenario([*_TO_BRAVO, "x", *_U, *_U], save=_failing_at(2))
        assert _last_saved(seen) == _STORE


class TestTheGuardOfThePull:
    @_NOT_BOUND
    def test_a_task_deleted_and_brought_back_counts_none(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_ALPHA, *_DD, *_U]))) == 0

    @_NOT_BOUND
    def test_the_pull_is_not_refused_after_the_undo(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, *_DD, *_U]))
        assert pull_refusal(saved, force=False) is None

    def test_the_pull_is_refused_while_the_deletion_stands(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, *_DD]))
        assert (pull_refusal(saved, force=False) or "").startswith(
            "Nothing pulled: 4 changes made on this machine"
        )

    @_NOT_BOUND
    def test_the_count_of_the_changes_left_is_that_of_the_first(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_GIVEN, *_U]))) == 1

    @_NOT_BOUND
    def test_the_count_after_both_are_undone_is_none(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_GIVEN, *_U, *_U]))) == 0

    @_NOT_BOUND
    def test_the_task_list_with_its_base_whole_is_as_it_was_after_the_undo(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, *_DD, *_U]))
        assert saved.lists[0] == _STORE.lists[0]

    @_NOT_BOUND
    def test_the_task_list_with_its_base_title_is_as_it_was_after_the_undo(self) -> None:
        saved = _last_saved(_scenario(["i", *_typed("Zed"), "enter", *_U]))
        assert saved.lists[0] == _STORE.lists[0]

    @_NOT_BOUND
    def test_the_count_holds_in_a_new_run(self) -> None:
        assert local_change_count(_kept(_scenario([*_TO_ALPHA, *_DD, *_U]))) == 0

    @_NOT_BOUND
    def test_a_task_added_here_and_undone_leaves_no_entry_of_it(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", *_U]
        assert "n1" not in _ids(_last_saved(_scenario(keys)))
