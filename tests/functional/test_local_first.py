"""The criterion of S-0013: punch opens its view with no login and nothing pulled, and the view
says that no sync is set up -- over a store file that holds no task list, since with no store file
the first run shows the demo (S-0018).

Through the run of the overview and the test driver of Textual, never main(); every effect is a
fake over invented data, so no test reaches Google, opens a browser or reads a client file.
"""

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from textual.widgets import Static

from punchlist.client import setup_steps
from punchlist.http_json import HttpError
from punchlist.login import run as run_login
from punchlist.loopback import Wait
from punchlist.overview import run
from punchlist.pull import run as run_pull
from punchlist.store import Store
from punchlist.sync import Sync
from punchlist.token import Token, token_to_text
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_STEPS = setup_steps(Path("client.json"))
_FIRST_STEP = _STEPS[0]


class _Opened:
    """One run of punch over a store file of no task list: what the view showed, what was said."""

    def __init__(self, *, token_stored: bool) -> None:
        self._seen: dict[str, str] = {}
        self.view_status: int | None = None
        self.said: list[str] = []
        self.status = run(
            lambda: Store(),
            store_exists=lambda: True,
            save=self._no_save,
            token_is_stored=lambda: token_stored,
            show=self._show,
            out=self.said.append,
        )

    def _no_save(self, store: Store) -> None:
        raise AssertionError("a store file that exists is never saved at the first run")

    def column(self, name: str) -> str:
        """The text of the column or the line `name` shows; fails when no view was opened."""
        if not self._seen:
            raise AssertionError("the view was not opened")
        return self._seen[name]

    def _show(self, store: Store, sync: Sync) -> None:
        async def drive() -> None:
            app = ViewApp(store, sync, lambda store: None, lambda: "new")
            async with app.run_test() as pilot:
                await pilot.pause()
                for name in ("lists", "tasks", "detail", "sync"):
                    self._seen[name] = str(app.query_one(f"#{name}", Static).render())
                await pilot.press("q")
                await pilot.pause()
                self.view_status = app.return_code

        asyncio.run(drive())


class TestWithAStoreOfNoTaskListAndNoToken:
    @pytest.fixture
    def opened(self) -> _Opened:
        return _Opened(token_stored=False)

    def test_the_lists_column_is_empty(self, opened: _Opened) -> None:
        assert opened.column("lists") == ""

    def test_the_tasks_column_is_empty(self, opened: _Opened) -> None:
        assert opened.column("tasks") == ""

    def test_the_detail_column_is_empty(self, opened: _Opened) -> None:
        assert opened.column("detail") == ""

    def test_q_leaves_the_view_with_0(self, opened: _Opened) -> None:
        assert opened.view_status == 0

    def test_punch_exits_with_0(self, opened: _Opened) -> None:
        assert opened.status == 0

    def test_no_line_is_said_on_the_console(self, opened: _Opened) -> None:
        assert opened.said == []

    def test_the_view_does_not_ask_for_a_pull_or_a_login(self, opened: _Opened) -> None:
        assert "punch" not in opened.column("sync")

    def test_the_view_says_it_is_local_only_and_no_sync_is_set_up(self, opened: _Opened) -> None:
        assert opened.column("sync") == "Local only: no sync is set up."

    def test_the_view_prints_no_setup_step(self, opened: _Opened) -> None:
        assert _FIRST_STEP not in opened.column("sync")


class TestWithAStoreOfNoTaskListAndAToken:
    @pytest.fixture
    def opened(self) -> _Opened:
        return _Opened(token_stored=True)

    def test_the_view_names_google_tasks_as_the_sync(self, opened: _Opened) -> None:
        assert opened.column("sync") == "Sync: Google Tasks."

    def test_the_columns_are_empty_all_the_same(self, opened: _Opened) -> None:
        columns = (opened.column("lists"), opened.column("tasks"), opened.column("detail"))
        assert columns == ("", "", "")

    def test_q_leaves_the_view_with_0(self, opened: _Opened) -> None:
        assert opened.view_status == 0


_NOW = 1000.0
_TOKEN_PATH = Path("token.json")


@dataclass
class _PullWithNoClient:
    """One run of punch pull with a token stored and no client file; no request can be sent."""

    lines: list[str] = field(default_factory=list)
    status: int = -1

    def __post_init__(self) -> None:
        files = {_TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60))}

        def read_text(path: Path) -> str:
            if path not in files:
                raise FileNotFoundError(path)
            return files[path]

        def no_post(url: str, form: Mapping[str, str]) -> dict[str, object]:
            raise HttpError(500, "no request is sent")

        def no_get(url: str, bearer: str) -> dict[str, object]:
            raise HttpError(500, "no request is sent")

        self.status = run_pull(
            client_path=Path("client.json"),
            token_path=_TOKEN_PATH,
            store_path=Path("store.json"),
            api_url="http://api.example/tasks/v1",
            read_text=read_text,
            post_form=no_post,
            get_json=no_get,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            write_text=lambda path, text: None,
            now=lambda: _NOW,
            out=self.lines.append,
        )


class TestPunchPullWithNoClientFile:
    @pytest.fixture
    def pull(self) -> _PullWithNoClient:
        return _PullWithNoClient()

    def test_no_setup_step_is_printed(self, pull: _PullWithNoClient) -> None:
        assert not set(_STEPS[:5]) & set(pull.lines)

    def test_the_status_is_1(self, pull: _PullWithNoClient) -> None:
        assert pull.status == 1


class TestPunchLoginWithATokenAndNoClientFile:
    """The login alone gives the setup steps the line of the pull points at."""

    @pytest.fixture
    def lines(self) -> list[str]:
        said: list[str] = []
        files = {_TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60))}

        def read_text(path: Path) -> str:
            if path not in files:
                raise FileNotFoundError(path)
            return files[path]

        def no_post(url: str, form: Mapping[str, str]) -> dict[str, object]:
            raise HttpError(500, "no request is sent")

        def no_get(url: str, bearer: str) -> dict[str, object]:
            raise HttpError(500, "no request is sent")

        def no_loopback() -> tuple[int, Wait]:
            raise AssertionError("no loopback is opened")

        run_login(
            client_path=Path("client.json"),
            token_path=_TOKEN_PATH,
            read_text=read_text,
            open_loopback=no_loopback,
            opens_browser=False,
            wait_seconds=0,
            open_browser=lambda url: None,
            post_form=no_post,
            get_json=no_get,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            now=lambda: _NOW,
            rand=lambda size: "r" * size,
            out=said.append,
        )
        return said

    def test_the_setup_steps_are_given(self, lines: list[str]) -> None:
        assert lines == _STEPS
