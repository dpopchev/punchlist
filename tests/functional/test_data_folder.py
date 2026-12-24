"""The criterion of U-0008: the store is kept under the data folder of the user.

Through the runs of pull and the overview, never main(); every effect is a fake over invented data
held in memory, so no test reaches Google, opens a browser or binds a port. The paths each run is
given are those of get_settings(), as main() gives them.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from punchlist.config import Settings, get_settings
from punchlist.overview import run as run_overview
from punchlist.pull import run as run_pull
from punchlist.store import Store, load_store, store_to_text
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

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

    def pull(self, settings: Settings) -> int:
        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            return {}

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

    def overview(self, settings: Settings) -> None:
        run_overview(
            lambda: load_store(settings.store_path, read_text=self.read_text),
            store_exists=lambda: settings.store_path in self.files,
            save=lambda store: self.write_text(settings.store_path, store_to_text(store)),
            token_is_stored=lambda: settings.token_path in self.files,
            show=lambda store, sync: None,
            out=self.lines.append,
        )


def _connected(settings: Settings) -> _Machine:
    """A machine holding a client file, a token and a store at the paths of the settings."""
    return _Machine(
        files={
            settings.client_path: _CLIENT_TEXT,
            settings.token_path: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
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
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    for variable in (
        "PUNCHLIST_CONFIG_FILE",
        "PUNCHLIST_CLIENT_PATH",
        "PUNCHLIST_TOKEN_PATH",
        "PUNCHLIST_STORE_PATH",
    ):
        monkeypatch.delenv(variable, raising=False)
    get_settings.cache_clear()


class TestWithTheDataFolderSetToAnAbsolutePath:
    def test_pull_writes_the_store_under_the_data_folder(self, tmp_path: Path) -> None:
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [tmp_path / "data" / "punchlist" / "store.json"]

    def test_the_overview_reads_the_store_under_the_data_folder(self, tmp_path: Path) -> None:
        held = tmp_path / "data" / "punchlist" / "store.json"
        machine = _Machine(files={held: store_to_text(Store())})
        machine.overview(get_settings())
        assert machine.reads == [held]

    def test_the_first_run_writes_the_demo_under_the_data_folder(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.overview(get_settings())
        assert machine.writes == [tmp_path / "data" / "punchlist" / "store.json"]

    def test_pull_does_not_write_the_store_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert tmp_path / "state" / "punchlist" / "store.json" not in machine.writes

    def test_the_overview_does_not_read_a_store_left_under_the_state_folder(
        self, tmp_path: Path
    ) -> None:
        left = tmp_path / "state" / "punchlist" / "store.json"
        held = tmp_path / "data" / "punchlist" / "store.json"
        machine = _Machine(files={left: store_to_text(Store()), held: store_to_text(Store())})
        machine.overview(get_settings())
        assert machine.reads == [held]

    def test_the_token_is_read_under_the_state_folder(self, tmp_path: Path) -> None:
        machine = _Machine()
        machine.pull(get_settings())
        assert machine.reads == [tmp_path / "state" / "punchlist" / "token.json"]


class TestWithTheDataFolderUnsetEmptyOrRelative:
    @pytest.fixture(params=["unset", "empty", "relative"])
    def data_folder(self, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
        if request.param == "unset":
            monkeypatch.delenv("XDG_DATA_HOME")
        else:
            monkeypatch.setenv("XDG_DATA_HOME", "" if request.param == "empty" else "relative/x")

    @pytest.mark.usefixtures("data_folder")
    def test_pull_writes_the_store_under_dot_local_share(self, tmp_path: Path) -> None:
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [
            tmp_path / "home" / ".local" / "share" / "punchlist" / "store.json"
        ]


class TestWithTheVariableOfTheStorePath:
    def test_pull_writes_the_store_the_variable_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_STORE_PATH", str(tmp_path / "mine" / "s.json"))
        machine = _connected(get_settings())
        machine.pull(get_settings())
        assert machine.writes == [tmp_path / "mine" / "s.json"]
