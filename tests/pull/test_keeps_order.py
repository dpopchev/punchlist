"""The run of the pull keeps the order of the task lists the store holds -- every effect a fake."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.pull import run
from punchlist.store import Store, StoredList, store_from_text, store_to_text
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_CLIENT_PATH = Path("client.json")
_TOKEN_PATH = Path("token.json")
_STORE_PATH = Path("store.json")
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


def _held(*ids: str) -> str:
    """The text of a store that holds one empty task list per id, in that order."""
    return store_to_text(Store(tuple(StoredList(TaskList(i, i, ""), ()) for i in ids)))


class Pull:
    """One run of the pull over fakes: the held store text, the ids Google gives, what it wrote."""

    def __init__(self, held: str | None, *google: str) -> None:
        self.files = {
            _CLIENT_PATH: _CLIENT_TEXT,
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
        }
        if held is not None:
            self.files[_STORE_PATH] = held
        self.google = google
        self.lines: list[str] = []
        self.writes: list[str] = []
        self.status = self._run()

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        raise AssertionError("no renewal is expected")

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        path = url.split("?")[0].removeprefix("http://api.example")
        if path.endswith("/users/@me/lists"):
            return {"items": [{"id": i, "title": i} for i in self.google]}
        return {"items": []}

    def _run(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            write_text=lambda path, text: self.writes.append(text),
            now=lambda: _NOW,
            out=self.lines.append,
        )

    def written(self) -> list[str]:
        """The ids of the task lists of the one store written, in its order."""
        return [stored.task_list.id for stored in store_from_text(self.writes[0]).lists]


class TestAStoreThatHoldsTheTaskListsInTheOrderOfTheUser:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(_held("b", "c", "a"), "a", "b", "d")

    def test_the_status_is_zero(self, pull: Pull) -> None:
        assert pull.status == 0

    def test_the_store_written_keeps_the_places_and_puts_the_new_one_last(self, pull: Pull) -> None:
        assert pull.written() == ["b", "a", "d"]

    def test_the_counts_line_is_that_of_the_store_written(self, pull: Pull) -> None:
        assert pull.lines == ["Stored 3 task lists and 0 tasks."]


class TestAStoreFileThatHoldsNoStore:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull("this text is not a store\n", "b", "a")

    def test_the_status_is_zero(self, pull: Pull) -> None:
        assert pull.status == 0

    def test_the_store_written_is_in_the_order_google_gives(self, pull: Pull) -> None:
        assert pull.written() == ["b", "a"]


def test_a_missing_store_file_is_written_in_the_order_google_gives() -> None:
    assert Pull(None, "b", "a").written() == ["b", "a"]
