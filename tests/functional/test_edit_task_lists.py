"""The criterion of S-0029: o and O add a task list, dd deletes one, each saved at once.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept, as its text reads
back; never main(). The data is invented. The first store holds Errands with Alpha and Bravo, and
Cleared with no task, and has a base, as a store a pull left; the second holds Cleared alone; the
third holds no task list. The bottom row is the Input with the id `title` and the question of a
deletion is the Static with the id `ask`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import count

import pytest
from textual.widgets import Input, Static

from punchlist.pull import pull_refusal
from punchlist.store import (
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
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(strict=True, reason="S-0029: o, O and dd change no task list yet")


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_READ = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""), (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"))
        ),
        StoredList(TaskList("l2", "Cleared", ""), ()),
    )
)
_STORE = pulled_store(Store(), _READ)
_ONE = pulled_store(Store(), Store((_READ.lists[1],)))
_SYNC_LINE = "Local only: no sync is set up."
_ASK = "Delete this task list with its 2 tasks? y deletes, any other key keeps"
_TO_CLEARED = ["j"]
_DD = ["d", "d"]
_U = ["u"]


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


def _o(title: str) -> list[str]:
    """o, the title typed and Enter."""
    return ["o", *_typed(title), "enter"]


def _upper_o(title: str) -> list[str]:
    """O, the title typed and Enter."""
    return ["O", *_typed(title), "enter"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the top edge, the line under them, the focused column,
    the bottom row, the question and the saves."""

    lists: str
    tasks: str
    top: str
    line: str
    focused: str
    title: str | None
    ask: str | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved.

    The ids of the task lists and tasks added are n1, n2 and so on.
    """
    saved: list[Store] = []
    numbers = count(1)

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append, lambda: f"n{next(numbers)}")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows = [row for row in app.query("#title").results(Input) if row.display]
            asks = [row for row in app.query("#ask").results(Static) if row.display]
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                _text(app, "lists"),
                _text(app, "tasks"),
                str(app.query_one("#frame").border_title or ""),
                _text(app, "sync"),
                focused[0],
                rows[0].value if rows else None,
                str(asks[0].render()) if asks else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _last_saved(seen: _Seen) -> Store:
    """The last store saved; a scenario that saved nothing has none, which is no store to read."""
    return seen.saved[-1]


def _kept(seen: _Seen) -> Store:
    """The store the scenario left saved, as the file holds it and reads back."""
    return store_from_text(store_to_text(_last_saved(seen)))


def _titles(store: Store) -> list[str]:
    """The titles of the task lists, in the order of the store."""
    return [stored.task_list.title for stored in store.lists]


class TestOAddsATaskListBelow:
    @_NOT_YET
    def test_the_row_opens_for_the_title(self) -> None:
        assert _scenario(["o", *_typed("Fresh")]).title == "Fresh"

    @_NOT_YET
    def test_the_task_list_stands_below_the_selected_one_and_is_selected(self) -> None:
        assert _scenario(_o("Fresh")).lists == "  Errands\n> Fresh\n  Cleared"

    @_NOT_YET
    def test_it_holds_no_task(self) -> None:
        assert _scenario(_o("Fresh")).tasks == ""

    @_NOT_YET
    def test_the_top_edge_shows_its_title(self) -> None:
        assert _scenario(_o("Fresh")).top == "Fresh"

    @_NOT_YET
    def test_one_store_is_saved(self) -> None:
        assert len(_scenario(_o("Fresh")).saved) == 1

    @_NOT_YET
    def test_the_saved_store_holds_it_in_that_place(self) -> None:
        assert _titles(_last_saved(_scenario(_o("Fresh")))) == ["Errands", "Fresh", "Cleared"]

    @_NOT_YET
    def test_the_saved_task_list_has_the_id_given_and_no_task(self) -> None:
        added = _last_saved(_scenario(_o("Fresh"))).lists[1]
        assert (added.task_list.id, added.tasks) == ("n1", ())

    @_NOT_YET
    def test_the_other_task_lists_are_as_they_were(self) -> None:
        saved = _last_saved(_scenario(_o("Fresh")))
        assert (saved.lists[0], saved.lists[2]) == (_STORE.lists[0], _STORE.lists[1])

    @_NOT_YET
    def test_o_on_the_last_task_list_adds_a_last_one(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, *_o("Fresh")]))
        assert _titles(saved) == ["Errands", "Cleared", "Fresh"]

    @_NOT_YET
    def test_the_title_is_cut_of_its_spaces(self) -> None:
        saved = _last_saved(_scenario(_o("  Fresh  ")))
        assert saved.lists[1].task_list.title == "Fresh"

    @_NOT_YET
    def test_the_focus_stays_on_the_task_lists(self) -> None:
        assert _scenario(_o("Fresh")).focused == "lists"

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _scenario(_o("Fresh")).line == _SYNC_LINE


class TestUpperOAddsATaskListAbove:
    @_NOT_YET
    def test_the_task_list_stands_above_the_selected_one_and_is_selected(self) -> None:
        assert _scenario(_upper_o("Fresh")).lists == "> Fresh\n  Errands\n  Cleared"

    @_NOT_YET
    def test_the_saved_store_holds_it_in_that_place(self) -> None:
        saved = _last_saved(_scenario(_upper_o("Fresh")))
        assert _titles(saved) == ["Fresh", "Errands", "Cleared"]

    @_NOT_YET
    def test_above_the_last_task_list_it_stands_before_it(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, *_upper_o("Fresh")]))
        assert _titles(saved) == ["Errands", "Fresh", "Cleared"]

    @_NOT_YET
    def test_it_holds_no_task(self) -> None:
        assert _scenario(_upper_o("Fresh")).tasks == ""


class TestNothingIsAdded:
    def test_escape_saves_nothing(self) -> None:
        assert _scenario(["o", *_typed("Fresh"), "escape"]).saved == ()

    def test_escape_leaves_the_task_lists(self) -> None:
        assert _scenario(["o", *_typed("Fresh"), "escape"]).lists == "> Errands\n  Cleared"

    def test_escape_closes_the_row(self) -> None:
        assert _scenario(["o", *_typed("Fresh"), "escape"]).title is None

    def test_an_empty_title_saves_nothing(self) -> None:
        assert _scenario(["o", "enter"]).saved == ()

    def test_a_title_of_spaces_saves_nothing(self) -> None:
        assert _scenario(_o("   ")).saved == ()

    def test_a_title_of_spaces_leaves_the_task_lists(self) -> None:
        assert _scenario(_o("   ")).lists == "> Errands\n  Cleared"

    def test_an_empty_title_closes_the_row(self) -> None:
        assert _scenario(["o", "enter"]).title is None

    def test_upper_o_with_escape_saves_nothing(self) -> None:
        assert _scenario(["O", *_typed("Fresh"), "escape"]).saved == ()

    def test_upper_o_with_an_empty_title_saves_nothing(self) -> None:
        assert _scenario(["O", "enter"]).saved == ()


class TestTheRowOfTheTitle:
    @_NOT_YET
    def test_the_keys_of_the_view_type_their_letters_in_it(self) -> None:
        assert _scenario(["o", *_typed("jdxu")]).title == "jdxu"

    @_NOT_YET
    def test_they_move_nothing_and_save_nothing(self) -> None:
        seen = _scenario(["o", *_typed("jdxu")])
        assert (seen.saved, seen.lists) == ((), "> Errands\n  Cleared")

    @_NOT_YET
    def test_the_title_is_cut_to_the_limit_of_a_title(self) -> None:
        saved = _last_saved(_scenario(_o("x" * 1030)))
        assert len(saved.lists[1].task_list.title) == 1024


class TestDDOnATaskListWithNoTask:
    @_NOT_YET
    def test_the_task_list_leaves_the_task_lists(self) -> None:
        assert _scenario([*_TO_CLEARED, *_DD]).lists == "> Errands"

    @_NOT_YET
    def test_it_is_removed_at_once_with_no_question(self) -> None:
        seen = _scenario([*_TO_CLEARED, *_DD])
        assert (len(seen.saved), seen.ask) == (1, None)

    @_NOT_YET
    def test_the_saved_store_holds_the_other_task_list_as_it_was(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, *_DD]))
        assert saved.lists == (_STORE.lists[0],)

    @_NOT_YET
    def test_the_selection_goes_to_the_last_task_list(self) -> None:
        assert _scenario([*_TO_CLEARED, *_DD]).top == "Errands"

    @_NOT_YET
    def test_the_task_list_below_takes_its_row(self) -> None:
        seen = _scenario([*_o("Fresh"), "j", *_DD])
        assert seen.lists == "  Errands\n> Fresh"

    def test_a_single_d_saves_nothing(self) -> None:
        assert _scenario([*_TO_CLEARED, "d"]).saved == ()

    def test_d_then_another_key_saves_nothing(self) -> None:
        assert _scenario([*_TO_CLEARED, "d", "j", "d"]).saved == ()


class TestDDOnATaskListWithTasks:
    @_NOT_YET
    def test_the_bottom_row_asks(self) -> None:
        assert _scenario(_DD).ask == _ASK

    def test_nothing_is_removed_or_saved_yet(self) -> None:
        seen = _scenario(_DD)
        assert (seen.saved, seen.lists) == ((), "> Errands\n  Cleared")

    @_NOT_YET
    def test_y_removes_the_task_list_with_its_tasks(self) -> None:
        saved = _last_saved(_scenario([*_DD, "y"]))
        assert saved.lists == (_STORE.lists[1],)

    @_NOT_YET
    def test_y_saves_once_and_closes_the_question(self) -> None:
        seen = _scenario([*_DD, "y"])
        assert (len(seen.saved), seen.ask) == (1, None)

    @_NOT_YET
    def test_y_selects_the_task_list_that_took_its_row(self) -> None:
        assert _scenario([*_DD, "y"]).lists == "> Cleared"

    def test_n_keeps_it_and_closes_the_question(self) -> None:
        seen = _scenario([*_DD, "n"])
        assert (seen.saved, seen.ask) == ((), None)

    def test_escape_keeps_it(self) -> None:
        seen = _scenario([*_DD, "escape"])
        assert (seen.saved, seen.ask, seen.lists) == ((), None, "> Errands\n  Cleared")

    def test_a_capital_y_keeps_it(self) -> None:
        assert _scenario([*_DD, "Y"]).saved == ()

    def test_a_third_d_keeps_it(self) -> None:
        seen = _scenario([*_DD, "d"])
        assert (seen.saved, seen.ask) == ((), None)

    @_NOT_YET
    def test_the_key_that_keeps_it_does_nothing_else_j_moves_nothing(self) -> None:
        assert _scenario([*_DD, "j"]).lists == "> Errands\n  Cleared"

    @_NOT_YET
    def test_the_key_that_keeps_it_does_nothing_else_l_moves_no_focus(self) -> None:
        assert _scenario([*_DD, "l"]).focused == "lists"

    @_NOT_YET
    def test_it_asks_once_a_y_after_the_answer_removes_nothing_more(self) -> None:
        assert len(_scenario([*_DD, "y", "y"]).saved) == 1

    @_NOT_YET
    def test_after_a_refusal_the_next_dd_asks_again(self) -> None:
        assert _scenario([*_DD, "n", *_DD]).ask == _ASK

    @_NOT_YET
    def test_one_task_is_asked_for_in_the_singular(self) -> None:
        store = pulled_store(
            Store(), Store((StoredList(TaskList("l1", "One", ""), (_task("a", "Alpha", "10"),)),))
        )
        assert _scenario(_DD, store).ask == (
            "Delete this task list with its 1 task? y deletes, any other key keeps"
        )

    @_NOT_YET
    def test_a_task_list_with_hidden_tasks_alone_asks_too(self) -> None:
        hidden = Task("h", "H", "", TaskStatus.COMPLETED, None, None, "", None, "10", True, ())
        store = Store((StoredList(TaskList("l1", "One", ""), (hidden,)),))
        assert _scenario(_DD, store).ask == (
            "Delete this task list with its 1 task? y deletes, any other key keeps"
        )

    def test_with_the_focus_on_the_tasks_dd_deletes_the_task_with_no_question(self) -> None:
        seen = _scenario(["l", *_DD])
        assert (seen.tasks, seen.ask, len(seen.saved)) == ("> [ ] Bravo", None, 1)


class TestTheLastTaskListIsRemoved:
    @_NOT_YET
    def test_the_task_lists_are_empty(self) -> None:
        assert _scenario(_DD, _ONE).lists == ""

    @_NOT_YET
    def test_the_store_saved_holds_no_task_list(self) -> None:
        assert _last_saved(_scenario(_DD, _ONE)).lists == ()

    @_NOT_YET
    def test_the_tasks_the_top_edge_and_the_bottom_edge_are_bare(self) -> None:
        seen = _scenario(_DD, _ONE)
        assert (seen.tasks, seen.top) == ("", "")

    @_NOT_YET
    def test_o_adds_a_first_task_list(self) -> None:
        assert _scenario([*_DD, *_o("Fresh")], _ONE).lists == "> Fresh"

    @_NOT_YET
    def test_upper_o_adds_a_first_task_list(self) -> None:
        assert _scenario([*_DD, *_upper_o("Fresh")], _ONE).lists == "> Fresh"

    @_NOT_YET
    def test_o_in_a_store_with_no_task_list_adds_one(self) -> None:
        assert _titles(_last_saved(_scenario(_o("Fresh"), Store()))) == ["Fresh"]

    def test_dd_j_k_l_x_i_change_nothing_where_there_is_none(self) -> None:
        keys = [*_DD, "j", "k", "l", "x", "i", "d", "d"]
        assert len(_scenario(keys, Store()).saved) == 0

    def test_l_moves_no_focus_where_there_is_none(self) -> None:
        assert _scenario(["l"], Store()).focused == "lists"


class TestTheChangeHolds:
    @_NOT_YET
    def test_a_new_run_shows_the_task_list_added(self) -> None:
        kept = _kept(_scenario(_o("Fresh")))
        assert _scenario([], kept).lists == "> Errands\n  Fresh\n  Cleared"

    @_NOT_YET
    def test_a_new_run_shows_the_task_list_added_above(self) -> None:
        kept = _kept(_scenario(_upper_o("Fresh")))
        assert _scenario([], kept).lists == "> Fresh\n  Errands\n  Cleared"

    @_NOT_YET
    def test_a_new_run_shows_the_task_list_removed_with_no_task(self) -> None:
        kept = _kept(_scenario([*_TO_CLEARED, *_DD]))
        assert _scenario([], kept).lists == "> Errands"

    @_NOT_YET
    def test_a_new_run_shows_the_task_list_removed_with_its_tasks(self) -> None:
        kept = _kept(_scenario([*_DD, "y"]))
        assert _scenario([], kept).lists == "> Cleared"

    @_NOT_YET
    def test_a_new_run_shows_no_task_list_after_the_last_is_removed(self) -> None:
        kept = _kept(_scenario(_DD, _ONE))
        assert _scenario([], kept).lists == ""

    @_NOT_YET
    def test_the_text_of_the_store_reads_back_as_it_was_saved(self) -> None:
        saved = _last_saved(_scenario([*_DD, "y"]))
        assert store_from_text(store_to_text(saved)) == saved

    @_NOT_YET
    def test_the_text_of_a_store_with_a_task_list_added_reads_back_as_it_was_saved(self) -> None:
        saved = _last_saved(_scenario(_o("Fresh")))
        assert store_from_text(store_to_text(saved)) == saved


class TestUTakesTheChangeBack:
    @_NOT_YET
    def test_u_after_o_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_o("Fresh"), *_U])) == _STORE

    @_NOT_YET
    def test_u_after_upper_o_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_upper_o("Fresh"), *_U])) == _STORE

    @_NOT_YET
    def test_u_after_dd_on_a_task_list_with_no_task_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_TO_CLEARED, *_DD, *_U])) == _STORE

    @_NOT_YET
    def test_u_after_dd_and_y_saves_the_store_as_it_was_with_its_tasks(self) -> None:
        assert _last_saved(_scenario([*_DD, "y", *_U])) == _STORE

    @_NOT_YET
    def test_u_after_the_last_task_list_is_removed_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_DD, *_U], _ONE)) == _ONE

    @_NOT_YET
    def test_the_change_and_its_undo_are_two_saves(self) -> None:
        assert len(_scenario([*_o("Fresh"), *_U]).saved) == 2

    def test_u_after_a_refusal_saves_nothing(self) -> None:
        assert _scenario([*_DD, "n", *_U]).saved == ()


class TestTheGuardOfThePull:
    @_NOT_YET
    def test_a_task_list_added_counts_one_change(self) -> None:
        assert local_change_count(_last_saved(_scenario(_o("Fresh")))) == 1

    @_NOT_YET
    def test_a_task_list_removed_with_no_task_counts_one_change(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_CLEARED, *_DD]))) == 1

    @_NOT_YET
    def test_a_task_list_removed_with_two_tasks_counts_one_for_it_and_one_for_each_task(
        self,
    ) -> None:
        assert local_change_count(_last_saved(_scenario([*_DD, "y"]))) == 3

    @_NOT_YET
    def test_a_task_list_added_and_then_removed_counts_none(self) -> None:
        saved = _last_saved(_scenario([*_o("Fresh"), *_DD]))
        assert local_change_count(saved) == 0

    @_NOT_YET
    def test_a_task_added_to_a_task_list_added_counts_one_more(self) -> None:
        keys = [*_o("Fresh"), "l", *_o("New")]
        assert local_change_count(_last_saved(_scenario(keys))) == 2

    @_NOT_YET
    def test_the_pull_is_refused_while_a_task_list_added_stands(self) -> None:
        saved = _last_saved(_scenario(_o("Fresh")))
        assert (pull_refusal(saved, force=False) or "").startswith(
            "Nothing pulled: 1 change made on this machine"
        )

    @_NOT_YET
    def test_the_pull_is_refused_while_a_task_list_removed_stands(self) -> None:
        saved = _last_saved(_scenario([*_DD, "y"]))
        assert (pull_refusal(saved, force=False) or "").startswith(
            "Nothing pulled: 3 changes made on this machine"
        )

    @_NOT_YET
    def test_the_pull_is_not_refused_after_the_undo(self) -> None:
        saved = _last_saved(_scenario([*_DD, "y", *_U]))
        assert pull_refusal(saved, force=False) is None

    @_NOT_YET
    def test_the_count_holds_in_a_new_run(self) -> None:
        assert local_change_count(_kept(_scenario([*_DD, "y"]))) == 3

    @_NOT_YET
    def test_a_pull_that_goes_on_brings_the_task_list_removed_back(self) -> None:
        kept = _kept(_scenario([*_DD, "y"]))
        assert _titles(pulled_store(kept, _READ)) == ["Errands", "Cleared"]

    @_NOT_YET
    def test_a_pull_that_goes_on_drops_the_task_list_added(self) -> None:
        kept = _kept(_scenario(_o("Fresh")))
        assert _titles(pulled_store(kept, _READ)) == ["Errands", "Cleared"]

    @_NOT_YET
    def test_after_the_pull_that_goes_on_the_count_is_none(self) -> None:
        kept = _kept(_scenario([*_DD, "y"]))
        assert local_change_count(pulled_store(kept, _READ)) == 0


class TestTasksKeepWorking:
    def test_o_on_the_tasks_adds_a_task_as_before(self) -> None:
        seen = _scenario(["l", *_o("New")])
        assert seen.tasks == "  [ ] Alpha\n> [ ] New\n  [ ] Bravo"

    def test_o_on_the_tasks_adds_no_task_list(self) -> None:
        saved = _last_saved(_scenario(["l", *_o("New")]))
        assert _titles(saved) == ["Errands", "Cleared"]

    def test_upper_o_on_the_tasks_adds_a_task_as_before(self) -> None:
        assert _scenario(["l", *_upper_o("New")]).tasks == "> [ ] New\n  [ ] Alpha\n  [ ] Bravo"

    def test_dd_on_the_tasks_deletes_a_task_as_before(self) -> None:
        saved = _last_saved(_scenario(["l", *_DD]))
        assert [task.id for task in saved.lists[0].tasks] == ["b"]

    def test_dd_on_the_detail_deletes_nothing(self) -> None:
        assert _scenario(["l", "l", *_DD]).saved == ()
