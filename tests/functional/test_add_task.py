"""The criterion of S-0023: o and O add a task below or above the selected one, its title typed.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept; never main(). The
data is invented. The first task list holds two tasks, the second of them with a subtask, and has
a base, as a store a pull left; the second holds none. The bottom row is the Input with the id
`title`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Input, Static

from punchlist.store import Store, StoredList, local_change_count
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_UNTIL_S0023 = pytest.mark.xfail(
    strict=True, reason="S-0023: o and O add a task below or above the selected one"
)


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("b1", "Bravo sub", "10", "b"))
_STORE = Store(
    (
        StoredList(TaskList("l1", "Errands", ""), _TASKS, based_tasks(_TASKS)),
        StoredList(TaskList("l2", "Cleared", ""), ()),
    )
)
_FIRST_FRAME = "> [ ] Alpha\n  [ ] Bravo\n    [ ] Bravo sub"
_SYNC_LINE = "Local only: no sync is set up."
_TO_ALPHA = ["l"]
_TO_BRAVO = ["l", "j"]
_TO_BRAVO_SUB = ["l", "j", "j"]
_TO_CLEARED = ["j", "l"]


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the bottom row (None when not shown), the saves."""

    tasks: str
    detail: str
    line: str
    title: str | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows = [row for row in app.query("#title").results(Input) if row.display]
            return _Seen(
                _text(app, "tasks"),
                _text(app, "detail"),
                _text(app, "sync"),
                rows[0].value if rows else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _added(keys: Sequence[str], title: str = "New", enter: str = "enter") -> _Seen:
    """The keys, then the title typed and Enter, or the key `enter` given."""
    return _scenario([*keys, *_typed(title), enter])


def _below(keys: Sequence[str], title: str = "New") -> _Seen:
    """The keys, then o, the title typed and Enter."""
    return _added([*keys, "o"], title)


def _tasks(store: Store, index: int = 0) -> tuple[Task, ...]:
    """The tasks of the task list at `index`, none where the store holds no such list."""
    return store.lists[index].tasks if index < len(store.lists) else ()


def _last_saved(seen: _Seen) -> Store:
    """The last store saved, the empty store when none was."""
    return seen.saved[-1] if seen.saved else Store()


# What stands for a new task that was not saved: it differs from an open top-level task everywhere.
_NONE = Task(
    "none", "no new task", "", TaskStatus.COMPLETED, None, "done", "", "none", "", True, ()
)


def _new_task(store: Store) -> Task:
    """The one task of the first task list that the invented store did not hold, else a stand-in."""
    known = {task.id for task in _TASKS}
    added = [task for task in _tasks(store) if task.id not in known]
    return added[0] if len(added) == 1 else _NONE


def _kept(seen: _Seen, store: Store = _STORE) -> Store:
    """The store the scenario left saved, as the file holds it."""
    return (store, *seen.saved)[-1]


class TestOAddsATaskBelow:
    @_UNTIL_S0023
    def test_its_row_stands_below_the_selected_task(self) -> None:
        assert _below(_TO_ALPHA).tasks.splitlines()[:2] == ["  [ ] Alpha", "> [ ] New"]

    @_UNTIL_S0023
    def test_the_new_task_is_the_selected_one(self) -> None:
        marked = [row for row in _below(_TO_ALPHA).tasks.splitlines() if row[0] == ">"]
        assert marked == ["> [ ] New"]

    @_UNTIL_S0023
    def test_the_detail_is_that_of_the_new_task(self) -> None:
        assert _below(_TO_ALPHA).detail.startswith("Title: New")

    @_UNTIL_S0023
    def test_the_detail_gives_its_status_as_open(self) -> None:
        assert _below(_TO_ALPHA).detail.splitlines()[:2] == ["Title: New", "Status: open"]

    @_UNTIL_S0023
    def test_the_other_rows_are_as_they_were(self) -> None:
        assert _below(_TO_ALPHA).tasks.splitlines()[2:] == ["  [ ] Bravo", "    [ ] Bravo sub"]

    @_UNTIL_S0023
    def test_on_a_task_with_a_subtask_it_stands_after_the_subtree(self) -> None:
        assert _below(_TO_BRAVO).tasks.splitlines() == [
            "  [ ] Alpha",
            "  [ ] Bravo",
            "    [ ] Bravo sub",
            "> [ ] New",
        ]

    @_UNTIL_S0023
    def test_on_a_subtask_it_is_a_sibling_subtask(self) -> None:
        assert _below(_TO_BRAVO_SUB).tasks.splitlines()[-2:] == [
            "    [ ] Bravo sub",
            ">   [ ] New",
        ]

    @_UNTIL_S0023
    def test_the_saved_task_has_the_typed_title(self) -> None:
        assert _new_task(_last_saved(_below(_TO_ALPHA))).title == "New"

    @_UNTIL_S0023
    def test_the_saved_task_is_open_with_no_completed_time(self) -> None:
        added = _new_task(_last_saved(_below(_TO_ALPHA)))
        assert (added.status, added.completed) == (TaskStatus.NEEDS_ACTION, None)

    @_UNTIL_S0023
    def test_the_saved_task_has_the_parent_of_the_selected_one(self) -> None:
        assert _new_task(_last_saved(_below(_TO_BRAVO_SUB))).parent == "b"

    @_UNTIL_S0023
    def test_the_saved_task_of_a_top_level_task_has_no_parent(self) -> None:
        assert _new_task(_last_saved(_below(_TO_BRAVO))).parent is None

    @_UNTIL_S0023
    def test_the_title_is_saved_without_the_spaces_around_it(self) -> None:
        assert _new_task(_last_saved(_below(_TO_ALPHA, "  New one "))).title == "New one"

    @_UNTIL_S0023
    def test_no_other_task_changes(self) -> None:
        saved = _last_saved(_below(_TO_ALPHA))
        assert [task for task in _tasks(saved) if task in _TASKS] == list(_TASKS)


class TestOAddsATaskAbove:
    @_UNTIL_S0023
    def test_on_the_first_task_it_stands_first(self) -> None:
        seen = _scenario([*_TO_ALPHA, "O", *_typed("New"), "enter"])
        assert seen.tasks.splitlines()[:2] == ["> [ ] New", "  [ ] Alpha"]

    @_UNTIL_S0023
    def test_on_the_second_task_it_stands_between(self) -> None:
        seen = _scenario([*_TO_BRAVO, "O", *_typed("New"), "enter"])
        assert seen.tasks.splitlines()[:3] == ["  [ ] Alpha", "> [ ] New", "  [ ] Bravo"]

    @_UNTIL_S0023
    def test_on_a_subtask_it_is_a_sibling_subtask_above_it(self) -> None:
        seen = _scenario([*_TO_BRAVO_SUB, "O", *_typed("New"), "enter"])
        assert seen.tasks.splitlines()[-2:] == [">   [ ] New", "    [ ] Bravo sub"]

    @_UNTIL_S0023
    def test_the_new_task_is_the_selected_one(self) -> None:
        seen = _scenario([*_TO_BRAVO, "O", *_typed("New"), "enter"])
        assert [row for row in seen.tasks.splitlines() if row[0] == ">"] == ["> [ ] New"]

    @_UNTIL_S0023
    def test_the_saved_task_has_the_typed_title(self) -> None:
        seen = _scenario([*_TO_BRAVO, "O", *_typed("New"), "enter"])
        assert _new_task(_last_saved(seen)).title == "New"

    @_UNTIL_S0023
    def test_no_other_task_changes(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, "O", *_typed("New"), "enter"]))
        assert [task for task in _tasks(saved) if task in _TASKS] == list(_TASKS)


class TestTheTaskIsSavedAtOnce:
    @_UNTIL_S0023
    def test_one_store_is_saved(self) -> None:
        assert len(_below(_TO_ALPHA).saved) == 1

    @_UNTIL_S0023
    def test_the_saved_store_holds_the_task_after_the_selected_one(self) -> None:
        saved = _last_saved(_below(_TO_ALPHA))
        assert [task.title for task in _tasks(saved)] == ["Alpha", "Bravo", "Bravo sub", "New"]

    @_UNTIL_S0023
    def test_a_new_run_shows_the_task(self) -> None:
        kept = _kept(_below(_TO_ALPHA))
        assert _scenario(_TO_ALPHA, kept).tasks.splitlines()[1] == "  [ ] New"

    @_UNTIL_S0023
    def test_the_task_counts_as_a_change_made_here(self) -> None:
        assert local_change_count(_last_saved(_below(_TO_ALPHA))) == 1

    @_UNTIL_S0023
    def test_two_tasks_count_as_two_changes(self) -> None:
        keys = [*_TO_ALPHA, "o", *_typed("One"), "enter", "o", *_typed("Two"), "enter"]
        assert local_change_count(_last_saved(_scenario(keys))) == 2

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _below(_TO_ALPHA).line == _SYNC_LINE


class TestEscInPlaceOfEnter:
    def test_it_saves_nothing(self) -> None:
        assert _added([*_TO_ALPHA, "o"], enter="escape").saved == ()

    def test_the_tasks_are_as_they_were(self) -> None:
        assert _added([*_TO_ALPHA, "o"], enter="escape").tasks == _FIRST_FRAME

    def test_the_bottom_row_is_gone(self) -> None:
        assert _added([*_TO_ALPHA, "o"], enter="escape").title is None

    @_UNTIL_S0023
    def test_the_next_row_opens_empty(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", "x", "escape", "o"]).title == ""

    def test_o_above_it_adds_nothing_either(self) -> None:
        assert _added([*_TO_ALPHA, "O"], enter="escape").saved == ()


class TestEnterOnATitleThatIsEmptyOrOnlySpaces:
    def test_an_empty_title_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", "enter"]).saved == ()

    def test_an_empty_title_leaves_the_tasks_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", "enter"]).tasks == _FIRST_FRAME

    def test_spaces_save_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", "space", "space", "enter"]).saved == ()

    def test_spaces_leave_the_tasks_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "O", "space", "space", "enter"]).tasks == _FIRST_FRAME

    def test_the_bottom_row_is_gone(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", "space", "enter"]).title is None


class TestOnATaskListWithNoTask:
    @_UNTIL_S0023
    def test_o_adds_its_first_task(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, "o", *_typed("First"), "enter"]))
        assert [task.title for task in _tasks(saved, 1)] == ["First"]

    @_UNTIL_S0023
    def test_o_selects_it(self) -> None:
        seen = _scenario([*_TO_CLEARED, "o", *_typed("First"), "enter"])
        assert seen.tasks == "> [ ] First"

    @_UNTIL_S0023
    def test_capital_o_adds_its_first_task(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, "O", *_typed("First"), "enter"]))
        assert [task.title for task in _tasks(saved, 1)] == ["First"]

    @_UNTIL_S0023
    def test_the_other_task_list_is_as_it_was(self) -> None:
        saved = _last_saved(_scenario([*_TO_CLEARED, "o", *_typed("First"), "enter"]))
        assert saved.lists[:1] == _STORE.lists[:1]

    @_UNTIL_S0023
    def test_a_new_run_shows_it(self) -> None:
        seen = _scenario([*_TO_CLEARED, "o", *_typed("First"), "enter"])
        assert _scenario(_TO_CLEARED, _kept(seen)).tasks == "> [ ] First"


class TestWhileTheTitleIsTyped:
    _KEYS = "jkhlxqJKoO"

    @_UNTIL_S0023
    def test_the_row_holds_the_letters_typed(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *self._KEYS]).title == self._KEYS

    @_UNTIL_S0023
    def test_the_tasks_are_as_they_were(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *self._KEYS]).tasks == _FIRST_FRAME

    @_UNTIL_S0023
    def test_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_ALPHA, "o", *self._KEYS]).saved == ()

    @_UNTIL_S0023
    def test_the_selection_stays_on_the_task(self) -> None:
        seen = _scenario([*_TO_BRAVO, "o", "j"])
        assert [row for row in seen.tasks.splitlines() if row[0] == ">"] == ["> [ ] Bravo"]

    @_UNTIL_S0023
    def test_the_letters_typed_are_the_title_saved(self) -> None:
        saved = _last_saved(_scenario([*_TO_ALPHA, "o", *self._KEYS, "enter"]))
        assert _new_task(saved).title == self._KEYS

    @_UNTIL_S0023
    def test_q_in_the_title_does_not_leave_the_view(self) -> None:
        seen = _scenario([*_TO_ALPHA, "o", "q", "enter"])
        assert _new_task(_last_saved(seen)).title == "q"


class TestOWithTheFocusNotOnTheTasks:
    def test_on_the_task_lists_the_row_does_not_open(self) -> None:
        assert _scenario(["o"]).title is None

    def test_on_the_task_lists_nothing_is_saved(self) -> None:
        assert _scenario(["o", *_typed("New"), "enter"]).saved == ()

    def test_on_the_detail_nothing_is_saved(self) -> None:
        assert _scenario(["l", "l", "o", *_typed("New"), "enter"]).saved == ()
