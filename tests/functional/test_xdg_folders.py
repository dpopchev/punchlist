"""The criterion of S-0011: the client file, the token and the store are found under the config
and state folders of the user.

Through the runs of login, pull and the overview, never main(); every effect is a fake over
invented data, so no test reaches Google, opens a browser or binds a port. The paths each run is
given are those of get_settings(), as main() gives them.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from gtasks.config import Settings, get_settings
from gtasks.login import run as run_login
from gtasks.overview import run as run_overview
from gtasks.pull import run as run_pull
from gtasks.store import Store, load_store, store_to_text
from gtasks.token import Token, token_to_text

pytestmark = pytest.mark.functional

# Until S-0011 lands, each Task removes the mark of what it makes true.
_NEEDS_CONFIG_FOLDER = pytest.mark.xfail(
    strict=True, reason="S-0011: the client file is not yet found under the config folder"
)
_NEEDS_STATE_FOLDER = pytest.mark.xfail(
    strict=True, reason="S-0011: the token and the store are not yet found under the state folder"
)

_NOW = 1000.0
_API = "http://api.example/tasks/v1"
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
_LISTS = {"items": [{"id": "l1", "title": "Home"}]}
_TASKS = {"items": [{"id": "t1", "title": "one"}]}


@dataclass
class _Machine:
    """One machine: its files, and the paths its runs read and wrote."""

    files: dict[Path, str] = field(default_factory=dict)
    reads: list[Path] = field(default_factory=list)
    writes: list[Path] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    def read_text(self, path: Path) -> str:
        self.reads.append(path)
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def write_text(self, path: Path, text: str) -> None:
        self.writes.append(path)
        self.files[path] = text

    def login(self, settings: Settings) -> int:
        def refuse(*args: object) -> object:
            raise AssertionError("no loopback, browser or request is expected")

        return run_login(
            client_path=settings.client_path,
            token_path=settings.token_path,
            read_text=self.read_text,
            open_loopback=refuse,  # type: ignore[arg-type]
            opens_browser=False,
            wait_seconds=1.0,
            open_browser=refuse,
            post_form=refuse,  # type: ignore[arg-type]
            get_json=lambda url, bearer: _LISTS,
            write_token=self.write_text,
            remove_token=lambda path: None,
            now=lambda: _NOW,
            rand=lambda size: "r" * size,
            out=self.lines.append,
        )

    def pull(self, settings: Settings, renewed: Mapping[str, object] | None = None) -> int:
        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            return dict(renewed or {})

        def get_json(url: str, bearer: str) -> dict[str, object]:
            return dict(_LISTS if url.endswith("/lists") else _TASKS)

        return run_pull(
            client_path=settings.client_path,
            token_path=settings.token_path,
            store_path=settings.store_path,
            api_url=_API,
            read_text=self.read_text,
            post_form=post_form,
            get_json=get_json,
            write_token=self.write_text,
            remove_token=lambda path: None,
            write_text=self.write_text,
            now=lambda: _NOW,
            out=self.lines.append,
        )

    def overview(self, settings: Settings) -> list[Store]:
        shown: list[Store] = []
        run_overview(
            lambda: load_store(settings.store_path, read_text=self.read_text),
            show=shown.append,
            out=self.lines.append,
        )
        return shown


def _connected(settings: Settings, expires_at: float = _NOW + 60) -> _Machine:
    """A machine holding a client file, a token and a store at the paths of the settings."""
    return _Machine(
        files={
            settings.client_path: _CLIENT_TEXT,
            settings.token_path: token_to_text(Token("access-1", "refresh-1", expires_at)),
            settings.store_path: store_to_text(Store()),
        }
    )


@pytest.fixture(autouse=True)
def _folders(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    for variable in (
        "GTASKS_CONFIG_FILE",
        "GTASKS_CLIENT_PATH",
        "GTASKS_TOKEN_PATH",
        "GTASKS_STORE_PATH",
    ):
        monkeypatch.delenv(variable, raising=False)
    get_settings.cache_clear()


class TestUnderTheFoldersTheUserSet:
    @_NEEDS_CONFIG_FOLDER
    def test_login_reads_the_client_file_under_the_config_folder(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.login(get_settings())
        assert machine.reads == [tmp_path / "config" / "gtasks" / "client.json"]

    @_NEEDS_STATE_FOLDER
    def test_pull_reads_the_token_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.pull(get_settings())
        assert machine.reads == [tmp_path / "state" / "gtasks" / "token.json"]

    @_NEEDS_STATE_FOLDER
    def test_pull_writes_the_store_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [tmp_path / "state" / "gtasks" / "store.json"]

    @_NEEDS_STATE_FOLDER
    def test_pull_writes_the_renewed_token_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _connected(get_settings(), expires_at=_NOW - 1)
        machine.pull(get_settings(), renewed={"access_token": "access-2", "expires_in": 3600})
        assert tmp_path / "state" / "gtasks" / "token.json" in machine.writes

    @_NEEDS_STATE_FOLDER
    def test_the_overview_reads_the_store_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.overview(get_settings())
        assert machine.reads == [tmp_path / "state" / "gtasks" / "store.json"]


class TestWithNeitherVariableSetOrWithOneSetToNothing:
    @pytest.fixture(params=["unset", "empty", "relative"])
    def home_folders(self, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
        for variable in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):
            if request.param == "unset":
                monkeypatch.delenv(variable)
            else:
                monkeypatch.setenv(variable, "" if request.param == "empty" else "relative/folder")

    @_NEEDS_CONFIG_FOLDER
    @pytest.mark.usefixtures("home_folders")
    def test_login_reads_the_client_file_under_dot_config(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.login(get_settings())
        assert machine.reads == [tmp_path / "home" / ".config" / "gtasks" / "client.json"]

    @_NEEDS_STATE_FOLDER
    @pytest.mark.usefixtures("home_folders")
    def test_pull_reads_the_token_under_dot_local_state(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.pull(get_settings())
        assert machine.reads == [tmp_path / "home" / ".local" / "state" / "gtasks" / "token.json"]

    @_NEEDS_STATE_FOLDER
    @pytest.mark.usefixtures("home_folders")
    def test_pull_writes_the_store_under_dot_local_state(self, tmp_path: Path) -> None:
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [tmp_path / "home" / ".local" / "state" / "gtasks" / "store.json"]


class TestWithAVariableForEachPath:
    def test_login_reads_the_client_file_the_variable_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GTASKS_CLIENT_PATH", str(tmp_path / "mine" / "c.json"))
        machine = _Machine()
        machine.login(get_settings())
        assert machine.reads == [tmp_path / "mine" / "c.json"]

    def test_pull_reads_the_token_the_variable_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GTASKS_TOKEN_PATH", str(tmp_path / "mine" / "t.json"))
        machine = _Machine()
        machine.pull(get_settings())
        assert machine.reads == [tmp_path / "mine" / "t.json"]

    def test_pull_writes_the_store_the_variable_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GTASKS_STORE_PATH", str(tmp_path / "mine" / "s.json"))
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [tmp_path / "mine" / "s.json"]
