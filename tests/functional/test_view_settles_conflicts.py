"""The criterion of S-0052: the conflicts a pull left are settled one by one in the view, m keeping
the version of this machine, t taking the version of Google and u taking a choice back.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file, its addresses pointed at the stand-in on the loopback of
`google_standin`. Here Alpha and Charlie were retitled and Delta marked done; at Google Alpha was
retitled and given notes, Charlie deleted and Bravo retitled. So a `punch pull` meets two conflicts,
one change of Google is no conflict and one change made here is none. The view then reads its keys
from a pipe, as `piped_view` runs it. No test reaches Google or opens a browser.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving, task_path, tasks_path
from piped_view import run_view

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

# The criterion does not hold yet; the last Task of the item takes the mark away.
_not_yet = pytest.mark.xfail(strict=True, reason="no key of the view settles a conflict yet")


def _task(task_id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Later"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    ),
    "l2": (_task("d", "Delta", "00000010"),),
}
_ALONE = "Sync: Google Tasks.  "  # the line under the columns with no conflict that waits
_ONE_WAITS = "1 conflict with Google waits: c shows it."
_TWO_WAIT = "2 conflicts with Google wait: c shows them."
_FIRST, _LEFT = "Conflict 1 of 2", "Conflict 1 of 1"
_CHARLIE = "Charlie (Errands): changed on this machine and deleted at Google"


def _pulled_store() -> Store:
    """The store as the last pull left it, with no change made here."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _store_changed_here() -> Store:
    """The store of the last pull with Alpha and Charlie retitled and Delta marked done."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha here")
    return with_toggled_task(with_retitled_task(store, 0, 2, "Charlie here"), 1, 0)


@dataclass
class _Machine:
    """A machine after a `punch pull`: the stand-in it pulled from, its folder and the way to run
    `punch` there."""

    google: Google
    folder: Path
    punch: Punch

    def view(self, *steps: tuple[str, str]) -> bool:
        """Whether the view drew the text of every step, sent the keys of the one before it, and
        left with the status 0."""
        drawn, status = run_view(self.folder, steps)
        return all(drawn) and status == 0

    def store_bytes(self) -> bytes:
        """The bytes of the store file."""
        return (self.folder / "state" / "store.json").read_bytes()

    def titles(self) -> list[str]:
        """The titles of the tasks of Errands the store holds, as the view draws them."""
        store = store_from_text(self.store_bytes().decode("utf-8"))
        return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


def _pulled(factory: pytest.TempPathFactory, store: Store, status: int) -> Iterator[_Machine]:
    """A machine with that store after a pull with no side that ends with the status, the stand-in
    serving until the end."""
    for google in serving(_LISTS, dict(_TASKS)):
        google.tasks["l1"][0].update(title="Alpha at Google", notes="Bring two bags")
        google.tasks["l1"][1]["title"] = "Bravo at Google"
        del google.tasks["l1"][2]
        folder = factory.mktemp("view")
        punch = machine(google, folder, store)
        ended = punch("pull").returncode
        if ended != status:
            raise RuntimeError(f"punch pull ended with the status {ended}, not {status}")
        yield _Machine(google, folder, punch)


@pytest.fixture
def given(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Machine]:
    """The machine whose last pull met two conflicts and settled none."""
    yield from _pulled(tmp_path_factory, _store_changed_here(), 1)


@_not_yet
class TestAChoiceForOneConflict:
    @pytest.mark.parametrize("key", ["m", "t"])
    def test_it_leaves_the_list_and_the_next_is_shown(self, given: _Machine, key: str) -> None:
        assert given.view((_TWO_WAIT, "c"), (_FIRST, key), (_CHARLIE, "qq"))

    @pytest.mark.parametrize("key", ["m", "t"])
    def test_it_is_counted_no_more_in_the_next_run(self, given: _Machine, key: str) -> None:
        chosen = given.view((_TWO_WAIT, "c"), (_FIRST, key), (_LEFT, "qq"))
        assert (chosen, given.view((_ONE_WAITS, "q"))) == (True, True)

    @pytest.mark.parametrize(
        ("key", "listed"),
        [
            ("m", "~ Alpha here (Errands)\n~ Charlie here (Errands)\n~ Delta (Later)\n"),
            ("t", "~ Charlie here (Errands)\n~ Delta (Later)\n"),
        ],
    )
    def test_punch_status_lists_a_version_kept_and_no_version_taken(
        self, given: _Machine, key: str, listed: str
    ) -> None:
        chosen = given.view((_TWO_WAIT, "c"), (_FIRST, key), (_LEFT, "qq"))
        assert (chosen, given.punch("status").stdout) == (True, listed)

    def test_a_push_is_refused_while_the_other_waits(self, given: _Machine) -> None:
        chosen = given.view((_TWO_WAIT, "c"), (_FIRST, "m"), (_LEFT, "qq"))
        push = given.punch("push")
        assert (chosen, push.returncode, given.google.writes_made()) == (True, 1, [])

    def test_a_pull_shows_the_other_alone(self, given: _Machine) -> None:
        chosen = given.view((_TWO_WAIT, "c"), (_FIRST, "m"), (_LEFT, "qq"))
        assert (chosen, given.punch("pull").stdout.splitlines()[:3]) == (
            True,
            [
                _CHARLIE,
                "  ~ title      this machine  Charlie here",
                "  - task       Google        deleted",
            ],
        )


@_not_yet
class TestAChoiceTakenBack:
    def test_u_in_the_panel_shows_the_conflict_again(self, given: _Machine) -> None:
        assert given.view((_TWO_WAIT, "c"), (_FIRST, "m"), (_LEFT, "u"), (_FIRST, "qq"))

    @pytest.mark.parametrize("key", ["m", "t"])
    def test_u_in_the_panel_leaves_the_store_as_it_was(self, given: _Machine, key: str) -> None:
        before = given.store_bytes()
        undone = given.view((_TWO_WAIT, "c"), (_FIRST, key), (_LEFT, "u"), (_FIRST, "qq"))
        assert (undone, given.store_bytes()) == (True, before)

    def test_u_in_the_view_takes_back_the_last_choice_and_its_merge(self, given: _Machine) -> None:
        undone = given.view(
            (_TWO_WAIT, "c"), (_FIRST, "m"), (_LEFT, "t"), (_ALONE, "u"), (_ONE_WAITS, "q")
        )
        assert (undone, given.titles()) == (True, ["Alpha here", "Bravo", "Charlie here"])


@dataclass(frozen=True)
class _Choices:
    """The choice for each of the two conflicts and what they leave: the tasks of Errands, the
    lines of `punch status` and the requests a push sends."""

    first: str
    second: str
    titles: list[str]
    listed: str
    sent: list[tuple[str, str, object]]


_ALPHA_SENT = ("PATCH", task_path("l1", "a"), {"title": "Alpha here", "notes": ""})
_CHARLIE_SENT = ("POST", tasks_path("l1"), {"title": "Charlie here"})
_DELTA_SENT = ("PATCH", task_path("l2", "d"), {"status": "completed"})
_CHOICES = {
    "mine for both": _Choices(
        "m",
        "m",
        ["Alpha here", "Bravo at Google", "Charlie here"],
        "+ Charlie here (Errands)\n~ Alpha here (Errands)\n~ Delta (Later)\n",
        [_CHARLIE_SENT, _ALPHA_SENT, _DELTA_SENT],
    ),
    "theirs for both": _Choices(
        "t", "t", ["Alpha at Google", "Bravo at Google"], "~ Delta (Later)\n", [_DELTA_SENT]
    ),
    "mine, then theirs": _Choices(
        "m",
        "t",
        ["Alpha here", "Bravo at Google"],
        "~ Alpha here (Errands)\n~ Delta (Later)\n",
        [_ALPHA_SENT, _DELTA_SENT],
    ),
    "theirs, then mine": _Choices(
        "t",
        "m",
        ["Alpha at Google", "Bravo at Google", "Charlie here"],
        "+ Charlie here (Errands)\n~ Delta (Later)\n",
        [_CHARLIE_SENT, _DELTA_SENT],
    ),
}


@dataclass
class _Settled:
    """The two conflicts settled in the view: whether it drew each step, the panel closed and the
    line under the columns naming the sync alone after the last, and left at one q; the titles of
    Errands and the status then, the requests of a push and the status after it."""

    choices: _Choices
    drawn: bool
    titles: list[str]
    listed: str
    sent: list[tuple[str, str, object]]
    listed_after: str


@pytest.fixture(scope="class", params=_CHOICES.values(), ids=list(_CHOICES))
def settled(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Settled]:
    """The machine of the Given with both conflicts settled in the view, then a push."""
    choices: _Choices = request.param
    for pulled in _pulled(tmp_path_factory, _store_changed_here(), 1):
        drawn = pulled.view(
            (_TWO_WAIT, "c"), (_FIRST, choices.first), (_LEFT, choices.second), (_ALONE, "q")
        )
        titles, listed = pulled.titles(), pulled.punch("status").stdout
        pulled.punch("push")
        yield _Settled(
            choices,
            drawn,
            titles,
            listed,
            pulled.google.writes_made(),
            pulled.punch("status").stdout,
        )


@_not_yet
class TestWithTheLastConflictSettled:
    def test_the_panel_closes_and_the_line_names_the_sync_alone(self, settled: _Settled) -> None:
        assert settled.drawn

    def test_the_store_holds_each_version_chosen_and_the_other_change_of_google(
        self, settled: _Settled
    ) -> None:
        assert settled.titles == settled.choices.titles

    def test_punch_status_lists_each_version_kept_and_the_other_change_made_here(
        self, settled: _Settled
    ) -> None:
        assert settled.listed == settled.choices.listed

    def test_a_push_sends_them_with_no_pull_between(self, settled: _Settled) -> None:
        assert settled.sent == settled.choices.sent

    def test_punch_status_then_says_there_is_no_change(self, settled: _Settled) -> None:
        assert settled.listed_after == "No change since the last pull.\n"


class TestWhatHoldsBeforeTheItemToo:
    def test_m_and_t_change_nothing_with_the_panel_closed(self, given: _Machine) -> None:
        before = given.store_bytes()
        assert (given.view((_TWO_WAIT, "mtq")), given.store_bytes()) == (True, before)

    def test_u_with_no_choice_made_changes_nothing(self, given: _Machine) -> None:
        before = given.store_bytes()
        left = given.view((_TWO_WAIT, "c"), (_FIRST, "u"), ("", "qq"))
        assert (left, given.store_bytes()) == (True, before)

    def test_with_no_conflict_waiting_the_keys_open_and_change_nothing(
        self, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        for pulled in _pulled(tmp_path_factory, with_toggled_task(_pulled_store(), 1, 0), 0):
            before = pulled.store_bytes()
            assert (pulled.view((_ALONE, "cmtq")), pulled.store_bytes()) == (True, before)
