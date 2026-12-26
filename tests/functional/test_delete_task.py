"""The criterion of S-0025: dd deletes the selected task with its subtasks, saved at once.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept, as its text reads
back; never main(). The data is invented. The first task list holds a task with two subtasks and a
hidden third one, and another task, and has a base, as a store a pull left; the second holds none.
The bottom row is the Input with the id `title`.
"""

import asyncio
import json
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

# The tests of the behavior of dd, which fail until the key is bound; the last Task removes it.
_NOT_BOUND = pytest.mark.xfail(strict=True, reason="S-0025: dd is not bound to the view yet")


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
_TO_ALPHA_ONE = ["l", "j"]
_TO_ALPHA_TWO = ["l", "j", "j"]
_TO_BRAVO = ["l", "j", "j", "j"]
_TO_CLEARED = ["j", "l"]
_DD = ["d", "d"]


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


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


def _failing_save(saved: list[Store]) -> SaveStore:
    """A save that keeps nothing and says the disk is full."""

    def save(store: Store) -> None:
        raise OSError("disk full")

    return save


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
class TestDDOnATaskWithSubtasks:
    def test_the_task_and_its_subtasks_leave_the_tasks(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD]).tasks == "> [ ] Bravo"

    def test_one_store_is_saved(self) -> None:
        assert len(_scenario([*_TO_ALPHA, *_DD]).saved) == 1

    def test_the_saved_store_holds_no_subtask_of_it_not_even_a_hidden_one(self) -> None:
        assert _ids(_last_saved(_scenario([*_TO_ALPHA, *_DD]))) == ["b"]

    def test_the_task_that_took_its_row_is_selected(self) -> None:
        assert _marked(_scenario([*_TO_ALPHA, *_DD])) == "Bravo"

    def test_the_detail_shows_the_task_that_took_its_row(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD]).detail.startswith("Title: Bravo")

    def test_the_bottom_edge_shows_the_title_of_that_task(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD]).bottom == "Bravo"

    def test_the_other_task_is_as_it_was(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, *_DD]))
        assert saved.lists[0].tasks == (_TASKS[4],)

    def test_the_other_task_list_is_as_it_was(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, *_DD]))
        assert saved.lists[1] == _STORE.lists[1]


class TestDDKeepsWhatItDoesNotTouch:
    def test_the_focus_stays_on_the_tasks(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD]).focused == "tasks"

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD]).line == _SYNC_LINE

    def test_the_store_is_of_the_format_1_when_saved(self) -> None:
        text = store_to_text(_last_saved(_scenario([*_TO_ALPHA, *_DD])))
        assert json.loads(text)["format"] == 1


@_NOT_BOUND
class TestDDOnASubtask:
    def test_the_subtask_leaves_the_tasks(self) -> None:
        tasks = _scenario([*_TO_ALPHA_ONE, *_DD]).tasks
        assert tasks == "  [ ] Alpha\n>   [ ] Alpha two\n  [ ] Bravo"

    def test_only_the_subtask_leaves_the_store(self) -> None:
        assert _ids(_last_saved(_scenario([*_TO_ALPHA_ONE, *_DD]))) == ["a", "a2", "a3", "b"]

    def test_the_subtask_that_took_its_row_is_selected(self) -> None:
        assert _marked(_scenario([*_TO_ALPHA_ONE, *_DD])) == "Alpha two"

    def test_the_task_that_follows_takes_the_row_of_the_last_subtask(self) -> None:
        assert _marked(_scenario([*_TO_ALPHA_TWO, *_DD])) == "Bravo"


@_NOT_BOUND
class TestDDOnTheLastTask:
    def test_the_selection_goes_to_the_last_one(self) -> None:
        assert _marked(_scenario([*_TO_BRAVO, *_DD])) == "Alpha two"

    def test_the_task_leaves_the_tasks(self) -> None:
        assert _scenario([*_TO_BRAVO, *_DD]).tasks.count("Bravo") == 0

    def test_the_task_leaves_the_store(self) -> None:
        assert _ids(_last_saved(_scenario([*_TO_BRAVO, *_DD]))) == ["a", "a1", "a2", "a3"]

    def test_the_detail_shows_the_last_one(self) -> None:
        assert _scenario([*_TO_BRAVO, *_DD]).detail.startswith("Title: Alpha two")


@_NOT_BOUND
class TestTwoDeletions:
    def test_the_tasks_are_empty_after_the_last_one_goes(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD, *_DD]).tasks == ""

    def test_each_deletion_is_saved(self) -> None:
        assert len(_scenario([*_TO_ALPHA, *_DD, *_DD]).saved) == 2

    def test_the_store_holds_no_task_of_the_list(self) -> None:
        assert _ids(_last_saved(_scenario([*_TO_ALPHA, *_DD, *_DD]))) == []

    def test_a_third_d_arms_the_next_and_deletes_nothing(self) -> None:
        assert len(_scenario([*_TO_ALPHA, *_DD, "d"]).saved) == 1


class TestASingleD:
    def test_d_alone_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d"]).saved == ()

    def test_d_alone_leaves_the_tasks_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "d"]).tasks == _FIRST_FRAME

    def test_d_then_j_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "j"]).saved == ()

    def test_d_then_j_then_d_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "j", "d"]).saved == ()

    def test_d_then_escape_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "escape"]).saved == ()

    def test_d_then_escape_then_d_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "escape", "d"]).saved == ()

    def test_d_then_h_then_d_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "h", "d"]).saved == ()

    @_NOT_BOUND
    def test_the_key_after_d_is_swallowed_j_moves_nothing(self) -> None:
        assert _marked(_scenario([*_TO_ALPHA, "d", "j"])) == "Alpha"

    @_NOT_BOUND
    def test_the_key_after_d_is_swallowed_x_marks_nothing_done(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "x"]).saved == ()

    @_NOT_BOUND
    def test_the_key_after_d_is_swallowed_l_moves_no_focus(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "l"]).focused == "tasks"

    @_NOT_BOUND
    def test_the_key_after_d_is_swallowed_h_moves_no_focus(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "h"]).focused == "tasks"

    @_NOT_BOUND
    def test_the_key_after_d_is_swallowed_o_opens_no_row(self) -> None:
        assert _scenario([*_TO_ALPHA, "d", "o"]).title is None

    @_NOT_BOUND
    def test_escape_after_d_is_used_up_and_the_next_dd_deletes(self) -> None:
        assert len(_scenario([*_TO_ALPHA, "d", "escape", *_DD]).saved) == 1

    @_NOT_BOUND
    def test_the_key_after_d_is_used_up_and_the_next_dd_deletes(self) -> None:
        assert len(_scenario([*_TO_ALPHA, "d", "j", *_DD]).saved) == 1

    @_NOT_BOUND
    def test_the_dd_after_a_swallowed_key_deletes_the_selected_task_not_a_moved_one(self) -> None:
        assert _ids(_last_saved(_scenario([*_TO_ALPHA, "d", "j", *_DD]))) == ["b"]


class TestNothingToDelete:
    def test_on_a_task_list_with_no_task_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_CLEARED, *_DD]).saved == ()

    def test_on_a_task_list_with_no_task_the_tasks_stay_empty(self) -> None:
        assert _scenario([*_TO_CLEARED, *_DD]).tasks == ""

    def test_with_the_focus_on_the_detail_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_ALPHA, "l", *_DD]).saved == ()

    def test_with_the_focus_on_the_detail_the_tasks_are_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "l", *_DD]).tasks == _FIRST_FRAME

    def test_with_the_focus_on_the_task_lists_nothing_is_saved(self) -> None:
        assert _scenario(_DD).saved == ()

    def test_with_the_focus_on_the_task_lists_the_task_lists_are_as_they_were(self) -> None:
        assert _scenario(_DD).tasks == _FIRST_FRAME

    def test_in_a_store_with_no_task_list_nothing_is_saved(self) -> None:
        assert _scenario([*_DD], Store()).saved == ()

    def test_a_d_on_the_detail_arms_nothing_so_the_next_key_acts(self) -> None:
        assert _scenario([*_TO_ALPHA, "l", "d", "h"]).focused == "tasks"


class TestWhileTheTitleIsTyped:
    def test_d_types_its_letter_in_the_row_of_a_new_task(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *_DD]).title == "dd"

    def test_the_task_added_is_titled_with_the_letters_typed(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, "o", *_DD, "enter"]))
        assert [task.title for task in saved.lists[0].tasks][-1] == "dd"

    def test_d_types_its_letter_in_the_row_of_an_edit(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *_DD]).title == "Alphadd"

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *_DD]).tasks == _FIRST_FRAME

    def test_nothing_is_saved_while_it_is_open(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *_DD]).saved == ()


class TestASaveThatFails:
    def test_the_tasks_are_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, *_DD], save=_failing_save).tasks == _FIRST_FRAME

    @_NOT_BOUND
    def test_the_line_says_the_change_could_not_be_saved(self) -> None:
        line = _scenario([*_TO_ALPHA, *_DD], save=_failing_save).line
        assert line == unsaved_line(OSError("disk full"))

    def test_the_selected_task_stays_selected(self) -> None:
        assert _marked(_scenario([*_TO_ALPHA, *_DD], save=_failing_save)) == "Alpha"

    @_NOT_BOUND
    def test_the_next_dd_tries_again(self) -> None:
        keys = [*_TO_ALPHA, *_DD, "j", *_DD]
        assert _scenario(keys, save=_failing_save).line == unsaved_line(OSError("disk full"))


@_NOT_BOUND
class TestTheRemovalHoldsAfterANewRun:
    def test_a_new_run_shows_the_tasks_without_it(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        assert _scenario(_TO_ALPHA, kept).tasks == "> [ ] Bravo"

    def test_the_text_of_the_store_holds_no_task_of_it(self) -> None:
        text = store_to_text(_last_saved(_scenario([*_TO_ALPHA, *_DD])))
        assert [task["id"] for task in json.loads(text)["lists"][0]["tasks"]] == ["b"]

    def test_the_text_of_the_store_keeps_the_base_whole(self) -> None:
        text = store_to_text(_last_saved(_scenario([*_TO_ALPHA, *_DD])))
        assert len(json.loads(text)["lists"][0]["base"]) == len(_TASKS)


@_NOT_BOUND
class TestTheGuardOfThePull:
    def test_a_task_with_its_subtasks_counts_one_each_the_hidden_one_too(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_ALPHA, *_DD]))) == 4

    def test_a_subtask_counts_one(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_ALPHA_ONE, *_DD]))) == 1

    def test_the_pull_is_refused_with_that_count(self) -> None:
        refusal = pull_refusal(_last_saved(_scenario([*_TO_ALPHA, *_DD])), force=False)
        assert (refusal or "").startswith("Nothing pulled: 4 changes made on this machine")

    def test_two_deletions_count_the_sum(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_ALPHA, *_DD, *_DD]))) == 5

    def test_the_count_holds_in_a_new_run(self) -> None:
        assert local_change_count(_kept(_scenario([*_TO_ALPHA, *_DD]))) == 4

    def test_a_task_added_here_and_then_deleted_counts_none(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", *_DD]
        assert local_change_count(_last_saved(_scenario(keys))) == 0

    def test_the_task_added_here_is_gone_from_the_store_after_it(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", *_DD]
        assert "n1" not in _ids(_last_saved(_scenario(keys)))

    def test_a_pull_that_goes_on_brings_the_task_back(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        pulled = pulled_store(kept, _STORE)
        assert len(_ids(pulled)) - len(_ids(kept)) == len(_TASKS) - 1

    def test_after_the_pull_that_goes_on_the_count_is_none(self) -> None:
        kept = _kept(_scenario([*_TO_ALPHA, *_DD]))
        assert local_change_count(kept) - local_change_count(pulled_store(kept, _STORE)) == 4
