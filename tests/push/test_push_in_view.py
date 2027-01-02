"""The push as the view is given it: what it asks about first, and its end as one row and the store.

Every effect is a fake over invented data; no address is reached. The files are a dictionary by
path, so another punch that changes the store while Google answers is a change of it.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from http.client import RemoteDisconnected
from pathlib import Path

import pytest
from push_fake import API, CLIENT_PATH, CLIENT_TEXT, NOW, STORE_PATH, TOKEN_PATH
from push_tasks import invented_task

from punchlist.demo import demo_store
from punchlist.http_json import HttpError, WriteMethod
from punchlist.push import push_in_view, push_question
from punchlist.status import status_lines
from punchlist.store import (
    Store,
    StoredList,
    local_changes,
    pulled_store,
    store_from_text,
    store_to_text,
    with_added_task,
    with_indented_task,
    with_outdented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_task,
)
from punchlist.sync import PushQuestion, Synced
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_READING = Path("store.google.json")
_ROW = 78  # the cells of the row under the columns in a terminal 80 wide
_KEPT = "Nothing pushed, the store is as it was: "

_ALPHA, _BRAVO, _CHARLIE = (
    invented_task("a", "Alpha", "1"),
    invented_task("b", "Bravo", "2"),
    invented_task("c", "Charlie", "3"),
)


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_LISTED = _google(_ALPHA, _BRAVO, _CHARLIE)
_PULLED = pulled_store(Store(), _LISTED)
_HELD = with_removed_task(
    with_retitled_task(
        with_added_task(_PULLED, 0, 0, title="Delta", task_id="local-d", below=True),
        0,
        0,
        "Alpha here",
    ),
    0,
    3,
)
_ELSEWHERE = with_retitled_task(_HELD, 0, 2, "Bravo elsewhere")
# A task made a subtask and a top-level task again: changes to list, and no request to send.
_SETTLED_ALONE = with_outdented_task(with_indented_task(_PULLED, 0, 1), 0, 1)


class _Machine:
    """The files of a machine and the effects of a push over them: `asked` holds the address of
    each read, `sent` the method of each write, `before_answer`, `before_write` and `before_drop`
    are called ahead of each read, each write and the dropping of the reading, and the save
    numbered `failing_save`, counted from 1, raises."""

    def __init__(self, held: Store = _HELD, google: Store = _LISTED) -> None:
        self.held = held
        self.google = google
        self.files = {
            TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", NOW + 60)),
            CLIENT_PATH: CLIENT_TEXT,
            STORE_PATH: store_to_text(held),
        }
        self.asked: list[str] = []
        self.sent: list[WriteMethod] = []
        self.before_answer: Callable[[], object] = lambda: None
        self.before_write: Callable[[], object] = lambda: None
        self.before_drop: Callable[[], object] = lambda: None
        self.saves = 0
        self.failing_save: int | None = None
        self.now = NOW

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        self.asked.append(url)
        self.before_answer()
        first = {"id": "l1", "title": "Errands"}
        if url.endswith("/@default"):
            return first
        if "/users/@me/lists" in url:
            return {"items": [first]}
        return {"items": [task_to_json(task) for task in self.google.lists[0].tasks]}

    def _send_json(
        self, method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
    ) -> Mapping[str, object]:
        self.sent.append(method)
        self.before_write()
        if method is WriteMethod.POST:
            return task_to_json(invented_task("made-1", str(body["title"]), "15"))
        held = {task.id: task_to_json(task) for task in self.google.lists[0].tasks}
        return {**held[url.rpartition("/")[2]], **body}

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        raise HttpError(400, "no", error_name="invalid_grant")

    def _write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def _save(self, store: Store) -> None:
        self.saves += 1
        if self.saves == self.failing_save:
            raise PermissionError("denied")
        self.files[STORE_PATH] = store_to_text(store)

    def _keep_reading(self, read: Store | None) -> None:
        self.before_drop()
        self.files.pop(_READING, None)

    def question(self) -> PushQuestion | str:
        """What the push asks about the store shown."""
        return push_question(
            self.held, client_path=CLIENT_PATH, token_path=TOKEN_PATH, read_text=self._read_text
        )

    def push(self) -> Synced:
        """The end of the push of the store shown."""
        return push_in_view(
            self.held,
            client_path=CLIENT_PATH,
            token_path=TOKEN_PATH,
            store_path=STORE_PATH,
            api_url=API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            send_json=self._send_json,
            write_token=self._write_text,
            remove_token=lambda path: None,
            save=self._save,
            now=lambda: self.now,
            keep_reading=self._keep_reading,
        )

    def store(self) -> Store:
        """The store the file holds."""
        return store_from_text(self.files[STORE_PATH])


def _write_raises(error: Exception, number: int = 2) -> Callable[[_Machine], object]:
    """Sets a machine up so that the write of that number gets no answer but the error."""

    def set_up(machine: _Machine) -> None:
        def fail() -> None:
            if len(machine.sent) == number:
                raise error

        machine.before_write = fail

    return set_up


_FROZEN = replace(_BRAVO, status=TaskStatus.COMPLETED, hidden=True)
_MOVED_FROZEN = replace(
    _PULLED,
    lists=(
        replace(
            pulled_store(Store(), _google(_ALPHA, _FROZEN)).lists[0],
            tasks=(_ALPHA, replace(_FROZEN, position="9")),
        ),
    ),
)


class TestTheQuestion:
    def test_it_holds_the_lines_of_punch_status(self) -> None:
        assert _Machine().question() == PushQuestion(tuple(status_lines(_HELD)))

    @pytest.mark.parametrize(
        ("held", "row"),
        [
            (_PULLED, "No change since the last pull."),
            (demo_store(), "Nothing pushed: this store was never pulled. Press gl first."),
            (
                _MOVED_FROZEN,
                "Nothing pushed: Google moves no task both done and hidden: Bravo.",
            ),
        ],
        ids=["no change", "the demo", "a move Google refuses"],
    )
    def test_with_nothing_to_ask_it_is_the_row_that_says_why(self, held: Store, row: str) -> None:
        assert _Machine(held).question() == row

    @pytest.mark.parametrize(
        ("path", "row"),
        [
            (TOKEN_PATH, "No login is stored. Run punch login first."),
            (CLIENT_PATH, "The client file is missing or unusable. Run punch login to make one."),
        ],
        ids=["no login", "no client file"],
    )
    def test_with_a_file_missing_it_is_the_row_that_says_so(self, path: Path, row: str) -> None:
        machine = _Machine()
        del machine.files[path]
        assert machine.question() == row

    def test_a_token_that_cannot_be_read_is_a_row_too(self) -> None:
        def refused(path: Path) -> str:
            raise PermissionError("denied")

        assert (
            push_question(_HELD, client_path=CLIENT_PATH, token_path=TOKEN_PATH, read_text=refused)
            == f"{_KEPT}denied."
        )

    def test_google_is_not_read(self) -> None:
        machine = _Machine()
        machine.question()
        assert machine.asked == []


class TestAPushThatSendsAll:
    def test_the_row_is_the_line_of_the_command(self) -> None:
        assert _Machine().push().line == "Sent 3 changes to Google."

    def test_the_store_given_is_the_one_saved(self) -> None:
        machine = _Machine()
        assert machine.push().store == machine.store()

    def test_it_holds_no_change(self) -> None:
        machine = _Machine()
        machine.push()
        assert local_changes(machine.store()) == ()

    def test_the_reading_kept_beside_it_is_dropped(self) -> None:
        machine = _Machine()
        machine.files[_READING] = store_to_text(_LISTED)
        machine.push()
        assert _READING not in machine.files


class TestAPushWithNoRequestToSend:
    def test_it_settles_the_store(self) -> None:
        machine = _Machine(_SETTLED_ALONE)
        assert (machine.push().line, machine.sent, local_changes(machine.store())) == (
            "Sent 0 changes to Google.",
            [],
            (),
        )

    def test_a_store_that_cannot_be_written_is_said_and_none_is_given(self) -> None:
        machine = _Machine(_SETTLED_ALONE)
        machine.failing_save = 1
        assert machine.push() == Synced(
            "Nothing to send, but the store could not be written: denied."
        )


@dataclass(frozen=True)
class _Stop:
    """A push that stops at its second change: how it is set up, and its row."""

    set_up: Callable[[_Machine], object]
    row: str


_STOPS = {
    "a refusal": _Stop(
        _write_raises(HttpError(500, "Backend Error")),
        "Push stopped: 1 change sent, 2 not sent, gp again: HTTP 500: Backend Error.",
    ),
    "a connection closed": _Stop(
        _write_raises(RemoteDisconnected("closed")),
        "Push stopped: 1 change sent, 2 not sent, gp again: closed.",
    ),
    "no answer in time": _Stop(
        _write_raises(TimeoutError("timed out")),
        "Push stopped: 1 change sent, 2 not sent, gp again: timed out.",
    ),
    "a store that cannot be written": _Stop(
        lambda machine: setattr(machine, "failing_save", 2),
        "Push stopped: 2 changes sent, the store not written, gl first: denied.",
    ),
}


@pytest.mark.parametrize("stop", _STOPS.values(), ids=list(_STOPS))
class TestAPushThatStopsMidway:
    def test_the_row_says_how_many_were_sent(self, stop: _Stop) -> None:
        machine = _Machine()
        stop.set_up(machine)
        assert machine.push().line == stop.row

    def test_the_store_given_is_the_one_saved_last(self, stop: _Stop) -> None:
        machine = _Machine()
        stop.set_up(machine)
        assert machine.push().store == machine.store()

    def test_what_was_stored_is_held_as_sent(self, stop: _Stop) -> None:
        machine = _Machine()
        stop.set_up(machine)
        machine.push()
        assert status_lines(machine.store()) == ["~ Alpha here (Errands)", "- Charlie (Errands)"]


@dataclass(frozen=True)
class _Refusal:
    """A push that sends nothing: how it is set up, and its row."""

    set_up: Callable[[_Machine], object]
    row: str


def _setting(name: str, value: object) -> Callable[[_Machine], object]:
    """Sets a machine up with that value of the attribute."""
    return lambda machine: setattr(machine, name, value)


def _fails(error: Exception) -> Callable[[], object]:
    """What is called ahead of an answer that never comes."""

    def fail() -> None:
        raise error

    return fail


_REFUSALS = {
    "a change not yet pulled": _Refusal(
        _setting("google", _google(_ALPHA, _BRAVO)),
        "Nothing pushed: Google holds 1 change not yet pulled. Press gl first.",
    ),
    "no login": _Refusal(
        lambda machine: machine.files.pop(TOKEN_PATH), "No login is stored. Run punch login first."
    ),
    "a renewal refused": _Refusal(
        _setting("now", NOW + 99),
        "The login is needed again: Google refused to renew it. Run punch login.",
    ),
    "a read refused": _Refusal(
        _setting("before_answer", _fails(HttpError(500, "boom"))), f"{_KEPT}HTTP 500: boom."
    ),
    "a store file that holds no store": _Refusal(
        lambda machine: machine.files.update({STORE_PATH: "no store"}),
        f"{_KEPT}the store is not JSON.",
    ),
    "the default task list deleted": _Refusal(
        _setting("held", with_removed_list(_PULLED, 0)),
        "Nothing pushed: the default task list of Google cannot be deleted.",
    ),
    "a reading that cannot be removed": _Refusal(
        _setting("before_drop", _fails(PermissionError("denied"))),
        "Nothing pushed. The version of Google kept for the view could not be removed: denied.",
    ),
}


@pytest.mark.parametrize("refusal", _REFUSALS.values(), ids=list(_REFUSALS))
class TestAPushThatSendsNothing:
    def test_the_row_says_why_and_no_store_is_given(self, refusal: _Refusal) -> None:
        machine = _Machine()
        refusal.set_up(machine)
        assert machine.push() == Synced(refusal.row)

    def test_nothing_is_sent_or_saved(self, refusal: _Refusal) -> None:
        machine = _Machine()
        refusal.set_up(machine)
        machine.push()
        assert (machine.sent, machine.saves) == ([], 0)


class TestAnotherPunchThatChangesTheStore:
    @pytest.fixture(params=["before the answer", "while Google answers"])
    def machine(self, request: pytest.FixtureRequest) -> _Machine:
        """A machine whose store file holds another store than the one shown."""
        machine = _Machine()
        machine.files[_READING] = store_to_text(_LISTED)
        changed = {STORE_PATH: store_to_text(_ELSEWHERE)}
        if request.param == "before the answer":
            machine.files.update(changed)
        else:
            machine.before_answer = lambda: machine.files.update(changed)
        return machine

    def test_its_store_and_the_reading_beside_it_are_given(self, machine: _Machine) -> None:
        assert machine.push() == Synced(
            "The store was changed by another punch meanwhile, nothing pushed: gp again.",
            _ELSEWHERE,
            _LISTED,
        )

    def test_nothing_is_sent_and_its_change_is_kept(self, machine: _Machine) -> None:
        machine.push()
        assert (machine.sent, machine.store()) == ([], _ELSEWHERE)


def test_the_cause_of_a_stop_of_three_digits_starts_inside_a_terminal_80_wide() -> None:
    tasks = tuple(invented_task(f"t{n}", f"Task {n}", f"{n:04}") for n in range(300))
    held = pulled_store(Store(), _google(*tasks))
    for row in range(300):
        held = with_retitled_task(held, 0, row, "Here")
    machine = _Machine(held, _google(*tasks))
    _write_raises(HttpError(500, "boom"), number=124)(machine)
    assert "123 changes sent, 177 not sent, gp again: HTTP 500" in machine.push().line[:_ROW]
