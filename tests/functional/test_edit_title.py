"""The criterion of S-0024: i edits the title of the selected task or task list on the bottom row.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept, as its text reads
back; never main(). The data is invented. The first task list holds two tasks, the second of them
with a subtask, and has a base, as a store a pull left; the second holds none. The bottom row is
the Input with the id `title`.
"""

import asyncio
import json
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

_UNTIL_S0024 = pytest.mark.xfail(
    strict=True, reason="S-0024: i edits the title of the selected task or task list"
)


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("b1", "Bravo sub", "10", "b"))
_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)
_FIRST_FRAME = "> [ ] Alpha\n  [ ] Bravo\n    [ ] Bravo sub"
_SYNC_LINE = "Local only: no sync is set up."
_TO_ALPHA = ["l"]
_TO_BRAVO_SUB = ["l", "j", "j"]
_TO_CLEARED = ["j", "l"]
_ERASE_ALPHA = ["backspace"] * 5


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the edges, the bottom row (None when not shown)."""

    lists: str
    tasks: str
    detail: str
    top: str
    bottom: str
    line: str
    title: str | None
    cursor: int | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved.

    The ids of the tasks added are n1, n2 and so on.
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
            frame = app.query_one("#frame")
            return _Seen(
                _text(app, "lists"),
                _text(app, "tasks"),
                _text(app, "detail"),
                str(frame.border_title or ""),
                str(frame.border_subtitle or ""),
                _text(app, "sync"),
                rows[0].value if rows else None,
                rows[0].cursor_position if rows else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _edited(keys: Sequence[str], erase: int, title: str, enter: str = "enter") -> _Seen:
    """The keys, then i, `erase` backspaces, the title typed and Enter, or the key given."""
    return _scenario([*keys, "i", *["backspace"] * erase, *_typed(title), enter])


def _renamed_alpha(title: str = "Zed") -> _Seen:
    """Alpha made `title` with i."""
    return _edited(_TO_ALPHA, 5, title)


def _last_saved(seen: _Seen) -> Store:
    """The last store saved, the empty store when none was."""
    return seen.saved[-1] if seen.saved else Store()


def _titles(store: Store, index: int = 0) -> list[str]:
    """The titles of the tasks of the task list at `index`, none where there is no such list."""
    return [task.title for task in store.lists[index].tasks] if index < len(store.lists) else []


def _kept(seen: _Seen, store: Store = _STORE) -> Store:
    """The store the scenario left saved, as the file holds it and reads back."""
    return store_from_text(store_to_text((store, *seen.saved)[-1]))


class TestIOnATask:
    @_UNTIL_S0024
    def test_the_row_holds_the_title_of_the_selected_task(self) -> None:
        assert _scenario([*_TO_ALPHA, "i"]).title == "Alpha"

    @_UNTIL_S0024
    def test_the_cursor_stands_at_the_end_of_the_title(self) -> None:
        assert _scenario([*_TO_ALPHA, "i"]).cursor == 5

    @_UNTIL_S0024
    def test_the_row_holds_the_title_of_a_subtask(self) -> None:
        assert _scenario([*_TO_BRAVO_SUB, "i"]).title == "Bravo sub"

    @_UNTIL_S0024
    def test_a_letter_typed_goes_after_the_title(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "!"]).title == "Alpha!"

    def test_opening_the_row_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "i"]).saved == ()

    @_UNTIL_S0024
    def test_enter_shows_the_new_title_in_the_tasks(self) -> None:
        assert _renamed_alpha().tasks == "> [ ] Zed\n  [ ] Bravo\n    [ ] Bravo sub"

    @_UNTIL_S0024
    def test_enter_shows_the_new_title_in_the_detail(self) -> None:
        assert _renamed_alpha().detail.startswith("Title: Zed")

    @_UNTIL_S0024
    def test_enter_shows_the_new_title_on_the_bottom_edge(self) -> None:
        assert _renamed_alpha().bottom == "Zed"

    def test_enter_closes_the_row(self) -> None:
        assert _renamed_alpha().title is None

    @_UNTIL_S0024
    def test_enter_saves_one_store(self) -> None:
        assert len(_renamed_alpha().saved) == 1

    @_UNTIL_S0024
    def test_the_saved_store_holds_the_new_title(self) -> None:
        assert _titles(_last_saved(_renamed_alpha())) == ["Zed", "Bravo", "Bravo sub"]

    @_UNTIL_S0024
    def test_the_title_is_saved_without_the_spaces_around_it(self) -> None:
        assert _titles(_last_saved(_renamed_alpha("  Zed ")))[0] == "Zed"

    @_UNTIL_S0024
    def test_the_task_stays_selected(self) -> None:
        marked = [row for row in _renamed_alpha().tasks.splitlines() if row[0] == ">"]
        assert marked == ["> [ ] Zed"]

    @_UNTIL_S0024
    def test_a_subtask_is_renamed(self) -> None:
        saved = _last_saved(_edited(_TO_BRAVO_SUB, 3, "Zed"))
        assert _titles(saved) == ["Alpha", "Bravo", "Bravo Zed"]

    @_UNTIL_S0024
    def test_only_the_title_of_the_task_changes(self) -> None:
        saved = _last_saved(_renamed_alpha())
        assert [task for task in saved.lists[0].tasks if task.title != "Zed"] == list(_TASKS[1:])

    @_UNTIL_S0024
    def test_the_task_list_is_as_it_was(self) -> None:
        assert _last_saved(_renamed_alpha()).lists[0].task_list == _STORE.lists[0].task_list

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _renamed_alpha().line == _SYNC_LINE


class TestTheTitleHoldsAfterANewRun:
    @_UNTIL_S0024
    def test_a_new_run_shows_it_in_the_tasks(self) -> None:
        kept = _kept(_renamed_alpha())
        assert _scenario(_TO_ALPHA, kept).tasks.splitlines()[0] == "> [ ] Zed"

    @_UNTIL_S0024
    def test_the_text_of_the_store_holds_it(self) -> None:
        text = store_to_text(_last_saved(_renamed_alpha()))
        assert json.loads(text)["lists"][0]["tasks"][0]["title"] == "Zed"

    @_UNTIL_S0024
    def test_a_task_list_renamed_shows_it_in_a_new_run(self) -> None:
        kept = _kept(_edited([], 7, "Chores"))
        assert _scenario([], kept).top == "Chores"


class TestTheGuardOfThePull:
    @_UNTIL_S0024
    def test_one_edit_is_one_change(self) -> None:
        assert local_change_count(_last_saved(_renamed_alpha())) == 1

    @_UNTIL_S0024
    def test_the_pull_is_refused_with_that_change(self) -> None:
        refusal = pull_refusal(_last_saved(_renamed_alpha()), force=False)
        assert (refusal or "").startswith("Nothing pulled: 1 change made on this machine")

    @_UNTIL_S0024
    def test_two_edits_are_two_changes(self) -> None:
        keys = [*_TO_ALPHA, "i", "!", "enter", "j", "i", "!", "enter"]
        assert local_change_count(_last_saved(_scenario(keys))) == 2

    @_UNTIL_S0024
    def test_a_title_edited_back_counts_none(self) -> None:
        seen = _scenario([*_TO_ALPHA, "i", "!", "enter", "i", "backspace", "enter"])
        assert (len(seen.saved), local_change_count(_last_saved(seen))) == (2, 0)

    @_UNTIL_S0024
    def test_a_title_edited_twice_is_one_change(self) -> None:
        keys = [*_TO_ALPHA, "i", "!", "enter", "i", "!", "enter"]
        assert local_change_count(_last_saved(_scenario(keys))) == 1

    @_UNTIL_S0024
    def test_the_count_holds_in_a_new_run(self) -> None:
        assert local_change_count(_kept(_renamed_alpha())) == 1

    def test_a_task_added_here_counts_one_however_it_is_edited(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter", "i", "!", "enter", "i", "!", "enter"]
        assert local_change_count(_last_saved(_scenario(keys))) == 1

    @_UNTIL_S0024
    def test_a_store_written_before_the_title_was_kept_counts_the_edit(self) -> None:
        document = json.loads(store_to_text(_STORE))
        for entry in document["lists"][0]["base"]:
            entry.pop("title", None)
        document["lists"][0].pop("base_title", None)
        old = store_from_text(json.dumps(document))
        assert local_change_count(_last_saved(_scenario([*_TO_ALPHA, "i", "!", "enter"], old))) == 1


class TestIOnATaskList:
    @_UNTIL_S0024
    def test_the_row_holds_the_title_of_the_selected_task_list(self) -> None:
        assert _scenario(["i"]).title == "Errands"

    @_UNTIL_S0024
    def test_the_cursor_stands_at_the_end_of_the_title(self) -> None:
        assert _scenario(["i"]).cursor == 7

    @_UNTIL_S0024
    def test_the_row_holds_the_title_of_the_second_task_list(self) -> None:
        assert _scenario(["j", "i"]).title == "Cleared"

    @_UNTIL_S0024
    def test_enter_shows_the_new_title_in_the_task_lists(self) -> None:
        assert _edited([], 7, "Chores").lists == "> Chores\n  Cleared"

    @_UNTIL_S0024
    def test_enter_shows_the_new_title_on_the_top_edge(self) -> None:
        assert _edited([], 7, "Chores").top == "Chores"

    def test_enter_closes_the_row(self) -> None:
        assert _edited([], 7, "Chores").title is None

    @_UNTIL_S0024
    def test_the_saved_store_holds_the_new_title(self) -> None:
        saved = _last_saved(_edited([], 7, "Chores"))
        assert [stored.task_list.title for stored in saved.lists] == ["Chores", "Cleared"]

    @_UNTIL_S0024
    def test_one_store_is_saved(self) -> None:
        assert len(_edited([], 7, "Chores").saved) == 1

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _edited([], 7, "Chores").tasks == _FIRST_FRAME

    @_UNTIL_S0024
    def test_the_task_list_stays_selected(self) -> None:
        assert _edited(["j"], 7, "Chores").lists == "  Errands\n> Chores"

    @_UNTIL_S0024
    def test_a_rename_is_one_change(self) -> None:
        assert local_change_count(_last_saved(_edited([], 7, "Chores"))) == 1

    @_UNTIL_S0024
    def test_a_rename_edited_back_counts_none(self) -> None:
        seen = _scenario(["i", "!", "enter", "i", "backspace", "enter"])
        assert (len(seen.saved), local_change_count(_last_saved(seen))) == (2, 0)

    @_UNTIL_S0024
    def test_the_count_holds_in_a_new_run(self) -> None:
        assert local_change_count(_kept(_edited([], 7, "Chores"))) == 1

    @_UNTIL_S0024
    def test_the_pull_is_refused_with_that_change(self) -> None:
        refusal = pull_refusal(_last_saved(_edited([], 7, "Chores")), force=False)
        assert (refusal or "").startswith("Nothing pulled: 1 change made on this machine")


class TestEscInPlaceOfEnter:
    def test_on_a_task_it_saves_nothing(self) -> None:
        assert _edited(_TO_ALPHA, 5, "Zed", "escape").saved == ()

    def test_on_a_task_the_tasks_are_as_they_were(self) -> None:
        assert _edited(_TO_ALPHA, 5, "Zed", "escape").tasks == _FIRST_FRAME

    def test_on_a_task_the_bottom_row_is_gone(self) -> None:
        assert _edited(_TO_ALPHA, 5, "Zed", "escape").title is None

    def test_on_a_task_list_it_saves_nothing(self) -> None:
        assert _edited([], 7, "Chores", "escape").saved == ()

    def test_on_a_task_list_the_task_lists_are_as_they_were(self) -> None:
        assert _edited([], 7, "Chores", "escape").lists == "> Errands\n  Cleared"

    @_UNTIL_S0024
    def test_the_next_row_holds_the_title_again(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "!", "escape", "i"]).title == "Alpha"


class TestEnterOnATitleThatIsEmptyOrOnlySpaces:
    def test_an_emptied_task_title_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *_ERASE_ALPHA, "enter"]).saved == ()

    def test_an_emptied_task_title_leaves_the_tasks_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *_ERASE_ALPHA, "enter"]).tasks == _FIRST_FRAME

    def test_spaces_in_place_of_a_task_title_save_nothing(self) -> None:
        assert _edited(_TO_ALPHA, 5, "  ").saved == ()

    def test_spaces_in_place_of_a_task_title_leave_the_tasks_as_they_were(self) -> None:
        assert _edited(_TO_ALPHA, 5, "  ").tasks == _FIRST_FRAME

    def test_the_row_of_a_task_is_gone(self) -> None:
        assert _edited(_TO_ALPHA, 5, "  ").title is None

    def test_an_emptied_task_list_title_saves_nothing(self) -> None:
        assert _edited([], 7, "").saved == ()

    def test_spaces_in_place_of_a_task_list_title_leave_the_task_lists_as_they_were(self) -> None:
        assert _edited([], 7, "   ").lists == "> Errands\n  Cleared"

    def test_the_row_of_a_task_list_is_gone(self) -> None:
        assert _edited([], 7, "").title is None


class TestEnterOnTheTitleAsItWas:
    def test_on_a_task_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "enter"]).saved == ()

    def test_on_a_task_the_row_is_gone(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "enter"]).title is None

    def test_on_a_task_list_nothing_is_saved(self) -> None:
        assert _scenario(["i", "enter"]).saved == ()

    def test_a_letter_typed_and_taken_back_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", "!", "backspace", "enter"]).saved == ()

    def test_a_title_with_spaces_around_it_as_it_stands_saves_nothing(self) -> None:
        tasks = (_task("a", " Alpha ", "10"),)
        store = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
        assert _scenario([*_TO_ALPHA, "i", "enter"], store).saved == ()


class TestWhileTheTitleIsTyped:
    _KEYS = "jkhlxqJKoOi"

    @_UNTIL_S0024
    def test_the_row_holds_the_title_and_the_letters_typed(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *self._KEYS]).title == "Alpha" + self._KEYS

    @_UNTIL_S0024
    def test_the_tasks_are_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *self._KEYS]).tasks == _FIRST_FRAME

    @_UNTIL_S0024
    def test_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_ALPHA, "i", *self._KEYS]).saved == ()

    @_UNTIL_S0024
    def test_the_letters_typed_are_the_title_saved(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, "i", *self._KEYS, "enter"]))
        assert _titles(saved)[0] == "Alpha" + self._KEYS

    @_UNTIL_S0024
    def test_q_does_not_leave_the_view(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, "i", "q", "enter"]))
        assert _titles(saved)[0] == "Alphaq"

    @_UNTIL_S0024
    def test_the_letters_typed_on_a_task_list_stay_in_the_row(self) -> None:
        assert _scenario(["i", *self._KEYS]).title == "Errands" + self._KEYS

    def test_the_task_lists_are_as_they_were(self) -> None:
        assert _scenario(["i", *self._KEYS]).lists == "> Errands\n  Cleared"


class TestIWithTheFocusNotOnATitle:
    def test_on_the_detail_the_row_does_not_open(self) -> None:
        assert _scenario(["l", "l", "i"]).title is None

    def test_on_the_detail_nothing_is_saved(self) -> None:
        assert _scenario(["l", "l", "i", "!", "enter"]).saved == ()

    def test_on_a_task_list_with_no_task_the_row_does_not_open(self) -> None:
        assert _scenario([*_TO_CLEARED, "i"]).title is None

    def test_on_a_task_list_with_no_task_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_CLEARED, "i", "!", "enter"]).saved == ()

    def test_in_a_store_with_no_task_list_the_row_does_not_open(self) -> None:
        assert _scenario(["i"], Store()).title is None

    def test_o_still_adds_a_task(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("New"), "enter"]
        assert _titles(_last_saved(_scenario(keys))) == ["Alpha", "Bravo", "Bravo sub", "New"]
