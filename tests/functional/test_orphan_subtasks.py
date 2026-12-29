"""The criterion of S-0053: the open subtasks of a task that is not shown stand together.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; the setting given to the app, never main(). The data is
invented: one task list holds Alpha, a parent with two open subtasks whose positions sort one
before Bravo and one after it, and Bravo; a second holds the same with a parent Google marks
hidden; a third a completed parent Google marks hidden. A scenario names the value of the setting
it gives to the app.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

# The tests that fail until the order of the subtasks of a task not shown is the new one.
_NOT_YET = pytest.mark.xfail(strict=True, reason="S-0053: the subtasks stand apart, not together")


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task; a completed one carries a completed time of Google."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, title, "", status, None, completed, "", parent, position, hidden, ())


def _store(parent: Task) -> Store:
    """Alpha, the parent, Bravo, and the two open subtasks of the parent, one sorting before
    Bravo among the top-level tasks and one after it."""
    return Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (
                    _task("a", "Alpha", "10"),
                    parent,
                    _task("b", "Bravo", "30"),
                    _task("s1", "Sub one", "15", "p"),
                    _task("s2", "Sub two", "35", "p"),
                ),
            ),
        )
    )


_OPEN_PARENT = _store(_task("p", "Parent", "20"))
_HIDDEN_PARENT = _store(_task("p", "Parent", "20", hidden=True))
_DONE_PARENT = _store(_task("p", "Parent", "20", done=True, hidden=True))

_UNDER_PARENT = ["[ ] Alpha", "[ ] Parent", "  [ ] Sub one", "  [ ] Sub two", "[ ] Bravo"]
_PARENT_OUT = ["[ ] Alpha", "[ ] Sub one", "[ ] Sub two", "[ ] Bravo"]
_ON_PARENT = ["l", "j"]
_ON_SUB_ONE = ["l", "j", "x"]
_ON_SUB_TWO = [*_ON_SUB_ONE, "j"]


def _typed(title: str) -> list[str]:
    """The keys that type the title, a space being the key `space`."""
    return ["space" if char == " " else char for char in title]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the rows the column drew, the selected one, the detail, the bottom
    edge and each store the save got."""

    rows: tuple[str, ...]
    selected: str
    detail: tuple[str, ...]
    bottom: str
    saved: tuple[Store, ...]


def _scenario(keys: Sequence[str], store: Store, *, show_completed: bool) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(
            store,
            Sync.LOCAL_ONLY,
            saved.append,
            lambda: "new",
            show_completed=show_completed,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            lines = str(app.query_one("#tasks", Static).render()).splitlines()
            marked = next((line for line in lines if line.startswith(">")), "")
            detail = str(app.query_one("#detail", Static).render()).splitlines()
            edge = app.query_one("#frame").border_subtitle
            return _Seen(
                tuple(line[2:] for line in lines),
                marked,
                tuple(detail),
                "" if edge is None else str(edge),
                tuple(saved),
            )

    return asyncio.run(drive())


def _given(keys: Sequence[str]) -> _Seen:
    """The task list of the Given, the completed tasks not shown."""
    return _scenario(keys, _OPEN_PARENT, show_completed=False)


def _last_saved(seen: _Seen, store: Store) -> Store:
    """The last store the keys saved, the store as it was when they saved none."""
    return (store, *seen.saved)[-1]


def _task_of(store: Store, id: str) -> Task:
    """The task of that id in the first task list of the store."""
    return next(task for task in store.lists[0].tasks if task.id == id)


class TestTheGiven:
    def test_before_x_the_subtasks_stand_under_their_parent(self) -> None:
        assert list(_given([*_ON_PARENT]).rows) == _UNDER_PARENT

    @_NOT_YET
    def test_x_on_the_parent_leaves_the_subtasks_together_in_their_order(self) -> None:
        assert list(_given([*_ON_PARENT, "x"]).rows) == _PARENT_OUT

    def test_x_on_the_parent_takes_the_parent_out_of_the_column(self) -> None:
        assert "[ ] Parent" not in _given([*_ON_PARENT, "x"]).rows

    def test_the_store_keeps_the_parent_completed(self) -> None:
        seen = _given([*_ON_PARENT, "x"])
        assert _task_of(_last_saved(seen, _OPEN_PARENT), "p").status is TaskStatus.COMPLETED

    def test_the_store_keeps_both_as_its_subtasks(self) -> None:
        seen = _given([*_ON_PARENT, "x"])
        subtasks = [
            task.id for task in _last_saved(seen, _OPEN_PARENT).lists[0].tasks if task.parent == "p"
        ]
        assert subtasks == ["s1", "s2"]

    def test_x_saves_the_status_alone(self) -> None:
        seen = _given([*_ON_PARENT, "x"])
        places = {
            task.id: (task.parent, task.position)
            for task in _last_saved(seen, _OPEN_PARENT).lists[0].tasks
        }
        assert places == {
            task.id: (task.parent, task.position) for task in _OPEN_PARENT.lists[0].tasks
        }

    def test_u_brings_the_subtasks_back_under_their_parent(self) -> None:
        assert list(_given([*_ON_PARENT, "x", "u"]).rows) == _UNDER_PARENT


class TestTheSelectionAgreesWithTheRows:
    @_NOT_YET
    def test_j_goes_down_the_subtasks_in_the_order_drawn(self) -> None:
        assert _given([*_ON_SUB_ONE, "j"]).selected == "> [ ] Sub two"

    @_NOT_YET
    def test_the_detail_names_the_selected_subtask(self) -> None:
        assert "Title: Sub two" in _given(_ON_SUB_TWO).detail

    @_NOT_YET
    def test_the_bottom_edge_names_the_selected_subtask(self) -> None:
        assert _given(_ON_SUB_TWO).bottom == "Sub two"

    @_NOT_YET
    def test_j_on_the_last_subtask_goes_on_to_bravo(self) -> None:
        assert _given([*_ON_SUB_TWO, "j"]).selected == "> [ ] Bravo"


class TestTheMovesStayAmongTheSubtasks:
    @_NOT_YET
    def test_j_on_the_first_subtask_moves_it_below_the_second(self) -> None:
        assert list(_given([*_ON_SUB_ONE, "J"]).rows) == [
            "[ ] Alpha",
            "[ ] Sub two",
            "[ ] Sub one",
            "[ ] Bravo",
        ]

    @_NOT_YET
    def test_j_on_a_subtask_leaves_the_top_level_positions_alone(self) -> None:
        seen = _given([*_ON_SUB_ONE, "J"])
        stored = _last_saved(seen, _OPEN_PARENT)
        assert [_task_of(stored, id).position for id in ("a", "b")] == ["10", "30"]

    @_NOT_YET
    def test_k_on_the_first_subtask_changes_nothing_and_saves_nothing(self) -> None:
        assert len(_given([*_ON_SUB_ONE, "K"]).saved) == 1

    @_NOT_YET
    def test_j_on_alpha_leaves_the_subtask_positions_alone(self) -> None:
        seen = _given([*_ON_SUB_ONE, "k", "J"])
        stored = _last_saved(seen, _OPEN_PARENT)
        assert [_task_of(stored, id).position for id in ("s1", "s2")] == ["15", "35"]

    def test_the_angle_keys_on_a_subtask_save_nothing(self) -> None:
        assert len(_given([*_ON_SUB_ONE, "greater_than_sign", "less_than_sign"]).saved) == 1


class TestTheOtherKeysBesideASubtask:
    @_NOT_YET
    def test_o_adds_a_sibling_subtask_below_it(self) -> None:
        seen = _given([*_ON_SUB_ONE, "o", *_typed("New"), "enter"])
        assert list(seen.rows) == [
            "[ ] Alpha",
            "[ ] Sub one",
            "[ ] New",
            "[ ] Sub two",
            "[ ] Bravo",
        ]

    def test_o_gives_the_new_task_the_parent_of_the_subtask(self) -> None:
        seen = _given([*_ON_SUB_ONE, "o", *_typed("New"), "enter"])
        added = [
            task for task in _last_saved(seen, _OPEN_PARENT).lists[0].tasks if task.id == "new"
        ]
        assert [task.parent for task in added] == ["p"]

    @_NOT_YET
    def test_dd_deletes_the_subtask_alone(self) -> None:
        rows = _given([*_ON_SUB_ONE, "d", "d"]).rows
        assert list(rows) == ["[ ] Alpha", "[ ] Sub two", "[ ] Bravo"]


class TestAnOpenParentGoogleMarksHidden:
    @_NOT_YET
    def test_its_subtasks_stand_together_at_its_place(self) -> None:
        seen = _scenario(["l"], _HIDDEN_PARENT, show_completed=True)
        assert list(seen.rows) == _PARENT_OUT

    @_NOT_YET
    def test_j_goes_down_them_in_the_order_drawn(self) -> None:
        seen = _scenario(["l", "j", "j"], _HIDDEN_PARENT, show_completed=True)
        assert seen.selected == "> [ ] Sub two"


class TestAParentThatIsShown:
    def test_a_completed_parent_with_the_setting_true_stands_below_with_its_subtasks(self) -> None:
        seen = _scenario(["l"], _DONE_PARENT, show_completed=True)
        assert list(seen.rows) == [
            "[ ] Alpha",
            "[ ] Bravo",
            "[x] Parent",
            "  [ ] Sub one",
            "  [ ] Sub two",
        ]

    def test_an_open_parent_stands_with_its_subtasks_indented(self) -> None:
        assert list(_scenario(["l"], _OPEN_PARENT, show_completed=True).rows) == _UNDER_PARENT
