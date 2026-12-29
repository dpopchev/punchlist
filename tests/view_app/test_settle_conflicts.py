"""The shell of the view over m, t and u in the panel of the conflicts: a version chosen for the
conflict shown, saved at once, and the choice taken back.

Through ViewApp with the test driver of Textual, with a fake save that keeps what was saved or
fails. The panel is the screen on top of the stack, the container with the id `conflict-scroll`
holding the Static with the id `conflict`; the view is the first screen, its columns the Statics
with the ids `lists`, `tasks` and `detail` and its line the Static with the id `sync`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Static

from punchlist.conflict_panel import PANEL_KEYS
from punchlist.side import Side, settled_store
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_removed_task,
    with_retitled_task,
)
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA, _BRAVO, _KILO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2"), _task("k", "Kilo", "3")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ALPHA, _BRAVO, _KILO))
_HELD = with_retitled_task(with_retitled_task(_PULLED, 0, 0, "Alpha here"), 0, 1, "Bravo here")
_READING = _google(
    replace(_ALPHA, title="Alpha there"),
    replace(_BRAVO, title="Bravo there"),
    replace(_KILO, title="Kilo there"),
)
_SYNC = "Sync: Google Tasks."
_ONE_WAITS = f"{_SYNC} 1 conflict with Google waits: c shows it."
_TWO_WAIT = f"{_SYNC} 2 conflicts with Google wait: c shows them."


@dataclass(frozen=True)
class _Seen:
    """What the keys left: the screens stacked, the title, the keys and the name of the conflict of
    the panel, none without one, the tasks and the line of the view behind it, and the saves."""

    screens: int
    title: str | None
    edge: str | None
    name: str | None
    tasks: list[str]
    line: str
    saved: list[Store]


def _seen(keys: Sequence[str], held: Store = _HELD, failing: int | None = None) -> _Seen:
    """Run the app, press the keys one at a time, and read what is shown; the save numbered
    `failing`, counted from 1, fails."""
    saved: list[Store] = []
    asked: list[Store] = []

    def save(store: Store) -> None:
        asked.append(store)
        if len(asked) == failing:
            raise OSError("disk full")
        saved.append(store)

    async def drive() -> _Seen:
        app = ViewApp(held, Sync.GOOGLE_TASKS, save, lambda: "n1", reading=_READING)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            view = app.screen_stack[0]
            panels = list(app.screen.query("#conflict").results(Static))
            boxes = list(app.screen.query("#conflict-scroll").results(VerticalScroll))
            return _Seen(
                len(app.screen_stack),
                str(boxes[0].border_title) if boxes else None,
                str(boxes[0].border_subtitle) if boxes else None,
                str(panels[0].render()).partition(" (")[0] if panels else None,
                [row[6:] for row in str(view.query_one("#tasks", Static).render()).split("\n")],
                str(view.query_one("#sync", Static).render()),
                saved,
            )

    return asyncio.run(drive())


class TestAVersionChosenForTheConflictShown:
    def test_the_keys_of_the_panel_stand_on_its_bottom_edge(self) -> None:
        assert _seen(["c"]).edge == PANEL_KEYS

    @pytest.mark.parametrize("key", ["m", "t"])
    def test_the_next_conflict_is_shown(self, key: str) -> None:
        seen = _seen(["c", key])
        assert (seen.title, seen.name) == ("Conflict 1 of 1", "Bravo")

    @pytest.mark.parametrize(("key", "title"), [("m", "Alpha here"), ("t", "Alpha there")])
    def test_the_view_behind_shows_the_version_chosen(self, key: str, title: str) -> None:
        seen = _seen(["c", key, "q"])
        assert (seen.tasks, seen.line) == ([title, "Bravo here", "Kilo"], _ONE_WAITS)

    def test_the_one_shown_after_j_is_the_one_settled(self) -> None:
        assert _seen(["c", "j", "t", "q"]).tasks == ["Alpha here", "Bravo there", "Kilo"]

    def test_each_choice_is_one_save(self) -> None:
        assert len(_seen(["c", "m"]).saved) == 1


class TestTheLastChoice:
    @pytest.mark.parametrize("key", ["m", "t"])
    def test_the_panel_closes(self, key: str) -> None:
        opened, closed = _seen(["c", key]), _seen(["c", key, key])
        assert (opened.title, closed.screens) == ("Conflict 1 of 1", 1)

    def test_the_line_under_the_columns_names_the_sync_alone(self) -> None:
        assert _seen(["c", "m", "t"]).line == _SYNC

    def test_the_other_changes_of_google_are_shown(self) -> None:
        assert _seen(["c", "m", "t"]).tasks == ["Alpha here", "Bravo there", "Kilo there"]

    @pytest.mark.parametrize(("key", "side"), [("m", Side.HERE), ("t", Side.GOOGLE)])
    def test_the_store_saved_is_that_of_a_pull_with_that_side(self, key: str, side: Side) -> None:
        assert _seen(["c", key, key]).saved[1:] == [settled_store(_HELD, _READING, side).store]

    def test_a_task_deleted_here_and_taken_from_google_is_back(self) -> None:
        held = with_removed_task(_PULLED, 0, 0)
        assert _seen(["c", "t"], held).tasks == ["Alpha there", "Bravo there", "Kilo there"]


class TestAChoiceTakenBackInThePanel:
    def test_u_shows_the_conflict_again(self) -> None:
        seen = _seen(["c", "j", "m", "u"])
        assert (seen.title, seen.name, len(seen.saved)) == ("Conflict 2 of 2", "Bravo", 2)

    def test_u_saves_the_store_as_it_was_before_it_once(self) -> None:
        assert _seen(["c", "m", "u"]).saved[1:] == [_HELD]

    def test_u_twice_takes_back_two_choices(self) -> None:
        held = with_retitled_task(_HELD, 0, 2, "Kilo here")
        seen = _seen(["c", "m", "t", "u", "u"], held)
        assert (seen.title, seen.saved[3:]) == ("Conflict 1 of 3", [held])

    def test_u_with_no_choice_made_there_leaves_an_earlier_change_of_the_view(self) -> None:
        seen = _seen(["l", "j", "j", "x", "c", "u"])
        assert (seen.title, len(seen.saved)) == ("Conflict 1 of 3", 1)

    def test_u_takes_back_no_choice_made_before_the_panel_was_opened_again(self) -> None:
        seen = _seen(["c", "m", "q", "c", "u"])
        assert (seen.title, len(seen.saved)) == ("Conflict 1 of 1", 1)


class TestAChoiceTakenBackInTheView:
    def test_u_takes_back_the_last_choice_with_its_merge(self) -> None:
        seen = _seen(["c", "m", "t", "u"])
        assert (seen.tasks, seen.line) == (["Alpha here", "Bravo here", "Kilo"], _ONE_WAITS)

    def test_u_takes_back_the_choices_one_by_one_as_any_change(self) -> None:
        seen = _seen(["c", "m", "t", "u", "u"])
        assert (seen.line, seen.saved[3:]) == (_TWO_WAIT, [_HELD])


class TestAChoiceThatCannotBeSaved:
    _LINE = "Change not saved, the store is as it was: disk full."

    def test_the_panel_closes_and_the_line_under_the_columns_says_so(self) -> None:
        seen = _seen(["c", "m"], failing=1)
        assert (seen.screens, seen.line) == (1, self._LINE)

    def test_the_conflict_still_waits(self) -> None:
        opened, again = _seen(["c"]), _seen(["c", "m", "c", "m"], failing=1)
        assert (opened.title, again.title) == ("Conflict 1 of 2", "Conflict 1 of 1")

    def test_one_taken_back_that_cannot_be_saved_is_said_so_too(self) -> None:
        seen = _seen(["c", "m", "u"], failing=2)
        assert (seen.screens, seen.line) == (1, self._LINE)

    def test_the_choice_not_taken_back_stays_and_the_next_u_of_the_view_tries_again(self) -> None:
        assert _seen(["c", "m", "u", "u"], failing=2).saved[1:] == [_HELD]


class TestTheKeysWithThePanelClosed:
    @pytest.mark.parametrize("key", ["m", "t"])
    def test_they_change_nothing(self, key: str) -> None:
        seen = _seen([key])
        assert (seen.line, seen.saved) == (_TWO_WAIT, [])
