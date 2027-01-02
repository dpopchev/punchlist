"""The criterion of S-0066: g then l in the view pulls as `punch pull` does, the view staying open.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file, its addresses pointed at the stand-in on the loopback of
`google_standin`; the view reads its keys from a pipe, as `piped_view` runs it. Here Alpha was
retitled; at Google Zulu was added above it and Bravo retitled, which is no conflict. A test that
needs a pull under way holds the answer of the stand-in back until the view drew what it waits for;
none measures a time. No test reaches Google or opens a browser.
"""

import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import LISTS, Google, Punch, machine, serving
from piped_view import Step, run_view

from punchlist.demo import demo_store
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    store_to_text,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LISTS = {"l1": "Errands"}
_TASKS = {"l1": (_task("a", "Alpha", "00000020"), _task("b", "Bravo", "00000030"))}
_OPENED = "Sync: Google Tasks."
_READING = "Google is being read: moving goes on, no change is taken until it answers."
_NOT_DONE = "Not done: Google is being read."
_STORED = "Stored 1 task list and 3 tasks, keeping 1 change made on this machine."
_ONE_WAITS = "Nothing pulled. 1 conflict with Google waits: c shows it."
_MEANWHILE = "The store was changed by another punch meanwhile, nothing pulled: gl again."


def _pulled_store() -> Store:
    """The store as the last pull left it, with no change made here."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _store_changed_here() -> Store:
    """The store of the last pull with Alpha retitled."""
    return with_retitled_task(_pulled_store(), 0, 0, "Alpha here")


@dataclass
class _Machine:
    """A machine with a login: the stand-in it pulls from, its folder and the way to run `punch`."""

    google: Google
    folder: Path
    punch: Punch

    @property
    def store_path(self) -> Path:
        return self.folder / "state" / "store.json"

    @property
    def token_path(self) -> Path:
        return self.folder / "state" / "token.json"

    def view(self, *steps: Step, port: int | None = None) -> bool:
        """Whether the view drew the text of every step, sent the keys of the one before it, and
        left with the status 0."""
        address = f"http://127.0.0.1:{port or self.google.port}/tasks/v1"
        drawn, status = run_view(self.folder, steps, {"PUNCHLIST_TASKS_API_URL": address})
        return all(drawn) and status == 0

    def store_bytes(self) -> bytes:
        """The bytes of the store file."""
        return self.store_path.read_bytes()

    def tasks(self) -> list[tuple[str, bool]]:
        """The title of each task of Errands the store holds and whether it is open, as drawn."""
        store = store_from_text(self.store_bytes().decode("utf-8"))
        return [
            (task.title, task.status is TaskStatus.NEEDS_ACTION)
            for task, _ in arranged_tasks(store.lists[0].tasks)
        ]


def _machine(folder: Path, store: Store) -> Iterator[_Machine]:
    """A machine with that store, the stand-in with the changes of Google serving until the end."""
    for google in serving(_LISTS, dict(_TASKS)):
        google.tasks["l1"][1]["title"] = "Bravo at Google"
        google.tasks["l1"].append(task_to_json(_task("z", "Zulu", "00000010")))
        yield _Machine(google, folder, machine(google, folder, store))


@pytest.fixture
def given(tmp_path: Path) -> Iterator[_Machine]:
    """The machine of the Given."""
    yield from _machine(tmp_path, _store_changed_here())


@dataclass
class _Held:
    """The machine of the Given whose stand-in holds each answer back until `answer` is called;
    `q_once_asked` waits until the stand-in was asked, then gives the key q."""

    given: _Machine
    answer: Callable[[], str]
    q_once_asked: Callable[[], str]


@pytest.fixture
def held(given: _Machine) -> Iterator[_Held]:
    """The machine with the answers of Google held back, let go at the end of the test."""
    asked, let_go = threading.Event(), threading.Event()

    def hold() -> None:
        asked.set()
        let_go.wait(60)

    def answer() -> str:
        let_go.set()
        return ""

    def q_once_asked() -> str:
        asked.wait(20)
        return "q"

    given.google.before_answer = hold
    yield _Held(given, answer, q_once_asked)
    let_go.set()


@pytest.mark.xfail(strict=True)
class TestAPullWithNoConflict:
    def test_the_row_says_what_punch_pull_says_and_the_view_stays_open(
        self, given: _Machine, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        drawn = given.view((_OPENED, "gl"), (_STORED, "q"))
        for other in _machine(tmp_path_factory.mktemp("command"), _store_changed_here()):
            assert (drawn, other.punch("pull").stdout) == (True, f"{_STORED}\n")

    def test_the_store_is_the_one_punch_pull_leaves(
        self, given: _Machine, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        drawn = given.view((_OPENED, "gl"), (_STORED, "q"))
        for other in _machine(tmp_path_factory.mktemp("command"), _store_changed_here()):
            other.punch("pull")
            assert (drawn, given.store_bytes()) == (True, other.store_bytes())

    def test_the_changes_of_google_are_drawn(self, given: _Machine) -> None:
        assert given.view((_OPENED, "gl"), ("[ ] Zulu", "q"))

    def test_the_selection_stays_on_its_task(self, given: _Machine) -> None:
        drawn = given.view((_OPENED, "ljgl"), (_STORED, "x"), (_OPENED, "q"))
        assert (drawn, given.tasks()) == (
            True,
            [("Zulu", True), ("Alpha here", True), ("Bravo at Google", False)],
        )

    def test_u_after_it_takes_no_change_made_before_it_back(self, given: _Machine) -> None:
        drawn = given.view((_OPENED, "lx"), ("[x] Alpha", "gl"), (_STORED, "ul"), ("Title:", "q"))
        assert (drawn, given.tasks()) == (
            True,
            [("Zulu", True), ("Bravo at Google", True), ("Alpha here", False)],
        )


@pytest.mark.xfail(strict=True)
class TestWhileGoogleAnswers:
    def test_moving_goes_on(self, held: _Held) -> None:
        assert held.given.view(
            (_OPENED, "lgl"), (_READING, "j"), ("Title: Bravo", held.answer), (_STORED, "q")
        )

    def test_a_key_that_changes_the_store_changes_nothing_and_the_row_says_so(
        self, held: _Held
    ) -> None:
        drawn = held.given.view(
            (_OPENED, "lgl"), (_READING, "x"), (_NOT_DONE, held.answer), (_STORED, "q")
        )
        assert (drawn, [is_open for _, is_open in held.given.tasks()]) == (True, [True] * 3)

    def test_a_second_pull_starts_nothing(self, held: _Held) -> None:
        drawn = held.given.view(
            (_OPENED, "lgl"), (_READING, "glj"), ("Title: Bravo", held.answer), (_STORED, "q")
        )
        reads = [path for _, path, _ in held.given.google.requests if path == LISTS]
        assert (drawn, len(reads)) == (True, 1)

    def test_q_leaves_at_once_with_the_store_as_it_was(self, held: _Held) -> None:
        before = held.given.store_bytes()
        drawn = held.given.view((_OPENED, "gl"), (_READING, held.q_once_asked))
        assert (drawn, held.given.store_bytes(), held.given.google.reads) == (True, before, 1)


@pytest.mark.xfail(strict=True)
class TestAPullThatMeetsAConflict:
    def test_it_stores_nothing_says_how_many_wait_and_c_shows_them(self, given: _Machine) -> None:
        given.google.tasks["l1"][0]["title"] = "Alpha at Google"
        before = given.store_bytes()
        drawn = given.view(
            (_OPENED, "gl"),
            (_ONE_WAITS, "c"),
            ("Alpha (Errands): changed on this machine and at Google", "qq"),
        )
        assert (drawn, given.store_bytes()) == (True, before)

    def test_the_next_run_shows_them_as_after_punch_pull(self, given: _Machine) -> None:
        given.google.tasks["l1"][0]["title"] = "Alpha at Google"
        drawn = given.view((_OPENED, "gl"), (_ONE_WAITS, "q"))
        assert (drawn, given.view(("1 conflict with Google waits: c shows it.", "q"))) == (
            True,
            True,
        )


def _no_login(given: _Machine) -> None:
    given.token_path.unlink()


def _google_fails(given: _Machine) -> None:
    given.google.failing_read = 1


def _google_ends_with_no_answer(given: _Machine) -> None:
    def end() -> None:
        raise ConnectionAbortedError

    given.google.before_answer = end


def _renewal_refused(given: _Machine) -> None:
    given.token_path.write_text(token_to_text(Token("access-0", "refresh-1", time.time() - 1)))
    given.google.refusing_renewal = True


def _nothing(given: _Machine) -> None:
    return


@dataclass(frozen=True)
class _Failure:
    """What keeps the pull from storing: how it is set up, the port asked, None for that of the
    stand-in, and the row."""

    set_up: Callable[[_Machine], None]
    row: str
    port: int | None = None


_FAILURES = {
    "no login": _Failure(_no_login, "No login is stored. Run punch login first."),
    "no server": _Failure(_nothing, "Nothing pulled, the store is as it was: [Errno", 9),
    "a refusal": _Failure(
        _google_fails, "Nothing pulled, the store is as it was: HTTP 500: Backend Error."
    ),
    "no answer": _Failure(
        _google_ends_with_no_answer, "Nothing pulled, the store is as it was: Remote end closed"
    ),
    "a renewal refused": _Failure(
        _renewal_refused, "The login is needed again: Google refused to renew it. Run punch login."
    ),
}


@pytest.mark.xfail(strict=True)
@pytest.mark.parametrize("failure", _FAILURES.values(), ids=list(_FAILURES))
def test_a_pull_that_fails_is_said_in_the_row_and_the_view_goes_on(
    given: _Machine, failure: _Failure
) -> None:
    failure.set_up(given)
    before = given.store_bytes()
    drawn = given.view(
        ("Alpha here", "lgl"), (failure.row, "j"), ("Title: Bravo", "q"), port=failure.port
    )
    assert (drawn, given.store_bytes()) == (True, before)


@pytest.mark.xfail(strict=True)
class TestAnotherPunchThatChangesTheStoreMeanwhile:
    @pytest.fixture
    def changed(self, given: _Machine) -> _Machine:
        """The machine whose store file another punch changes once, while Google answers."""
        elsewhere = with_retitled_task(_store_changed_here(), 0, 1, "Bravo elsewhere")
        given.google.tasks["l1"][1]["title"] = "Bravo"

        def change() -> None:
            given.google.before_answer = lambda: None
            given.store_path.write_text(store_to_text(elsewhere), encoding="utf-8")

        given.google.before_answer = change
        return given

    def test_its_change_is_kept_and_drawn_and_nothing_is_pulled(self, changed: _Machine) -> None:
        drawn = changed.view((_OPENED, "lgl"), (_MEANWHILE, "j"), ("Bravo elsewhere", "q"))
        assert (drawn, [title for title, _ in changed.tasks()]) == (
            True,
            ["Alpha here", "Bravo elsewhere"],
        )

    def test_a_pull_made_again_keeps_it(self, changed: _Machine) -> None:
        drawn = changed.view(
            (_OPENED, "gl"),
            (_MEANWHILE, "gl"),
            ("Stored 1 task list and 3 tasks, keeping 2 changes made on this machine.", "q"),
        )
        assert (drawn, [title for title, _ in changed.tasks()]) == (
            True,
            ["Zulu", "Alpha here", "Bravo elsewhere"],
        )


@pytest.mark.xfail(strict=True)
class TestTheDemo:
    def test_one_left_alone_is_replaced(self, tmp_path: Path) -> None:
        for given in _machine(tmp_path, demo_store()):
            drawn = given.view(("Start here", "gl"), ("Stored 1 task list and 3 tasks.", "q"))
            assert (drawn, len(given.tasks())) == (True, 3)

    def test_one_changed_is_kept_and_google_is_not_read(self, tmp_path: Path) -> None:
        demo = with_retitled_task(demo_store(), 0, 0, "Mine")
        for given in _machine(tmp_path, demo):
            before = given.store_bytes()
            row = "Nothing pulled, 1 change here would be lost: q, then punch pull --force."
            drawn = given.view(("Start here", "gl"), (row, "q"))
            assert (drawn, given.store_bytes(), given.google.requests) == (True, before, [])


def test_p_alone_and_p_after_g_pull_nothing(given: _Machine) -> None:
    before = given.store_bytes()
    drawn = given.view((_OPENED, "pPlpPgpgPj"), ("Title: Bravo", "q"))
    assert (drawn, given.store_bytes(), given.google.requests) == (True, before, [])
