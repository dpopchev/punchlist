"""The criterion of S-0047: a setting decides whether completed tasks are shown in the view.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; the setting through get_settings and the value given to the
app; the refusal through the real command in a subprocess whose HOME, XDG folders and paths are
inside tmp_path, with no address to reach and no browser. The data is invented: one task list holds
two open tasks, a completed task, two completed tasks Google marks hidden, and an open task Google
marks hidden. A scenario names the value of the setting it gives to the app; the app takes no such
value yet.
"""

import asyncio
import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from textual.widgets import Static

from punchlist.config import AfterDone, get_settings
from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(
    strict=True, reason="S-0047: the view takes no setting that shows or hides the completed tasks"
)


def _task(id: str, title: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task; a completed one carries a completed time of Google."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, title, "", status, None, completed, "", None, position, hidden, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                _task("a", "Alpha open", "10"),
                _task("b", "Bravo open", "20"),
                _task("c", "Charlie done", "30", done=True),
                _task("d", "Delta done hidden", "40", done=True, hidden=True),
                _task("e", "Echo done hidden", "50", done=True, hidden=True),
                _task("f", "Foxtrot open hidden", "60", hidden=True),
            ),
        ),
    )
)
_ALL_SHOWN = [
    "[ ] Alpha open",
    "[ ] Bravo open",
    "[x] Charlie done",
    "[x] Delta done hidden",
    "[x] Echo done hidden",
]
_OPEN_ONLY = ["[ ] Alpha open", "[ ] Bravo open"]
_ALPHA, _BRAVO, _CHARLIE, _DELTA = 0, 1, 2, 3

# Names the value the settings hold, as main() gives it to the view.
_SETTINGS = "settings"


def _to_row(row: int) -> list[str]:
    """The keys that put the focus on the tasks and the selection on the row."""
    return ["l", *["j"] * row]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the rows the column drew, the selected one, the detail, the bottom
    edge and each store the save got."""

    rows: tuple[str, ...]
    selected: str
    detail: tuple[str, ...]
    bottom: str
    saved: tuple[Store, ...]


def _app(saved: list[Store], show_completed: bool | str, after_done: AfterDone) -> ViewApp:
    """The app over the store, given the value of the setting show_completed.

    The value of `_SETTINGS` is looked up by name in the settings, so a run before the setting
    exists fails in the scenario.
    """
    value: Any = (
        getattr(get_settings(), "show_completed", None)
        if show_completed == _SETTINGS
        else show_completed
    )
    extra: dict[str, Any] = {"show_completed": value}
    return ViewApp(
        _STORE, Sync.LOCAL_ONLY, saved.append, lambda: "new", after_done=after_done, **extra
    )


def _scenario(
    keys: Sequence[str],
    show_completed: bool | str = _SETTINGS,
    after_done: AfterDone = AfterDone.STAY,
) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = _app(saved, show_completed, after_done)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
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


def _last_saved(seen: _Seen) -> Store:
    """The last store the keys saved, the store as it was when they saved none."""
    return (_STORE, *seen.saved)[-1]


def _task_of(store: Store, id: str) -> Task:
    """The task of that id in the first task list of the store."""
    return next(task for task in store.lists[0].tasks if task.id == id)


class TestWithTheShippedDefault:
    @_NOT_YET
    def test_every_completed_task_is_drawn_below_the_open_ones(self) -> None:
        assert list(_scenario(_to_row(_ALPHA)).rows) == _ALL_SHOWN

    @_NOT_YET
    def test_a_completed_task_google_marks_hidden_is_drawn_marked_done(self) -> None:
        assert "[x] Delta done hidden" in _scenario(_to_row(_ALPHA)).rows

    @_NOT_YET
    def test_an_open_task_google_marks_hidden_is_not_drawn(self) -> None:
        assert not any("Foxtrot" in row for row in _scenario(_to_row(_ALPHA)).rows)

    @_NOT_YET
    def test_the_detail_of_a_completed_hidden_task_says_it_is_done(self) -> None:
        assert _scenario(_to_row(_DELTA)).detail[3].startswith("Status: done")

    @_NOT_YET
    def test_the_detail_of_a_completed_hidden_task_starts_with_its_title(self) -> None:
        assert _scenario(_to_row(_DELTA)).detail[0] == "Title: Delta done hidden"

    @_NOT_YET
    def test_the_bottom_edge_has_the_title_of_a_completed_hidden_task(self) -> None:
        assert _scenario(_to_row(_DELTA)).bottom == "Delta done hidden"


class TestWithTheSettingTrue:
    @_NOT_YET
    def test_every_completed_task_is_drawn_below_the_open_ones(self) -> None:
        assert list(_scenario(_to_row(_ALPHA), True).rows) == _ALL_SHOWN

    @_NOT_YET
    def test_an_open_task_google_marks_hidden_is_not_drawn(self) -> None:
        assert not any("Foxtrot" in row for row in _scenario(_to_row(_ALPHA), True).rows)


class TestWithTheSettingFalse:
    @_NOT_YET
    def test_no_completed_task_is_drawn(self) -> None:
        assert list(_scenario(_to_row(_ALPHA), False).rows) == _OPEN_ONLY

    @_NOT_YET
    def test_an_open_task_google_marks_hidden_is_not_drawn(self) -> None:
        assert not any("Foxtrot" in row for row in _scenario(_to_row(_ALPHA), False).rows)

    @_NOT_YET
    def test_j_stays_on_the_last_open_task(self) -> None:
        assert _scenario([*_to_row(_BRAVO), "j", "j"], False).bottom == "Bravo open"

    @_NOT_YET
    def test_x_takes_an_open_task_out_of_the_column(self) -> None:
        assert list(_scenario([*_to_row(_ALPHA), "x"], False).rows) == ["[ ] Bravo open"]

    @_NOT_YET
    def test_the_task_that_took_the_row_is_selected_with_stay(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "x"], False).selected == "> [ ] Bravo open"

    @_NOT_YET
    def test_the_task_that_took_the_row_is_selected_with_follow(self) -> None:
        seen = _scenario([*_to_row(_ALPHA), "x"], False, AfterDone.FOLLOW)
        assert seen.selected == "> [ ] Bravo open"

    @_NOT_YET
    def test_the_detail_and_the_edge_are_those_of_the_task_that_took_the_row(self) -> None:
        seen = _scenario([*_to_row(_ALPHA), "x"], False)
        assert (seen.detail[0], seen.bottom) == ("Title: Bravo open", "Bravo open")

    @_NOT_YET
    def test_x_on_the_last_open_task_selects_the_one_before(self) -> None:
        assert _scenario([*_to_row(_BRAVO), "x"], False).selected == "> [ ] Alpha open"

    @_NOT_YET
    def test_x_on_the_only_open_task_leaves_an_empty_column(self) -> None:
        assert _scenario([*_to_row(_ALPHA), "x", "x"], False).rows == ()

    @_NOT_YET
    def test_u_brings_the_task_back_to_its_row(self) -> None:
        seen = _scenario([*_to_row(_ALPHA), "x", "u"], False)
        assert (list(seen.rows), seen.selected) == (_OPEN_ONLY, "> [ ] Alpha open")

    @_NOT_YET
    def test_the_store_keeps_every_task_after_x(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_ALPHA), "x"], False))
        assert [task.id for task in saved.lists[0].tasks] == [t.id for t in _STORE.lists[0].tasks]

    @_NOT_YET
    def test_the_store_holds_the_task_as_completed_after_x(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_ALPHA), "x"], False))
        assert _task_of(saved, "a").status is TaskStatus.COMPLETED

    @_NOT_YET
    def test_the_store_is_as_it_was_after_x_and_u(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_ALPHA), "x", "u"], False))
        assert saved == _STORE


class TestXOnACompletedTaskGoogleMarkedHidden:
    @_NOT_YET
    def test_it_is_drawn_open_among_the_open_tasks(self) -> None:
        rows = _scenario([*_to_row(_DELTA), "x"], True).rows
        assert rows[:3] == ("[ ] Alpha open", "[ ] Bravo open", "[ ] Delta done hidden")

    @_NOT_YET
    def test_it_stays_shown_when_the_store_is_read_with_the_setting_false(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_DELTA), "x"], True))
        only_open: dict[str, Any] = {"show_completed": False}
        assert "d" in [task.id for task in outline_tasks(saved.lists[0].tasks, **only_open)]

    @_NOT_YET
    def test_the_store_holds_it_open(self) -> None:
        saved = _last_saved(_scenario([*_to_row(_DELTA), "x"], True))
        assert _task_of(saved, "d").status is TaskStatus.NEEDS_ACTION

    @_NOT_YET
    def test_u_gives_the_column_back_as_it_was(self) -> None:
        seen = _scenario([*_to_row(_DELTA), "x", "u"], True)
        assert (list(seen.rows), seen.selected) == (_ALL_SHOWN, "> [x] Delta done hidden")

    @_NOT_YET
    def test_an_open_task_google_marks_hidden_stays_hidden_after_it(self) -> None:
        seen = _scenario([*_to_row(_DELTA), "x"], True)
        assert not any("Foxtrot" in row for row in seen.rows)


_BAD_VALUE = "PUNCHLIST_SHOW_COMPLETED: the setting show_completed cannot be read: "


def _punch(folder: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    """Run punch with no argument, the view, with no store file and every path in the folder."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "XDG_DATA_HOME": str(folder / "xdgdata"),
        "PUNCHLIST_CLIENT_PATH": str(folder / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "store.json"),
        **variables,
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        input="",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestAnyOtherValueOfTheSetting:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> subprocess.CompletedProcess[str]:
        return _punch(tmp_path, PUNCHLIST_SHOW_COMPLETED="maybe")

    @_NOT_YET
    def test_it_is_refused_with_a_line_that_names_the_variable(
        self, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert ran.stdout.startswith(_BAD_VALUE)

    @_NOT_YET
    def test_the_refusal_is_one_line(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.stdout.count("\n") == 1

    @_NOT_YET
    def test_the_exit_status_is_1(self, ran: subprocess.CompletedProcess[str]) -> None:
        assert ran.returncode == 1

    @_NOT_YET
    def test_the_view_does_not_open_so_no_store_file_is_written(
        self, tmp_path: Path, ran: subprocess.CompletedProcess[str]
    ) -> None:
        assert not (tmp_path / "store.json").exists()
