"""The fake of the push that the tests of the run share: the files, the wiring of the run, and the
record of what was sent, saved and printed.

What Google answers differs from file to file, so a file subclasses `FakePush` with its own
`_get_json`, `_answer` and the arguments it takes, sets what those read, and calls the base
`__init__` last, which runs the push.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from punchlist.http_json import HttpError, WriteMethod
from punchlist.push import run
from punchlist.store import Store

API = "http://api.example/tasks/v1"
NOW = 1000.0
CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "id-1",
            "client_secret": "secret-1",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
CLIENT_PATH = Path("client.json")
TOKEN_PATH = Path("token.json")
STORE_PATH = Path("store.json")


@dataclass(frozen=True)
class Sent:
    """One request that writes, as the fake of the sending was given it."""

    method: WriteMethod
    url: str
    body: Mapping[str, object]
    bearer: str = field(default="", compare=False)


class FakePush:
    """One run of the push over fakes.

    The files are given; the write numbered `failing_write`, counted from 1, raises HttpError 500;
    the saving keeps each store, or raises `save_error`; `kept` holds each reading given to be kept,
    None for one to be dropped, with the count of the requests sent before it, unless `keep_error`
    is raised. A subclass answers the reads and the writes.
    """

    def __init__(
        self,
        files: dict[Path, str],
        *,
        failing_write: int | None = None,
        save_error: Exception | None = None,
        dry_run: bool = False,
        keep_error: Exception | None = None,
    ) -> None:
        self.files = files
        self.failing_write = failing_write
        self.save_error = save_error
        self.keep_error = keep_error
        self.lines: list[str] = []
        self.sent: list[Sent] = []
        self.saved: list[Store] = []
        self.kept: list[tuple[Store | None, int]] = []
        self.status = run(
            client_path=CLIENT_PATH,
            token_path=TOKEN_PATH,
            store_path=STORE_PATH,
            api_url=API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            send_json=self._send_json,
            write_token=self._write_text,
            remove_token=self._remove_text,
            save=self._save,
            now=lambda: NOW,
            out=self.lines.append,
            dry_run=dry_run,
            keep_reading=self._keep_reading,
        )

    @property
    def last_store(self) -> Store:
        """The store as it was saved last."""
        return self.saved[-1]

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        raise NotImplementedError

    def _answer(
        self, method: WriteMethod, url: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        raise NotImplementedError

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        self.sent.append(Sent(method, url, body, bearer))
        if len(self.sent) == self.failing_write:
            raise HttpError(500, "Backend Error")
        return self._answer(method, url, body)

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        return {}

    def _keep_reading(self, read: Store | None) -> None:
        if self.keep_error is not None:
            raise self.keep_error
        self.kept.append((read, len(self.sent)))

    def _save(self, store: Store) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(store)

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def _remove_text(self, path: Path) -> None:
        self.files.pop(path, None)
