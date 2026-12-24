"""The criterion of S-0018: the first run of punch shows demo task lists whose tasks are the steps
of a tour of the view.

The run of the overview is called with a fake per effect and drives ViewApp with the test driver
of Textual, never main(); the pull, the login and the logout run through their own run with a
fake per effect over the same fake files. The data is invented, so no test reaches Google, opens
a browser or touches a file. Every class that needs the first run is under a strict xfail mark
until the Task that makes it hold.
"""

import asyncio
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pytest
from textual.widgets import Static

from punchlist.account import disconnect_account
from punchlist.client import setup_steps
from punchlist.http_json import HttpError
from punchlist.login import run as run_login
from punchlist.loopback import Wait
from punchlist.overview import STORE_NOT_READ
from punchlist.overview import run as run_overview
from punchlist.pull import run as run_pull
from punchlist.store import Store, load_store, store_to_text
from punchlist.sync import Sync
from punchlist.token import Token, token_to_text
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_FIRST_RUN = pytest.mark.xfail(strict=True, reason="S-0018: the first run is not built yet")

_CLIENT_PATH = Path("/fake/config/client.json")
_TOKEN_PATH = Path("/fake/state/token.json")
_STORE_PATH = Path("/fake/data/store.json")
_API = "http://api.example/tasks/v1"
_NOW = 1000.0
_CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "id-1",
            "client_secret": "secret-1",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
_LISTS = "/tasks/v1/users/@me/lists"
_TOKEN_TEXT = token_to_text(Token("access-1", "refresh-1", _NOW + 60))

_DEMO_LISTS = "> Start here\n  Arrange\n  Full task\n  Empty"
_START_STEPS = (
    "> [ ] Press l: go right\n"
    "  [ ] Press j: next step\n"
    "  [ ] Press k: step back\n"
    "  [ ] Press Enter: detail\n"
    "  [ ] Press h: go left\n"
    "  [ ] Press q: leave\n"
    "  [ ] Get your own tasks"
)

# The run of the overview as it is called once the first run is built: the store file is told
# by `store_exists`, the demo is written by `save`.
_RunOverview = Callable[..., int]
_run_overview = cast("_RunOverview", run_overview)


@dataclass(frozen=True)
class _Seen:
    """One run of punch: what the view drew, what was said, the status, what the run wrote."""

    status: int
    said: tuple[str, ...]
    view_shown: bool
    lists: str
    tasks: str
    detail: str
    writes: int


@dataclass
class _Machine:
    """One machine: its files, the task lists Google gives, and the writes of the store."""

    files: dict[Path, str] = field(default_factory=dict)
    google: list[str] = field(default_factory=list)
    writes: int = 0

    def read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def remove_text(self, path: Path) -> None:
        self.files.pop(path, None)

    def store_exists(self) -> bool:
        return _STORE_PATH in self.files

    def load(self) -> Store:
        return load_store(_STORE_PATH, read_text=self.read_text)

    def save(self, store: Store) -> None:
        self.writes += 1
        self.files[_STORE_PATH] = store_to_text(store)

    def punch(self, keys: Sequence[str] = ()) -> _Seen:
        """Run punch with no argument, press the keys in the view and return what was seen."""
        said: list[str] = []
        drawn: dict[str, str] = {}

        def show(store: Store, sync: Sync) -> None:
            async def drive() -> None:
                app = ViewApp(store, sync, self.save)
                async with app.run_test() as pilot:
                    await pilot.pause()
                    if keys:
                        await pilot.press(*keys)
                    await pilot.pause()
                    for name in ("lists", "tasks", "detail"):
                        drawn[name] = str(app.query_one(f"#{name}", Static).render())

            asyncio.run(drive())

        status = _run_overview(
            self.load,
            store_exists=self.store_exists,
            save=self.save,
            token_is_stored=lambda: False,
            show=show,
            out=said.append,
        )
        return _Seen(
            status,
            tuple(said),
            bool(drawn),
            drawn.get("lists", ""),
            drawn.get("tasks", ""),
            drawn.get("detail", ""),
            self.writes,
        )

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        path = url.removeprefix("http://api.example").partition("?")[0]
        if path == _LISTS:
            return {"items": [{"id": i, "title": f"google {i}"} for i in self.google]}
        if path.endswith("/tasks"):
            return {"items": []}
        raise HttpError(404, "no such page")

    def pull(self) -> int:
        """Run punch pull with a token and a client file stored, over the lists Google gives."""
        self.files[_CLIENT_PATH] = _CLIENT_TEXT
        self.files[_TOKEN_PATH] = _TOKEN_TEXT

        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            raise AssertionError("no renewal is expected")

        return run_pull(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self.read_text,
            post_form=post_form,
            get_json=self.get_json,
            write_token=self.write_text,
            remove_token=self.remove_text,
            write_text=self.write_text,
            now=lambda: _NOW,
            out=lambda line: None,
        )

    def stored(self) -> list[str]:
        """The ids of the stored task lists, in the stored order."""
        return [stored.task_list.id for stored in self.load().lists]


@_FIRST_RUN
class TestWithNoStoreFileTheViewOpensOnTheDemo:
    @pytest.fixture
    def seen(self) -> _Seen:
        return _Machine().punch()

    def test_the_task_lists_are_the_demo_with_the_first_selected(self, seen: _Seen) -> None:
        assert seen.lists == _DEMO_LISTS

    def test_the_tasks_are_the_steps_of_the_first_task_list(self, seen: _Seen) -> None:
        assert seen.tasks == _START_STEPS

    def test_the_detail_is_that_of_the_first_step(self, seen: _Seen) -> None:
        assert seen.detail.startswith("Title: Press l: go right")

    def test_the_status_is_0(self, seen: _Seen) -> None:
        assert seen.status == 0

    def test_no_line_is_said_on_the_console(self, seen: _Seen) -> None:
        assert seen.said == ()


@_FIRST_RUN
class TestTheStepsNameTheKeysAndWhatTheyDo:
    def test_a_step_says_that_l_moves_the_focus_to_the_right(self) -> None:
        assert "moves the focus" in _Machine().punch(["l"]).detail

    def test_the_last_step_of_the_first_task_list_names_the_login(self) -> None:
        assert "punch login" in _Machine().punch(["l", "j", "j", "j", "j", "j", "j"]).detail

    def test_the_last_step_of_the_first_task_list_names_the_pull(self) -> None:
        assert "punch pull" in _Machine().punch(["l", "j", "j", "j", "j", "j", "j"]).detail

    def test_the_second_step_of_arrange_names_the_key_that_moves_a_list_down(self) -> None:
        assert _Machine().punch(["j", "l", "j"]).detail.startswith("Title: Press J")

    def test_the_third_step_of_arrange_names_the_key_that_moves_a_list_up(self) -> None:
        assert _Machine().punch(["j", "l", "j", "j"]).detail.startswith("Title: Press K")

    def test_a_task_has_notes_a_due_date_and_a_subtask(self) -> None:
        assert _Machine().punch(["j", "j", "l"]).tasks.splitlines()[:2] == [
            "> [ ] A task with it all",
            "    [ ] A subtask",
        ]

    def test_its_detail_holds_notes(self) -> None:
        assert "Notes:" in _Machine().punch(["j", "j", "l"]).detail

    def test_its_detail_holds_a_due_date(self) -> None:
        assert "Due: 2030-01-01" in _Machine().punch(["j", "j", "l"]).detail

    def test_a_task_is_completed(self) -> None:
        assert "  [x] A done task" in _Machine().punch(["j", "j", "l"]).tasks.splitlines()

    def test_a_task_list_holds_no_task(self) -> None:
        assert _Machine().punch(["j", "j", "j"]).tasks == ""

    def test_the_task_list_with_no_task_has_no_detail(self) -> None:
        assert _Machine().punch(["j", "j", "j"]).detail == ""


@_FIRST_RUN
class TestTheDemoIsWrittenAtTheFirstRun:
    def test_one_store_is_written(self) -> None:
        assert _Machine().punch().writes == 1

    def test_the_file_holds_the_task_lists_the_view_drew(self) -> None:
        machine = _Machine()
        machine.punch()
        assert [s.task_list.title for s in machine.load().lists] == [
            "Start here",
            "Arrange",
            "Full task",
            "Empty",
        ]

    def test_the_next_run_shows_the_demo_again(self) -> None:
        machine = _Machine()
        machine.punch()
        assert machine.punch().lists == _DEMO_LISTS

    def test_the_next_run_writes_nothing_more(self) -> None:
        machine = _Machine()
        machine.punch()
        assert machine.punch().writes == 1

    def test_a_task_list_moved_by_a_key_holds_in_the_next_run(self) -> None:
        machine = _Machine()
        machine.punch(["J"])
        assert machine.punch().lists == "> Arrange\n  Start here\n  Full task\n  Empty"

    def test_the_move_is_saved_like_any_other(self) -> None:
        assert _Machine().punch(["J"]).writes == 2


@_FIRST_RUN
class TestAStoreFileThatExistsIsNeverGivenTheDemo:
    @pytest.fixture
    def machine(self) -> _Machine:
        return _Machine(files={_STORE_PATH: store_to_text(Store())})

    def test_a_store_with_no_task_list_shows_empty_columns(self, machine: _Machine) -> None:
        seen = machine.punch()
        assert (seen.lists, seen.tasks, seen.detail) == ("", "", "")

    def test_a_store_with_no_task_list_is_not_written(self, machine: _Machine) -> None:
        assert machine.punch().writes == 0

    def test_a_store_with_no_task_list_ends_with_0(self, machine: _Machine) -> None:
        assert machine.punch().status == 0

    def test_an_unreadable_store_keeps_its_line(self) -> None:
        machine = _Machine(files={_STORE_PATH: "this text is not a store\n"})
        assert machine.punch().said == (STORE_NOT_READ,)

    def test_an_unreadable_store_ends_with_1(self) -> None:
        machine = _Machine(files={_STORE_PATH: "this text is not a store\n"})
        assert machine.punch().status == 1

    def test_an_unreadable_store_opens_no_view(self) -> None:
        machine = _Machine(files={_STORE_PATH: "this text is not a store\n"})
        assert not machine.punch().view_shown

    def test_an_unreadable_store_is_kept_as_it_was(self) -> None:
        machine = _Machine(files={_STORE_PATH: "this text is not a store\n"})
        machine.punch()
        assert machine.files[_STORE_PATH] == "this text is not a store\n"


class TestPullLoginAndLogoutNeverWriteTheDemo:
    """Guards: they pass at their first run, and hold after the first run is built."""

    def test_a_pull_with_no_store_file_stores_the_task_lists_of_the_account(self) -> None:
        machine = _Machine(google=["l1", "l2"])
        machine.pull()
        assert machine.stored() == ["l1", "l2"]

    def test_a_pull_of_an_account_with_no_task_list_stores_none(self) -> None:
        machine = _Machine()
        machine.pull()
        assert machine.stored() == []

    def test_a_login_with_no_client_file_writes_no_store(self) -> None:
        machine = _Machine()

        def no_loopback() -> tuple[int, Wait]:
            raise AssertionError("no loopback is opened")

        run_login(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=machine.read_text,
            open_loopback=no_loopback,
            opens_browser=False,
            wait_seconds=0,
            open_browser=lambda url: None,
            post_form=lambda url, data: {},
            get_json=lambda url, bearer: {},
            write_token=machine.write_text,
            remove_token=machine.remove_text,
            now=lambda: _NOW,
            rand=lambda size: "r" * size,
            out=lambda line: None,
        )
        assert _STORE_PATH not in machine.files

    def test_the_steps_of_the_client_file_are_still_the_login_alone(self) -> None:
        said: list[str] = []
        machine = _Machine()
        run_login(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=machine.read_text,
            open_loopback=lambda: (0, lambda timeout: {}),
            opens_browser=False,
            wait_seconds=0,
            open_browser=lambda url: None,
            post_form=lambda url, data: {},
            get_json=lambda url, bearer: {},
            write_token=machine.write_text,
            remove_token=machine.remove_text,
            now=lambda: _NOW,
            rand=lambda size: "r" * size,
            out=said.append,
        )
        assert said == setup_steps(_CLIENT_PATH)

    def test_a_logout_writes_no_store(self) -> None:
        machine = _Machine(files={_TOKEN_PATH: _TOKEN_TEXT})
        disconnect_account(
            token_path=_TOKEN_PATH,
            read_text=machine.read_text,
            post_form=lambda url, data: {},
            remove_token=machine.remove_text,
            out=lambda line: None,
        )
        assert _STORE_PATH not in machine.files


@_FIRST_RUN
class TestAPullReplacesTheDemoByTheTaskListsOfTheAccount:
    def test_the_demo_is_gone_after_the_pull(self) -> None:
        machine = _Machine(google=["l1", "l2"])
        machine.punch()
        machine.pull()
        assert machine.stored() == ["l1", "l2"]

    def test_an_account_with_no_task_list_leaves_none(self) -> None:
        machine = _Machine()
        machine.punch()
        machine.pull()
        assert machine.stored() == []

    def test_the_next_run_shows_the_task_lists_of_the_account(self) -> None:
        machine = _Machine(google=["l1"])
        machine.punch()
        machine.pull()
        assert machine.punch().lists == "> google l1"
