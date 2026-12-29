"""The criterion of S-0063: after a pull that met conflicts the view says how many wait and shows
each with both versions, and changes nothing.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file, its addresses pointed at the stand-in on the loopback of
`google_standin`. The account is that of the tests of the pull that shows the conflicts. A change
here is made with the functions of the store and a change at Google in what the stand-in holds
before `punch pull` runs. The view of the real command then reads its keys from a pipe, one write
at a time, each sent once the text the one before it brings is drawn; what it drew is read from its
standard error with the escape sequences taken out. No test reaches Google or opens a browser.
"""

import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

# The criterion does not hold yet; the last Task of the step takes the mark away.
_not_yet = pytest.mark.xfail(strict=True, reason="the view shows no conflict yet")

_ESCAPES = re.compile(r"\x1b\[[0-9;?>=]*[ -/]*[@-~]|\x1b[=>]")
# The most seconds the view takes to draw a first part, and those with nothing more that end a wait.
_DRAWN_WITHIN, _QUIET_AFTER = 20.0, 2.0
_LINE = "Sync: Google Tasks."


def _task(task_id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Later", "l3": "Old"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    ),
    "l2": (_task("d", "Delta", "00000010"),),
    "l3": (_task("f", "Foxtrot", "00000010"),),
}


def _pulled_store() -> Store:
    """The task lists as a pull leaves them: each holds the base of its tasks."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _view(folder: Path, steps: Sequence[tuple[str, str]]) -> tuple[list[bool], int]:
    """Run `punch` over the store of the folder: for each step wait until its text is drawn after
    the keys of the step before, then send its keys. Whether each text was drawn, and the exit
    status; the wait ends early once a text was not drawn."""
    state = folder / "state"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(state / "token.json"),
        "PUNCHLIST_STORE_PATH": str(state / "store.json"),
    }
    process = subprocess.Popen(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    if process.stdin is None or process.stderr is None:
        raise RuntimeError("the view has no pipes")
    read, chunks = process.stderr.read, list[bytes]()

    def collect() -> None:
        while chunk := read(65536):
            chunks.append(chunk)

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()

    def is_drawn(text: str, since: int) -> bool:
        ends = time.monotonic() + _DRAWN_WITHIN
        count = since
        while time.monotonic() < ends:
            if len(chunks) > count:
                count, ends = len(chunks), time.monotonic() + _QUIET_AFTER
            drawn = b"".join(chunks[since:]).decode("utf-8", errors="replace")
            if text in _ESCAPES.sub("", drawn):
                return True
            time.sleep(0.02)
        return False

    seen: list[bool] = []
    since = 0
    try:
        for text, keys in steps:
            seen.append(is_drawn(text, since))
            if not seen[-1]:
                break
            since = len(chunks)
            process.stdin.write(keys.encode())
        status = process.wait(timeout=_DRAWN_WITHIN) if all(seen) else -1
    finally:
        process.kill()
        process.wait()
        reader.join()
        process.stdin.close()
        process.stderr.close()
    return seen, status


@dataclass
class _Pulled:
    """A machine after a `punch pull`: its folder, the way to run `punch` there and the status the
    pull ended with."""

    folder: Path
    punch: Punch
    status: int

    def store(self) -> bytes:
        """The bytes of the store file."""
        return (self.folder / "state" / "store.json").read_bytes()

    def drawn(self, *steps: tuple[str, str]) -> list[bool]:
        """Whether the view drew the text of each step, sent the keys of the one before it."""
        return _view(self.folder, steps)[0]


def _pulled(
    factory: pytest.TempPathFactory, store: Store, at_google: Callable[[Google], None]
) -> Iterator[_Pulled]:
    """A pull of the store against the stand-in changed by `at_google`."""
    for google in serving(_LISTS, dict(_TASKS)):
        at_google(google)
        folder = factory.mktemp("view")
        punch = machine(google, folder, store)
        yield _Pulled(folder, punch, punch("pull").returncode)


def _given_store() -> Store:
    """The pulled store with Alpha and Charlie retitled and Later renamed."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha here")
    store = with_retitled_task(store, 0, 2, "Charlie here")
    return with_retitled_list(store, 1, "Later here")


def _given_at_google(google: Google) -> None:
    """Google with Alpha retitled and given notes, Charlie deleted and Later renamed."""
    google.tasks["l1"][0]["title"] = "Alpha at Google"
    google.tasks["l1"][0]["notes"] = "Bring two bags"
    del google.tasks["l1"][2]
    google.lists["l2"] = "Later at Google"


@pytest.fixture
def given(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """The machine whose last pull met three conflicts and stored nothing."""
    yield from _pulled(tmp_path_factory, _given_store(), _given_at_google)


_THREE_WAIT = "3 conflicts with Google wait: c shows them."


@_not_yet
class TestAfterAPullThatMetThreeConflicts:
    def test_the_line_under_the_columns_says_how_many_wait(self, given: _Pulled) -> None:
        assert given.drawn((f"{_LINE} {_THREE_WAIT}", "q")) == [True]

    def test_c_shows_the_first_with_the_version_of_this_machine(self, given: _Pulled) -> None:
        shown = "  ~ title      this machine  Alpha here"
        assert given.drawn((_THREE_WAIT, "c"), (shown, "qq")) == [True, True]

    def test_c_shows_the_first_with_the_version_of_google(self, given: _Pulled) -> None:
        shown = "               Google        Bring two bags"
        assert given.drawn((_THREE_WAIT, "c"), (shown, "qq")) == [True, True]

    def test_j_shows_the_next_ones_and_k_the_one_before(self, given: _Pulled) -> None:
        drawn = given.drawn(
            (_THREE_WAIT, "c"),
            ("Conflict 1 of 3", "j"),
            ("  - task       Google        deleted", "j"),
            ("               Google        Later at Google", "k"),
            ("Charlie (Errands): changed on this machine and deleted at Google", "qq"),
        )
        assert drawn == [True] * 5

    def test_the_view_changes_no_byte_of_the_store(self, given: _Pulled) -> None:
        before = given.store()
        drawn = given.drawn((_THREE_WAIT, "c"), ("Conflict 1 of 3", "j"), ("Conflict 2 of 3", "qq"))
        assert (all(drawn), given.store()) == (True, before)

    def test_a_pull_with_a_side_leaves_none_waiting(self, given: _Pulled) -> None:
        waited = given.drawn((_THREE_WAIT, "q"))
        status = given.punch("pull", "--mine").returncode
        if status != 0:
            raise RuntimeError(f"punch pull --mine ended with the status {status}")
        assert [*waited, *given.drawn((f"{_LINE}  ", "q"))] == [True, True]


class TestWhatHoldsBeforeTheStepToo:
    def test_the_pull_ends_with_the_status_1(self, given: _Pulled) -> None:
        assert given.status == 1

    def test_the_pull_leaves_the_store_as_it_was(
        self, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        for google in serving(_LISTS, dict(_TASKS)):
            _given_at_google(google)
            folder = tmp_path_factory.mktemp("store")
            punch = machine(google, folder, _given_store())
            before = (folder / "state" / "store.json").read_bytes()
            punch("pull")
            assert (folder / "state" / "store.json").read_bytes() == before

    def test_a_push_is_refused_while_they_wait(self, given: _Pulled) -> None:
        assert given.punch("push").returncode == 1

    def test_the_view_leaves_with_the_status_0(self, given: _Pulled) -> None:
        assert _view(given.folder, [(_LINE, "q")])[1] == 0


@pytest.fixture
def none_waiting(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """The machine whose last pull met no conflict."""
    store = with_retitled_task(_pulled_store(), 0, 1, "Bravo here")
    yield from _pulled(tmp_path_factory, store, _given_at_google)


class TestWithNoConflictWaiting:
    def test_the_line_under_the_columns_says_the_sync_alone(self, none_waiting: _Pulled) -> None:
        assert none_waiting.drawn((f"{_LINE}  ", "q")) == [True]

    def test_c_opens_nothing_so_one_q_leaves(self, none_waiting: _Pulled) -> None:
        assert _view(none_waiting.folder, [(_LINE, "cq")]) == ([True], 0)


def _retitle_at_google(list_id: str, index: int, title: str) -> Callable[[Google], None]:
    """The task at that index of the task list retitled at Google."""

    def changed(google: Google) -> None:
        google.tasks[list_id][index]["title"] = title

    return changed


def _delete_at_google(list_id: str, index: int) -> Callable[[Google], None]:
    """The task at that index of the task list deleted at Google."""

    def changed(google: Google) -> None:
        del google.tasks[list_id][index]

    return changed


def _delete_list_at_google(google: Google) -> None:
    """Later deleted at Google with its tasks."""
    del google.lists["l2"]
    del google.tasks["l2"]


def _rename_list_at_google(google: Google) -> None:
    """Later renamed at Google."""
    google.lists["l2"] = "Later at Google"


def _add_subtask_at_google(google: Google) -> None:
    """Alpha Sub added at Google under Alpha."""
    google.tasks["l1"].append(task_to_json(_task("s", "Alpha Sub", "00000010", "a")))


def _golf_under_alpha() -> Store:
    """The pulled store with Golf added below Alpha and made its subtask."""
    store = with_added_task(_pulled_store(), 0, 0, title="Golf", task_id="local-golf", below=True)
    return with_indented_task(store, 0, 1)


@dataclass(frozen=True)
class _Way:
    """One way of a conflict: the store changed here, the change at Google and the first line and
    the last row the panel shows."""

    here: Callable[[], Store]
    at_google: Callable[[Google], None]
    first: str
    last: str


_WAYS = {
    "the same task retitled on both sides": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 0, "Alpha here"),
        _retitle_at_google("l1", 0, "Alpha at Google"),
        "Alpha (Errands): changed on this machine and at Google",
        "               Google        Alpha at Google",
    ),
    "a task retitled here and deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 2, "Charlie here"),
        _delete_at_google("l1", 2),
        "Charlie (Errands): changed on this machine and deleted at Google",
        "  - task       Google        deleted",
    ),
    "a task deleted here and retitled at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 2),
        _retitle_at_google("l1", 2, "Charlie at Google"),
        "Charlie (Errands): deleted on this machine and changed at Google",
        "  ~ title      Google        Charlie at Google",
    ),
    "a task retitled here in a task list deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 1, 0, "Delta here"),
        _delete_list_at_google,
        "Later (task list): changed on this machine and deleted at Google",
        "  - task list  Google        deleted",
    ),
    "a task added here under a parent deleted at Google": _Way(
        _golf_under_alpha,
        _delete_at_google("l1", 0),
        "Golf (Errands): under a task deleted at Google",
        "  - parent     Google        deleted: Alpha",
    ),
    "a task deleted here and given a subtask at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 0),
        _add_subtask_at_google,
        "Alpha Sub (Errands): under a task deleted on this machine",
        "  - parent     this machine  deleted: Alpha",
    ),
    "a task list renamed on both sides": _Way(
        lambda: with_retitled_list(_pulled_store(), 1, "Later here"),
        _rename_list_at_google,
        "Later (task list): renamed on this machine and at Google",
        "               Google        Later at Google",
    ),
    "a task list deleted here with a task retitled in it at Google": _Way(
        lambda: with_removed_list(_pulled_store(), 2),
        _retitle_at_google("l3", 0, "Foxtrot at Google"),
        "Old (task list): deleted on this machine and changed at Google",
        "  - task       Google        Foxtrot",
    ),
}


@_not_yet
@pytest.mark.parametrize("way", _WAYS.values(), ids=_WAYS.keys())
class TestEachWayOfAConflict:
    @pytest.fixture
    def pulled(self, tmp_path_factory: pytest.TempPathFactory, way: _Way) -> Iterator[_Pulled]:
        """The machine whose last pull met the conflict of that way."""
        yield from _pulled(tmp_path_factory, way.here(), way.at_google)

    def test_c_shows_its_name_and_its_way(self, pulled: _Pulled, way: _Way) -> None:
        one = "1 conflict with Google waits: c shows it."
        assert pulled.drawn((one, "c"), (way.first, "qq")) == [True, True]

    def test_c_shows_its_last_row(self, pulled: _Pulled, way: _Way) -> None:
        one = "1 conflict with Google waits: c shows it."
        assert pulled.drawn((one, "c"), (way.last, "qq")) == [True, True]
