"""The criterion of S-0061: punch pull shows each task and task list changed on both sides with the
version of this machine and the version of Google, and stores nothing while no side is chosen; how
a side is chosen is in `test_pull_takes_a_side`.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which records every request. The account
is that of the tests of the merging pull. A change here is made with the functions of the store and
a change at Google in what the stand-in holds before the command runs; in every scenario Kilo,
changed nowhere else, is retitled at Google too, so a pull that stored anything would store it. No
test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks, task_to_json
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Later", "l3": "Old", "l4": "Spare", "l5": "Gone"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    ),
    "l2": (_task("d", "Delta", "00000010"), _task("e", "Echo", "00000020")),
    "l3": (_task("f", "Foxtrot", "00000010"),),
    "l4": (_task("k", "Kilo", "00000010"), _task("m", "Lima", "00000020")),
    "l5": (_task("n", "November", "00000010"),),
}


def _pulled_store() -> Store:
    """The five task lists as a pull leaves them: each holds the base of its tasks."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


@dataclass
class _Pulled:
    """A `punch pull` and what it left: `punch status` before and after it, the store file before
    and after it, the requests the pull sent and a `punch push` after it."""

    status_before: str
    pull: subprocess.CompletedProcess[str]
    status_after: str
    push: subprocess.CompletedProcess[str]
    before: bytes
    after: bytes
    methods: list[str]

    def lines(self) -> list[str]:
        """The lines the pull printed."""
        return self.pull.stdout.splitlines()

    def titles(self, list_index: int) -> list[str]:
        """The titles of the tasks of a task list the store file holds after the pull, as the view
        draws them."""
        store = store_from_text(self.after.decode("utf-8"))
        return [task.title for task, _ in arranged_tasks(store.lists[list_index].tasks)]


def _status(punch: Punch) -> str:
    """What `punch status` prints; raises RuntimeError when it does not end with the status 0."""
    done = punch("status")
    if done.returncode != 0:
        raise RuntimeError(f"punch status ended with {done.returncode}: {done.stderr}")
    return done.stdout


def _pulled(
    factory: pytest.TempPathFactory,
    store: Store,
    at_google: Callable[[Google], None],
    *arguments: str,
) -> Iterator[_Pulled]:
    """A pull of the store with the arguments, against the stand-in changed by `at_google` and
    holding Kilo retitled."""
    for google in serving(_LISTS, dict(_TASKS)):
        at_google(google)
        google.tasks["l4"][0]["title"] = "Kilo at Google"
        folder = factory.mktemp("pull")
        punch = machine(google, folder, store)
        path = folder / "state" / "store.json"
        before = path.read_bytes()
        status_before = _status(punch)
        count = len(google.requests)
        pull = punch("pull", *arguments)
        methods = [method for method, _, _ in google.requests[count:]]
        after = path.read_bytes()
        status_after = _status(punch)
        yield _Pulled(status_before, pull, status_after, punch("push"), before, after, methods)


def _given_store() -> Store:
    """The pulled store with Alpha given a long title, Charlie retitled and Later renamed."""
    store = with_retitled_task(
        _pulled_store(),
        0,
        0,
        "Alpha here with a title long enough to pass the eighty columns of a row",
    )
    store = with_retitled_task(store, 0, 2, "Charlie here")
    return with_retitled_list(store, 1, "Later here")


def _given_at_google(google: Google) -> None:
    """Google with Alpha retitled and given notes, Charlie deleted and Later renamed."""
    google.tasks["l1"][0]["title"] = "Alpha at Google"
    google.tasks["l1"][0]["notes"] = "Bring two bags"
    del google.tasks["l1"][2]
    google.lists["l2"] = "Later at Google"


_THREE_CONFLICTS = [
    "Alpha (Errands): changed on this machine and at Google",
    "  ~ title      this machine  Alpha here with a title long enough to pass the",
    "                             eighty columns of a row",
    "               Google        Alpha at Google",
    "  ~ notes      this machine  (none)",
    "               Google        Bring two bags",
    "Charlie (Errands): changed on this machine and deleted at Google",
    "  ~ title      this machine  Charlie here",
    "  - task       Google        deleted",
    "Later (task list): renamed on this machine and at Google",
    "  ~ title      this machine  Later here",
    "               Google        Later at Google",
]


# The example of the README, which still shows the first row cut until the README is rewritten.
_README_EXAMPLE = [
    _THREE_CONFLICTS[0],
    "  ~ title      this machine  Alpha here with a title long enough to pass the ei\u2026",
    *_THREE_CONFLICTS[3:],
]


def _count_line(things: str) -> str:
    """The last line of a pull that met conflicts, `things` their count with its words."""
    return (
        f"Nothing pulled: {things} changed both on this machine and at Google since the last "
        "pull. Run punch and press c to choose for each, punch pull --mine to keep the version of "
        "this machine for all, or punch pull --theirs to take the version of Google for all."
    )


@pytest.fixture(scope="class")
def three_conflicts(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """The pull of the Given: a task retitled on both sides, a task retitled here and deleted at
    Google and a task list renamed on both sides."""
    yield from _pulled(tmp_path_factory, _given_store(), _given_at_google)


class TestAPullWithThreeConflicts:
    def test_it_shows_each_conflict_with_both_versions(self, three_conflicts: _Pulled) -> None:
        assert three_conflicts.lines()[:-1] == _THREE_CONFLICTS

    def test_no_line_of_a_conflict_is_wider_than_80_columns(self, three_conflicts: _Pulled) -> None:
        assert [len(line) <= 80 for line in three_conflicts.lines()[:-1]] == [True] * 12

    def test_no_line_of_a_conflict_is_cut_with_the_mark_of_a_cut(
        self, three_conflicts: _Pulled
    ) -> None:
        cut = [line for line in three_conflicts.lines() if line.endswith("\u2026")]
        assert cut == []

    def test_the_last_line_counts_the_conflicts_and_names_the_two_options(
        self, three_conflicts: _Pulled
    ) -> None:
        assert three_conflicts.lines()[-1] == _count_line("3 tasks or task lists were")

    def test_the_exit_status_is_one(self, three_conflicts: _Pulled) -> None:
        assert three_conflicts.pull.returncode == 1

    def test_the_store_is_as_it_was_byte_for_byte(self, three_conflicts: _Pulled) -> None:
        assert three_conflicts.after == three_conflicts.before

    def test_it_reads_the_task_lists_and_the_tasks_and_writes_nothing_to_google(
        self, three_conflicts: _Pulled
    ) -> None:
        assert three_conflicts.methods == ["GET"] * 6

    def test_punch_status_lists_the_same_changes_after_the_pull(
        self, three_conflicts: _Pulled
    ) -> None:
        assert three_conflicts.status_after == three_conflicts.status_before

    def test_a_push_is_refused_with_the_count_of_the_changes_google_holds(
        self, three_conflicts: _Pulled
    ) -> None:
        assert (three_conflicts.push.stdout, three_conflicts.push.returncode) == (
            "Nothing pushed: Google holds 4 changes not yet pulled. Run punch pull first.\n",
            1,
        )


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
    """One way of a conflict: the store changed here, the change at Google and the lines shown."""

    here: Callable[[], Store]
    at_google: Callable[[Google], None]
    shown: list[str]


_WAYS = {
    "the same task retitled on both sides": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 0, "Alpha here"),
        _retitle_at_google("l1", 0, "Alpha at Google"),
        [
            "Alpha (Errands): changed on this machine and at Google",
            "  ~ title      this machine  Alpha here",
            "               Google        Alpha at Google",
        ],
    ),
    "a task retitled here and deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 2, "Charlie here"),
        _delete_at_google("l1", 2),
        [
            "Charlie (Errands): changed on this machine and deleted at Google",
            "  ~ title      this machine  Charlie here",
            "  - task       Google        deleted",
        ],
    ),
    "a task deleted here and retitled at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 2),
        _retitle_at_google("l1", 2, "Charlie at Google"),
        [
            "Charlie (Errands): deleted on this machine and changed at Google",
            "  - task       this machine  deleted",
            "  ~ title      Google        Charlie at Google",
        ],
    ),
    "a task retitled here in a task list deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 1, 0, "Delta here"),
        _delete_list_at_google,
        [
            "Later (task list): changed on this machine and deleted at Google",
            "  ~ task       this machine  Delta here",
            "  - task list  Google        deleted",
        ],
    ),
    "a task added here under a parent deleted at Google": _Way(
        _golf_under_alpha,
        _delete_at_google("l1", 0),
        [
            "Golf (Errands): under a task deleted at Google",
            "  + task       this machine  Golf, under Alpha",
            "  - parent     Google        deleted: Alpha",
        ],
    ),
    "a task deleted here and given a subtask at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 0),
        _add_subtask_at_google,
        [
            "Alpha Sub (Errands): under a task deleted on this machine",
            "  + task       Google        Alpha Sub, under Alpha",
            "  - parent     this machine  deleted: Alpha",
        ],
    ),
    "a task list renamed on both sides": _Way(
        lambda: with_retitled_list(_pulled_store(), 1, "Later here"),
        _rename_list_at_google,
        [
            "Later (task list): renamed on this machine and at Google",
            "  ~ title      this machine  Later here",
            "               Google        Later at Google",
        ],
    ),
    "a task list deleted here with a task retitled in it at Google": _Way(
        lambda: with_removed_list(_pulled_store(), 2),
        _retitle_at_google("l3", 0, "Foxtrot at Google"),
        [
            "Old (task list): deleted on this machine and changed at Google",
            "  - task list  this machine  deleted",
            "  + task       Google        Foxtrot at Google",
            "  - task       Google        Foxtrot",
        ],
    ),
}


class TestEachWayOfAConflict:
    @pytest.mark.parametrize("way", _WAYS.values(), ids=_WAYS.keys())
    def test_it_is_shown_with_both_versions_before_the_line_of_the_count(
        self, way: _Way, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        (pulled,) = _pulled(tmp_path_factory, way.here(), way.at_google)
        assert pulled.lines() == [*way.shown, _count_line("1 task or task list was")]


@pytest.fixture(scope="class")
def forced(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """The pull of the Given with the option --force."""
    yield from _pulled(tmp_path_factory, _given_store(), _given_at_google, "--force")


class TestAPullOfConflictsWithTheOptionForce:
    """Held from the first Task: it replaces the store as before."""

    def test_it_prints_the_one_line_of_what_it_stored(self, forced: _Pulled) -> None:
        assert (forced.pull.stdout, forced.pull.returncode) == (
            "Stored 5 task lists and 8 tasks.\n",
            0,
        )

    def test_the_store_holds_the_tasks_as_google_holds_them(self, forced: _Pulled) -> None:
        assert forced.titles(0) == ["Alpha at Google", "Bravo"]

    def test_punch_status_then_says_there_is_no_change(self, forced: _Pulled) -> None:
        assert forced.status_after == "No change since the last pull.\n"


def _unchanged(google: Google) -> None:
    """Google holds what the last pull stored, but for Kilo."""


@pytest.fixture(scope="class")
def no_conflict(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """The pull of the changes of the Given made here alone, while Google retitled Kilo alone."""
    yield from _pulled(tmp_path_factory, _given_store(), _unchanged)


class TestAPullWithNoConflict:
    """Held from the first Task: it merges as before."""

    def test_it_prints_the_one_line_of_what_it_stored_and_kept(self, no_conflict: _Pulled) -> None:
        assert (no_conflict.pull.stdout, no_conflict.pull.returncode) == (
            "Stored 5 task lists and 9 tasks, keeping 3 changes made on this machine.\n",
            0,
        )

    def test_it_takes_the_task_retitled_at_google(self, no_conflict: _Pulled) -> None:
        assert no_conflict.titles(3) == ["Kilo at Google", "Lima"]

    def test_punch_status_lists_the_same_changes_after_the_pull(self, no_conflict: _Pulled) -> None:
        assert no_conflict.status_after == no_conflict.status_before


# The README as one line of words, so a phrase reads the same wherever its lines break.
_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysHowAPullShowsAConflict:
    def test_the_three_conflicts_as_example_output(self) -> None:
        assert " ".join("\n".join(_README_EXAMPLE).split()) in _README

    def test_that_a_conflict_is_named_by_the_title_the_last_pull_brought(self) -> None:
        assert "A conflict is named by the title the last pull brought" in _README

    def test_that_each_line_is_at_most_80_columns_with_a_longer_value_cut(self) -> None:
        assert "Each line is at most 80 columns, a longer value cut with `\u2026`" in _README

    def test_what_the_three_marks_say(self) -> None:
        assert (
            "`~` marks a field that differs, `-` a side that deleted and `+` a task one side holds "
            "under a task the other side deleted"
        ) in _README

    def test_that_a_task_changed_in_a_task_list_deleted_on_the_other_side_has_its_row(self) -> None:
        assert (
            "In a task list deleted on one side, each task changed on the other has a row of its "
            "own"
        ) in _README

    def test_in_the_section_on_the_push_that_the_pull_shows_them_and_stores_nothing(self) -> None:
        assert "the pull stores nothing and shows each conflict with both versions" in _README
