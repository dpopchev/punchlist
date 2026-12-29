"""The criterion of S-0033: completed tasks stand below the open ones in the column of the tasks.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; the setting through get_settings; never main(). The data is
invented: one task list holds open and completed tasks mixed, a hidden task among them, a parent
with an open and a completed subtask, and a completed parent with an open subtask. A scenario
gives the app a value of the setting after_done, or the one the settings hold.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from textual.widgets import Static

from punchlist.after_done import AfterDone
from punchlist.config import get_settings
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    *,
    hidden: bool = False,
    done: bool = False,
) -> Task:
    """An invented task; a completed one carries a completed time of Google."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, title, "", status, None, completed, "", parent, position, hidden, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                _task("a", "Alpha", "10"),
                _task("b", "Bravo", "20", done=True),
                _task("h", "Hotel hidden", "25", hidden=True),
                _task("c", "Charlie", "30"),
                _task("d", "Delta", "40", done=True),
                _task("e", "Echo", "50"),
                _task("e1", "Echo one", "10", "e", done=True),
                _task("e2", "Echo two", "20", "e"),
                _task("f", "Foxtrot", "60", done=True),
                _task("f1", "Fox sub", "10", "f"),
            ),
        ),
    )
)
_OPEN_FIRST = [
    "[ ] Alpha",
    "[ ] Charlie",
    "[ ] Echo",
    "  [ ] Echo two",
    "  [x] Echo one",
    "[x] Bravo",
    "[x] Delta",
    "[x] Foxtrot",
    "  [ ] Fox sub",
]
_ALPHA, _CHARLIE, _ECHO, _ECHO_TWO, _ECHO_ONE = 0, 1, 2, 3, 4
_BRAVO, _DELTA = 5, 6


def _to_row(row: int) -> list[str]:
    """The keys that put the focus on the tasks and the selection on the row."""
    return ["l", *["j"] * row]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the rows the column drew, the selected one, and each store saved."""

    rows: tuple[str, ...]
    selected: str
    saved: tuple[Store, ...]


def _app(store: Store, saved: list[Store], after_done: AfterDone | None) -> ViewApp:
    """The app over the store, given the value of the setting after_done.

    None is the value the settings hold, as main() gives it to the view.
    """
    value = get_settings().after_done if after_done is None else after_done
    return ViewApp(store, Sync.LOCAL_ONLY, saved.append, lambda: "new", after_done=value)


def _scenario(keys: Sequence[str], after_done: AfterDone | None = AfterDone.STAY) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = _app(_STORE, saved, after_done)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            lines = str(app.query_one("#tasks", Static).render()).splitlines()
            marked = next((line for line in lines if line.startswith(">")), "")
            return _Seen(tuple(line[2:] for line in lines), marked, tuple(saved))

    return asyncio.run(drive())


def _last_saved(seen: _Seen) -> Store:
    """The last store the keys saved, the store as it was when they saved none."""
    return (_STORE, *seen.saved)[-1]


def _places(store: Store) -> dict[str, tuple[str | None, str]]:
    """The parent and the position of each task, hidden ones included, by id."""
    return {task.id: (task.parent, task.position) for task in store.lists[0].tasks}


def _positions(store: Store) -> dict[str, str]:
    """The position of each task, hidden ones included, by id."""
    return {task.id: task.position for task in store.lists[0].tasks}


class TestTheColumnShowsTheOpenTasksFirst:
    def test_the_column_draws_the_open_tasks_then_the_completed_ones(self) -> None:
        assert list(_scenario([*_to_row(0)]).rows) == _OPEN_FIRST

    def test_the_top_level_tasks_stand_open_first(self) -> None:
        rows = [row for row in _scenario([*_to_row(0)]).rows if row[0] == "["]
        assert rows == [row for row in _OPEN_FIRST if row[0] == "["]

    def test_the_subtasks_of_a_parent_stand_open_first(self) -> None:
        assert _scenario([*_to_row(0)]).rows[3:5] == ("  [ ] Echo two", "  [x] Echo one")

    def test_a_completed_parent_stands_below_with_its_subtask(self) -> None:
        assert _scenario([*_to_row(0)]).rows[-2:] == ("[x] Foxtrot", "  [ ] Fox sub")


class TestXOnAnOpenTask:
    def test_the_task_stands_first_among_the_completed_ones(self) -> None:
        rows = _scenario([*_to_row(_ALPHA), "x"]).rows
        assert rows[4:7] == ("[x] Alpha", "[x] Bravo", "[x] Delta")

    def test_with_stay_the_selection_stays_on_the_row(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "x"], AfterDone.STAY).selected == "> [ ] Charlie"

    def test_with_follow_the_selection_goes_with_the_task(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "x"], AfterDone.FOLLOW).selected == "> [x] Alpha"

    def test_u_gives_the_column_back_as_it_was_with_stay(self) -> None:
        seen = _scenario([*_to_row(_ALPHA), "x", "u"], AfterDone.STAY)
        assert (seen.rows, seen.selected) == (tuple(_OPEN_FIRST), "> [ ] Alpha")

    def test_u_gives_the_column_back_as_it_was_with_follow(self) -> None:
        seen = _scenario([*_to_row(_ALPHA), "x", "u"], AfterDone.FOLLOW)
        assert (seen.rows, seen.selected) == (tuple(_OPEN_FIRST), "> [ ] Alpha")


class TestXOnACompletedTask:
    def test_the_task_stands_among_the_open_ones_at_the_place_its_position_gives(self) -> None:
        rows = _scenario([*_to_row(_BRAVO), "x"]).rows
        assert rows[:3] == ("[ ] Alpha", "[ ] Bravo", "[ ] Charlie")

    def test_with_follow_the_selection_goes_with_the_task(self) -> None:
        assert _scenario([*_to_row(_BRAVO), "x"], AfterDone.FOLLOW).selected == "> [ ] Bravo"

    def test_with_stay_the_selection_stays_on_the_row(self) -> None:
        assert _scenario([*_to_row(_BRAVO), "x"], AfterDone.STAY).selected == ">   [x] Echo one"


class TestNothingButTheStatusIsSaved:
    def test_x_saves_the_task_with_the_other_status_and_no_other_change(self) -> None:
        done = replace(_STORE.lists[0].tasks[0], status=TaskStatus.COMPLETED)
        expected = (done, *_STORE.lists[0].tasks[1:])
        assert _last_saved(_scenario([*_to_row(_ALPHA), "x"], None)).lists[0].tasks == expected

    def test_x_on_a_completed_task_leaves_every_parent_and_position(self) -> None:
        assert _places(_last_saved(_scenario([*_to_row(_BRAVO), "x"], None))) == _places(_STORE)

    def test_x_on_a_subtask_leaves_every_parent_and_position(self) -> None:
        assert _places(_last_saved(_scenario([*_to_row(_ECHO_TWO), "x"], None))) == _places(_STORE)


class TestJAndKMoveATaskAmongItsOwnGroup:
    def test_j_on_an_open_task_draws_it_below_the_next_open_one(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "J"]).rows[:2] == ("[ ] Charlie", "[ ] Alpha")

    def test_j_on_an_open_task_exchanges_the_positions_of_the_two_open_ones_only(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_ALPHA), "J"]))
        assert _positions(saved) == {**_positions(_STORE), "a": "30", "c": "10"}

    def test_j_on_the_last_open_task_saves_nothing(self) -> None:
        assert _scenario([*_to_row(_ECHO), "J"]).saved == ()

    def test_j_on_the_last_open_task_draws_the_column_as_it_was(self) -> None:
        assert list(_scenario([*_to_row(_ECHO), "J"]).rows) == _OPEN_FIRST

    def test_k_on_the_first_completed_task_saves_nothing(self) -> None:
        assert _scenario([*_to_row(_BRAVO), "K"]).saved == ()

    def test_k_on_the_first_completed_task_draws_the_column_as_it_was(self) -> None:
        assert list(_scenario([*_to_row(_BRAVO), "K"]).rows) == _OPEN_FIRST

    def test_k_on_a_completed_task_draws_it_above_the_one_before_it(self) -> None:
        assert _scenario([*_to_row(_DELTA), "K"]).rows[5:7] == ("[x] Delta", "[x] Bravo")

    def test_k_on_a_completed_task_exchanges_the_positions_of_the_two_completed_ones_only(
        self,
    ) -> None:
        saved = _last_saved(_scenario([*_to_row(_DELTA), "K"]))
        assert _positions(saved) == {**_positions(_STORE), "b": "40", "d": "20"}

    def test_j_on_the_last_open_subtask_saves_nothing(self) -> None:
        assert _scenario([*_to_row(_ECHO_TWO), "J"]).saved == ()

    def test_k_on_the_first_completed_subtask_saves_nothing(self) -> None:
        assert _scenario([*_to_row(_ECHO_ONE), "K"]).saved == ()


class TestTheOtherKeysWithTheGroupedOrder:
    def test_o_beside_a_completed_task_adds_an_open_task_among_the_open_ones(self) -> None:
        keys = [*_to_row(_BRAVO), "o", "N", "e", "w", "enter"]
        assert _scenario(keys).rows[:3] == ("[ ] Alpha", "[ ] New", "[ ] Charlie")

    def test_o_beside_a_completed_task_selects_the_new_task(self) -> None:
        keys = [*_to_row(_BRAVO), "o", "N", "e", "w", "enter"]
        assert _scenario(keys).selected == "> [ ] New"

    def test_dd_on_a_completed_task_deletes_it(self) -> None:
        assert "[x] Bravo" not in _scenario([*_to_row(_BRAVO), "d", "d"]).rows

    def test_the_angle_key_makes_the_first_completed_task_a_subtask_of_the_open_task_above(
        self,
    ) -> None:
        rows = _scenario([*_to_row(_BRAVO), ">"]).rows
        assert rows[2:6] == ("[ ] Echo", "  [ ] Echo two", "  [x] Echo one", "  [x] Bravo")

    def test_the_other_angle_key_makes_a_completed_subtask_a_top_level_one_among_the_completed(
        self,
    ) -> None:
        rows = _scenario([*_to_row(_ECHO_ONE), "<"]).rows
        assert rows[4:7] == ("[x] Bravo", "[x] Delta", "[x] Echo one")

    def test_u_takes_back_a_move_and_gives_the_column_back_as_it_was(self) -> None:
        assert list(_scenario([*_to_row(_ALPHA), "J", "u"]).rows) == _OPEN_FIRST


@pytest.fixture
def _settings_folders(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Folders of an invented user, the working folder and the variable of the setting cleared."""
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("PUNCHLIST_AFTER_DONE", raising=False)
    monkeypatch.delenv("PUNCHLIST_CONFIG_FILE", raising=False)
    get_settings.cache_clear()
    return tmp_path


def _user_file(folder: Path, text: str) -> None:
    """Write the config file of the invented user."""
    (folder / "xdg" / "punchlist").mkdir(parents=True)
    (folder / "xdg" / "punchlist" / "config.toml").write_text(text, encoding="utf-8")


@pytest.mark.usefixtures("_settings_folders")
class TestTheSettingAfterDoneGivenToTheView:
    def test_the_shipped_default_keeps_the_selection_on_the_row(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "x"], None).selected == "> [ ] Charlie"

    def test_follow_in_the_file_of_the_user_takes_the_selection_with_the_task(
        self, _settings_folders: Path
    ) -> None:
        _user_file(_settings_folders, 'after_done = "follow"\n')
        assert _scenario([*_to_row(_ALPHA), "x"], None).selected == "> [x] Alpha"

    def test_the_variable_beats_the_file(
        self, _settings_folders: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user_file(_settings_folders, 'after_done = "follow"\n')
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", AfterDone.STAY)
        assert _scenario([*_to_row(_ALPHA), "x"], None).selected == "> [ ] Charlie"
