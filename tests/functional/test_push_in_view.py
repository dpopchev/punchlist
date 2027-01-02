"""The criterion of S-0067: g then p in the view lists the changes made here and asks, and y sends
them as `punch push` does, the view staying open.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file, its addresses pointed at the stand-in on the loopback of
`google_standin`; the view reads its keys from a pipe, as `piped_view` runs it. Here Alpha was
retitled, Delta added below it and Charlie deleted; Google holds what the last pull stored. A test
that needs a push under way holds the writes of the stand-in back until the view drew what it waits
for; none measures a time. No test reaches Google or opens a browser.
"""

import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving
from piped_view import Step, run_view

from punchlist.demo import demo_store
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    store_to_text,
    with_added_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LISTS = {"l1": "Errands"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    )
}
_OPENED = "Sync: Google Tasks."
_ASKED = "y sends 3 changes, any other key sends nothing"
_SENDING = "Sending 3 changes to Google: moving goes on, no change is taken meanwhile."
_NOT_DONE = "Not done: changes are being sent."
_LEAVING = "Leaving once the changes are sent"
_SENT = "Sent 3 changes to Google."
_STOPPED = "Push stopped: 1 change sent, 2 not sent, gp again: HTTP 500: Backend Error."
_BEFORE = ["Alpha", "Bravo", "Charlie"]
_AFTER = ["Alpha here", "Delta", "Bravo"]


def _pulled_store() -> Store:
    """The store as the last pull left it, with no change made here."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _store_changed_here() -> Store:
    """The store of the last pull with Alpha retitled, Delta added below it and Charlie deleted."""
    store = with_added_task(_pulled_store(), 0, 0, title="Delta", task_id="local-delta", below=True)
    return with_removed_task(with_retitled_task(store, 0, 0, "Alpha here"), 0, 3)


@dataclass
class _Machine:
    """A machine with a login: the stand-in it pushes to, its folder and the way to run `punch`."""

    google: Google
    folder: Path
    punch: Punch

    @property
    def store_path(self) -> Path:
        return self.folder / "state" / "store.json"

    def view(self, *steps: Step) -> bool:
        """Whether the view drew the text of every step, sent the keys of the one before it, and
        left with the status 0."""
        address = {"PUNCHLIST_TASKS_API_URL": f"http://127.0.0.1:{self.google.port}/tasks/v1"}
        # Eight seconds while the tests below are expected to fail on a text that is never drawn.
        drawn, status = run_view(self.folder, steps, address, after_keys=8.0)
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

    def at_google(self) -> list[str]:
        """The titles of the tasks of Errands at the stand-in, by position."""
        return self.google.titles_under("l1", None)


def _machine(folder: Path, store: Store) -> Iterator[_Machine]:
    """A machine with that store, the stand-in serving until the end."""
    for google in serving(_LISTS, dict(_TASKS)):
        yield _Machine(google, folder, machine(google, folder, store))


@pytest.fixture
def given(tmp_path: Path) -> Iterator[_Machine]:
    """The machine of the Given."""
    yield from _machine(tmp_path, _store_changed_here())


@pytest.fixture
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Machine]:
    """Another machine of the Given, after `punch push`."""
    for other in _machine(tmp_path_factory.mktemp("command"), _store_changed_here()):
        other.punch("push")
        yield other


@pytest.mark.xfail(strict=True)
class TestTheQuestion:
    @pytest.mark.parametrize("number", range(3))
    def test_it_lists_each_change_as_punch_status_does(self, given: _Machine, number: int) -> None:
        line = given.punch("status").stdout.splitlines()[number]
        assert given.view((_OPENED, "gp"), (line, "n"), ("Title: Alpha here", "q"))

    def test_nothing_is_asked_of_google_before_the_answer(self, given: _Machine) -> None:
        before_the_yes: list[int] = []

        def yes() -> str:
            before_the_yes.append(len(given.google.requests))
            return "y"

        drawn = given.view((_OPENED, "gp"), (_ASKED, yes), (_SENT, "q"))
        assert (drawn, before_the_yes) == (True, [0])


@pytest.mark.xfail(strict=True)
class TestAPushAgreed:
    def test_the_row_says_what_punch_push_says_last(
        self, given: _Machine, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        drawn = given.view((_OPENED, "gp"), (_ASKED, "y"), (_SENT, "q"))
        for other in _machine(tmp_path_factory.mktemp("command"), _store_changed_here()):
            assert (drawn, other.punch("push").stdout.splitlines()[-1]) == (True, _SENT)

    def test_google_holds_each_change_once(self, given: _Machine) -> None:
        drawn = given.view((_OPENED, "gp"), (_ASKED, "y"), (_SENT, "q"))
        assert (drawn, given.at_google()) == (True, _AFTER)

    def test_the_store_is_the_one_punch_push_leaves(
        self, given: _Machine, pushed: _Machine
    ) -> None:
        drawn = given.view((_OPENED, "gp"), (_ASKED, "y"), (_SENT, "q"))
        assert (drawn, given.store_bytes()) == (True, pushed.store_bytes())

    def test_the_selection_stays_on_a_task_added_here(self, given: _Machine) -> None:
        drawn = given.view(
            (_OPENED, "lj"), ("Title: Delta", "gp"), (_ASKED, "y"), (_SENT, "x"), (_OPENED, "q")
        )
        assert (drawn, given.tasks()) == (
            True,
            [("Alpha here", True), ("Bravo", True), ("Delta", False)],
        )

    def test_u_after_it_takes_back_no_change_that_was_sent(self, given: _Machine) -> None:
        drawn = given.view(
            (_OPENED, "lx"),
            ("[x] Alpha here", "gp"),
            (_ASKED, "y"),
            (_SENT, "ul"),
            ("Title:", "q"),
        )
        assert (drawn, given.tasks()) == (
            True,
            [("Delta", True), ("Bravo", True), ("Alpha here", False)],
        )


@pytest.mark.xfail(strict=True)
@pytest.mark.parametrize("key", ["n", "Y", "q", " ", "\r", "\x1b"], ids=repr)
def test_any_other_answer_sends_nothing_and_the_view_is_as_it_was(
    given: _Machine, key: str
) -> None:
    before = given.store_bytes()
    drawn = given.view((_OPENED, "gp"), (_ASKED, key), ("Title: Alpha here", "q"))
    assert (drawn, given.store_bytes(), given.google.requests) == (True, before, [])


@dataclass
class _Held:
    """The machine of the Given whose stand-in takes no write until `answer` is called."""

    given: _Machine
    answer: Callable[[], str]


@pytest.fixture
def held(given: _Machine) -> Iterator[_Held]:
    """The machine with the writes at Google held back, let go at the end of the test."""
    let_go = threading.Event()

    def answer() -> str:
        let_go.set()
        return ""

    given.google.before_write = lambda: let_go.wait(60)
    yield _Held(given, answer)
    let_go.set()


@pytest.mark.xfail(strict=True)
class TestWhileChangesAreSent:
    def test_moving_goes_on(self, held: _Held) -> None:
        assert held.given.view(
            (_OPENED, "lgp"),
            (_ASKED, "y"),
            (_SENDING, "j"),
            ("Title: Delta", held.answer),
            (_SENT, "q"),
        )

    def test_a_key_that_changes_the_store_changes_nothing_and_the_row_says_so(
        self, held: _Held
    ) -> None:
        drawn = held.given.view(
            (_OPENED, "lgp"),
            (_ASKED, "y"),
            (_SENDING, "x"),
            (_NOT_DONE, held.answer),
            (_SENT, "q"),
        )
        assert (drawn, [is_open for _, is_open in held.given.tasks()]) == (True, [True] * 3)

    def test_q_leaves_once_every_change_is_sent_and_stored(
        self, held: _Held, pushed: _Machine
    ) -> None:
        drawn = held.given.view(
            (_OPENED, "gp"), (_ASKED, "y"), (_SENDING, "q"), (_LEAVING, held.answer)
        )
        assert (drawn, held.given.at_google(), held.given.store_bytes()) == (
            True,
            _AFTER,
            pushed.store_bytes(),
        )

    def test_q_leaves_the_view_open_where_the_push_stops(self, held: _Held) -> None:
        held.given.google.failing_write = 2
        assert held.given.view(
            (_OPENED, "gp"),
            (_ASKED, "y"),
            (_SENDING, "q"),
            (_LEAVING, held.answer),
            (_STOPPED, "q"),
        )


@pytest.mark.xfail(strict=True)
class TestAPushThatStopsMidway:
    @pytest.fixture
    def stopped(self, given: _Machine) -> _Machine:
        """The machine whose second write Google refuses."""
        given.google.failing_write = 2
        return given

    def test_the_row_says_so_and_the_view_goes_on(self, stopped: _Machine) -> None:
        assert stopped.view((_OPENED, "lgp"), (_ASKED, "y"), (_STOPPED, "j"), ("Title: Delta", "q"))

    def test_the_next_one_sends_the_rest_alone(self, stopped: _Machine) -> None:
        drawn = stopped.view(
            (_OPENED, "gp"),
            (_ASKED, "y"),
            (_STOPPED, "gp"),
            ("y sends 2 changes, any other key sends nothing", "y"),
            ("Sent 2 changes to Google.", "q"),
        )
        assert (drawn, stopped.at_google()) == (True, _AFTER)

    def test_one_whose_answer_is_lost_is_said_the_same_way(self, given: _Machine) -> None:
        def lose_the_second() -> None:
            if given.google.writes == 2:
                raise ConnectionAbortedError

        given.google.before_write = lose_the_second
        assert given.view(
            (_OPENED, "lgp"),
            (_ASKED, "y"),
            ("Push stopped: 1 change sent, 2 not sent, gp again: Remote end closed", "j"),
            ("Title: Delta", "q"),
        )


@pytest.mark.xfail(strict=True)
class TestAPushThatSendsNothing:
    def test_while_google_holds_a_change_not_yet_pulled_the_row_says_to_pull_first(
        self, given: _Machine
    ) -> None:
        given.google.tasks["l1"][1]["title"] = "Bravo at Google"
        before = given.store_bytes()
        row = "Nothing pushed: Google holds 1 change not yet pulled. Press gl first."
        drawn = given.view((_OPENED, "gp"), (_ASKED, "y"), (row, "q"))
        assert (drawn, given.store_bytes(), given.google.writes) == (True, before, 0)

    def test_while_a_conflict_waits_the_row_says_how_many(self, given: _Machine) -> None:
        given.google.tasks["l1"][0]["title"] = "Alpha at Google"
        row = "Nothing pushed. 1 conflict with Google waits: c shows it."
        drawn = given.view((_OPENED, "gl"), ("Nothing pulled.", "gp"), (row, "q"))
        assert (drawn, given.google.writes) == (True, 0)

    def test_with_no_login_the_row_says_so(self, given: _Machine) -> None:
        (given.folder / "state" / "token.json").unlink()
        row = "No login is stored. Run punch login first."
        drawn = given.view(("Local only", "gp"), (row, "q"))
        assert (drawn, given.google.requests) == (True, [])

    @pytest.mark.parametrize(
        ("store", "row"),
        [
            (_pulled_store(), "No change since the last pull."),
            (demo_store(), "Nothing pushed: this store was never pulled. Press gl first."),
        ],
        ids=["no change", "the demo"],
    )
    def test_with_nothing_to_send_the_row_says_so(
        self, tmp_path: Path, store: Store, row: str
    ) -> None:
        for given in _machine(tmp_path, store):
            drawn = given.view((_OPENED, "gp"), (row, "q"))
            assert (drawn, given.google.requests) == (True, [])

    def test_where_another_punch_changed_the_store_its_change_is_drawn(
        self, given: _Machine
    ) -> None:
        elsewhere = with_retitled_task(_store_changed_here(), 0, 2, "Bravo elsewhere")
        text = store_to_text(elsewhere)

        def yes() -> str:
            given.store_path.write_text(text, encoding="utf-8")
            return "y"

        row = "The store was changed by another punch meanwhile, nothing pushed: gp again."
        drawn = given.view(
            (_OPENED, "lgp"), (_ASKED, yes), (row, "jj"), ("Title: Bravo elsewhere", "q")
        )
        assert (drawn, given.store_bytes(), given.at_google()) == (True, text.encode(), _BEFORE)


def test_p_alone_and_a_capital_p_after_g_push_nothing(given: _Machine) -> None:
    before = given.store_bytes()
    drawn = given.view((_OPENED, "pPlpPgPj"), ("Title: Delta", "q"))
    assert (drawn, given.store_bytes(), given.google.requests) == (True, before, [])
