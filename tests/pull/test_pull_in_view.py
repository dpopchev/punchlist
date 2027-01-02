"""The pull as the view is given it: its end as one row and the store and the reading to draw.

Every effect is a fake over invented data; no address is reached. The files are a dictionary by
path, so another punch that changes the store while Google answers is a change of it.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.http_json import HttpError
from punchlist.pull import conflict_line, pull_in_view, run
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    store_to_text,
    with_retitled_task,
)
from punchlist.sync import Synced
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_CLIENT, _TOKEN, _STORE = Path("client.json"), Path("token.json"), Path("store.json")
_READING = Path("store.google.json")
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
_ROW = 78  # the cells of the row under the columns in a terminal 80 wide
_KEPT = "Nothing pulled, the store is as it was: "


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA, _BRAVO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_AS_PULLED = _google(_ALPHA, _BRAVO)
_HELD = with_retitled_task(pulled_store(Store(), _AS_PULLED), 0, 0, "Alpha here")
_ELSEWHERE = with_retitled_task(_HELD, 0, 1, "Bravo elsewhere")
_BRAVO_THERE = _google(_ALPHA, replace(_BRAVO, title="Bravo at Google"))
_ALPHA_THERE = _google(replace(_ALPHA, title="Alpha at Google"), _BRAVO)


class _Machine:
    """The files of a machine and the effects of a pull over them; `requests` counts the reads and
    `before_answer` is called ahead of each answer."""

    def __init__(self, google: Store = _BRAVO_THERE, held: str | None = None) -> None:
        self.google = google
        self.files = {
            _TOKEN: token_to_text(Token("access-1", "refresh-1", 60.0)),
            _CLIENT: _CLIENT_TEXT,
            _STORE: store_to_text(_HELD) if held is None else held,
        }
        self.requests = 0
        self.before_answer: Callable[[], object] = lambda: None
        self.save_error: OSError | None = None
        self.now = 0.0

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        self.requests += 1
        self.before_answer()
        if "/users/@me/lists" in url:
            return {"items": [{"id": "l1", "title": "Errands"}]}
        return {"items": [task_to_json(task) for task in self.google.lists[0].tasks]}

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        raise HttpError(400, "no", error_name="invalid_grant")

    def _write_text(self, path: Path, text: str) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.files[path] = text

    def _keep_reading(self, read: Store | None) -> None:
        self.files.pop(_READING, None)
        if read is not None:
            self.files[_READING] = store_to_text(read)

    def pull(self) -> Synced:
        """The end of the pull of the view."""
        return pull_in_view(
            client_path=_CLIENT,
            token_path=_TOKEN,
            store_path=_STORE,
            api_url="http://api.example/tasks/v1",
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=self._write_text,
            remove_token=lambda path: None,
            write_text=self._write_text,
            now=lambda: self.now,
            keep_reading=self._keep_reading,
        )

    def command(self) -> list[str]:
        """The lines of `punch pull` over the same files."""
        lines: list[str] = []
        run(
            client_path=_CLIENT,
            token_path=_TOKEN,
            store_path=_STORE,
            api_url="http://api.example/tasks/v1",
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=self._write_text,
            remove_token=lambda path: None,
            write_text=self._write_text,
            now=lambda: self.now,
            out=lines.append,
            keep_reading=self._keep_reading,
        )
        return lines

    def store(self) -> Store:
        """The store the file holds."""
        return store_from_text(self.files[_STORE])


def _fails(error: Exception) -> Callable[[], object]:
    """What is called ahead of an answer that never comes."""

    def fail() -> None:
        raise error

    return fail


class TestAPullThatStores:
    def test_the_row_is_the_line_of_the_command(self) -> None:
        assert [_Machine().pull().line] == _Machine().command()

    def test_the_store_given_is_the_one_saved(self) -> None:
        machine = _Machine()
        assert machine.pull().store == machine.store()

    def test_no_reading_is_given(self) -> None:
        assert _Machine().pull().reading is None


class TestAPullWithNothingNewAtGoogle:
    def test_the_row_says_so_with_the_count_of_the_changes_kept(self) -> None:
        assert _Machine(_AS_PULLED).pull() == Synced(
            "Nothing new at Google; 1 change made on this machine is kept.", _HELD
        )


class TestAPullThatMeetsAConflict:
    def test_the_store_held_and_what_google_lists_are_given(self) -> None:
        assert _Machine(_ALPHA_THERE).pull() == Synced("Nothing pulled.", _HELD, _ALPHA_THERE)

    def test_the_store_file_is_as_it_was(self) -> None:
        machine = _Machine(_ALPHA_THERE)
        machine.pull()
        assert machine.store() == _HELD

    def test_what_google_lists_is_kept_beside_it(self) -> None:
        machine = _Machine(_ALPHA_THERE)
        machine.pull()
        assert store_from_text(machine.files[_READING]) == _ALPHA_THERE

    def test_the_command_still_prints_its_long_line(self) -> None:
        assert _Machine(_ALPHA_THERE).command()[-1] == conflict_line(1)


@dataclass(frozen=True)
class _Failure:
    """A pull that stores nothing: how it is set up, and its row."""

    set_up: Callable[[_Machine], object]
    row: str


def _setting(name: str, value: object) -> Callable[[_Machine], object]:
    return lambda machine: setattr(machine, name, value)


_FAILURES = {
    "no login": _Failure(
        lambda machine: machine.files.pop(_TOKEN), "No login is stored. Run punch login first."
    ),
    "no client file": _Failure(
        lambda machine: machine.files.pop(_CLIENT),
        "The client file is missing or unusable. Run punch login to make one.",
    ),
    "a renewal refused": _Failure(
        _setting("now", 99.0),
        "The login is needed again: Google refused to renew it. Run punch login.",
    ),
    "a refusal": _Failure(
        _setting("before_answer", _fails(HttpError(500, "boom"))), f"{_KEPT}HTTP 500: boom."
    ),
    "a store that cannot be written": _Failure(
        _setting("save_error", PermissionError("denied")), f"{_KEPT}denied."
    ),
    "a store file that holds no store": _Failure(
        lambda machine: machine.files.update({_STORE: "no store"}),
        f"{_KEPT}the store is not JSON.",
    ),
}


@pytest.mark.parametrize("failure", _FAILURES.values(), ids=list(_FAILURES))
class TestAPullThatFails:
    def test_the_row_says_so_and_no_store_is_given(self, failure: _Failure) -> None:
        machine = _Machine()
        failure.set_up(machine)
        assert machine.pull() == Synced(failure.row)

    def test_the_store_file_is_as_it_was(self, failure: _Failure) -> None:
        machine = _Machine()
        failure.set_up(machine)
        before = machine.files[_STORE]
        machine.pull()
        assert machine.files[_STORE] == before


class TestADemoChangedHere:
    def test_the_row_says_how_many_changes_would_be_lost_and_how_to_pull(self) -> None:
        demo = store_to_text(with_retitled_task(demo_store(), 0, 0, "Mine"))
        assert _Machine(held=demo).pull() == Synced(
            "Nothing pulled, 1 change here would be lost: q, then punch pull --force."
        )

    def test_google_is_not_read(self) -> None:
        machine = _Machine(held=store_to_text(with_retitled_task(demo_store(), 0, 0, "Mine")))
        machine.pull()
        assert machine.requests == 0


class TestAnotherPunchThatChangesTheStoreMeanwhile:
    @pytest.fixture(params=[_BRAVO_THERE, _AS_PULLED, _ALPHA_THERE])
    def machine(self, request: pytest.FixtureRequest) -> _Machine:
        """A machine whose store file is changed while Google answers, whatever Google lists."""
        machine = _Machine(request.param)
        machine.files[_READING] = store_to_text(_ALPHA_THERE)
        machine.before_answer = lambda: machine.files.update({_STORE: store_to_text(_ELSEWHERE)})
        return machine

    def test_its_store_and_the_reading_beside_it_are_given(self, machine: _Machine) -> None:
        assert machine.pull() == Synced(
            "The store was changed by another punch meanwhile, nothing pulled: gl again.",
            _ELSEWHERE,
            _ALPHA_THERE,
        )

    def test_the_store_file_keeps_its_change(self, machine: _Machine) -> None:
        machine.pull()
        assert machine.store() == _ELSEWHERE


def test_a_row_of_counts_up_to_three_digits_fits_a_terminal_80_wide() -> None:
    tasks = tuple(_task(f"t{number}", f"Task {number}", f"{number:04}") for number in range(300))
    held = pulled_store(Store(), _google(*tasks))
    for row in range(123):
        held = with_retitled_task(held, 0, row, "Here")
    machine = _Machine(_google(*tasks, _BRAVO), store_to_text(held))
    assert len(machine.pull().line) <= _ROW
