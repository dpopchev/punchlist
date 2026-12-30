"""The criterion of S-0050: punch pull keeps the changes made on this machine and takes the changes
of Google for everything else.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which records every request. A change
here is made the way the view makes it, with the functions of the store, and a change at Google is
made in what the stand-in holds before the command runs. Each scenario runs once per class. With a
task or a task list changed on both sides a pull stores nothing and ends with the line that says
so; how it shows each one before that line is in `test_pull_shows_conflicts` and how a side is
chosen in `test_pull_takes_a_side`. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, machine, serving

from punchlist.demo import demo_store
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_added_list,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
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


def _row(store: Store, list_index: int, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    tasks = store.lists[list_index].tasks
    return [task.id for task, _ in arranged_tasks(tasks)].index(task_id)


def _changed_here() -> Store:
    """The pulled store after a change of every kind, each made the way the view makes it.

    In Errands Bravo is marked done, Alpha is retitled, Golf is added below it and Charlie is
    deleted; Fresh is added below Errands with Hotel; Later is renamed; Old is deleted.
    """
    store = _pulled_store()
    store = with_toggled_task(store, 0, _row(store, 0, "b"))
    store = with_retitled_task(store, 0, _row(store, 0, "a"), "Alpha here")
    store = with_added_task(
        store, 0, _row(store, 0, "a"), title="Golf", task_id="local-golf", below=True
    )
    store = with_removed_task(store, 0, _row(store, 0, "c"))
    store = with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)
    store = with_added_task(store, 1, 0, title="Hotel", task_id="local-hotel", below=True)
    store = with_retitled_list(store, 2, "Later here")
    return with_removed_list(store, 3)


_LINES_HERE = (
    "+ Golf (Errands)\n"
    "~ Alpha here (Errands)\n"
    "~ Bravo (Errands)\n"
    "- Charlie (Errands)\n"
    "+ Fresh (task list)\n"
    "+ Hotel (Fresh)\n"
    "~ Later here (task list)\n"
    "- Old (task list)\n"
    "- Foxtrot (Old)\n"
)
_NO_CHANGE = "No change since the last pull.\n"
_CONFLICT = (
    "Nothing pulled: 1 task or task list was changed both on this machine and at Google since "
    "the last pull. Run punch and press c to choose for each, punch pull --mine to keep the "
    "version of this machine for all, or punch pull --theirs to take the version of Google for "
    "all.\n"
)
_REFUSED_BEFORE = (
    "Nothing pulled: 1 change made on this machine would be replaced, and the store holds no pull "
    "to merge against. Run punch pull --force to pull anyway.\n"
)


def _at_google_elsewhere(google: Google) -> None:
    """Google changed in tasks and task lists not changed here: Delta retitled and Echo deleted in
    Later, India added in Errands, Spare renamed with Kilo and Lima in each other's places, Gone
    deleted and New at Google added with Mike."""
    google.tasks["l2"][0]["title"] = "Delta at Google"
    del google.tasks["l2"][1]
    google.tasks["l1"].append(task_to_json(_task("i", "India", "00000040")))
    google.lists["l4"] = "Spare at Google"
    google.tasks["l4"][0]["position"], google.tasks["l4"][1]["position"] = "00000020", "00000010"
    del google.lists["l5"]
    del google.tasks["l5"]
    google.lists["l6"] = "New at Google"
    google.tasks["l6"] = [task_to_json(_task("q", "Mike", "00000010"))]


def _unchanged(google: Google) -> None:
    """Google holds what the last pull stored."""


@dataclass
class _Pulled:
    """A `punch pull` and what it left: `punch status` before and after it, the store file before
    and after it, and the stand-in with the count of the requests sent before the pull."""

    google: Google
    status_before: subprocess.CompletedProcess[str]
    pull: subprocess.CompletedProcess[str]
    status_after: subprocess.CompletedProcess[str]
    before: str
    after: str
    requests_before: int

    def requests_of_the_pull(self) -> list[tuple[str, str]]:
        """The method and the path of each request the pull sent."""
        sent = self.google.requests[self.requests_before :]
        return [(method, path) for method, path, _ in sent]

    def titles(self) -> dict[str, list[str]]:
        """The tasks of each task list the store file holds after the pull, as the view draws
        them, by the title of the task list, in the order of the store."""
        store = store_from_text(self.after)
        return {
            stored.task_list.title: [task.title for task, _ in arranged_tasks(stored.tasks)]
            for stored in store.lists
        }


def _pulled(
    factory: pytest.TempPathFactory,
    store: Store,
    at_google: Callable[[Google], None],
    *arguments: str,
) -> Iterator[_Pulled]:
    """A pull of the store with the arguments, against the stand-in changed by `at_google`."""
    for google in serving(_LISTS, dict(_TASKS)):
        at_google(google)
        folder = factory.mktemp("pull")
        punch = machine(google, folder, store)
        path = folder / "state" / "store.json"
        before = path.read_text(encoding="utf-8")
        status_before = punch("status")
        count = len(google.requests)
        pull = punch("pull", *arguments)
        after = path.read_text(encoding="utf-8")
        yield _Pulled(google, status_before, pull, punch("status"), before, after, count)


@pytest.fixture(scope="class")
def merged(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull of the store changed in every kind while Google changed in other tasks and task
    lists."""
    yield from _pulled(tmp_path_factory, _changed_here(), _at_google_elsewhere)


class TestAPullWithChangesOnBothSidesInDifferentThings:
    def test_it_says_what_it_stored_and_how_many_changes_made_here_it_kept(
        self, merged: _Pulled
    ) -> None:
        assert merged.pull.stdout == (
            "Stored 5 task lists and 9 tasks, keeping 9 changes made on this machine.\n"
        )

    def test_the_exit_status_is_zero(self, merged: _Pulled) -> None:
        assert merged.pull.returncode == 0

    def test_punch_status_lists_the_changes_made_here(self, merged: _Pulled) -> None:
        assert merged.status_before.stdout == _LINES_HERE

    def test_punch_status_lists_the_same_changes_after_the_pull(self, merged: _Pulled) -> None:
        assert merged.status_after.stdout == merged.status_before.stdout

    def test_it_takes_a_task_retitled_at_google_and_drops_one_deleted_there(
        self, merged: _Pulled
    ) -> None:
        assert merged.titles()["Later here"] == ["Delta at Google"]

    def test_it_takes_a_task_added_at_google_beside_the_changes_made_here(
        self, merged: _Pulled
    ) -> None:
        assert merged.titles()["Errands"] == ["Alpha here", "Golf", "India", "Bravo"]

    def test_it_takes_a_task_list_renamed_at_google_with_its_tasks_moved_there(
        self, merged: _Pulled
    ) -> None:
        assert merged.titles()["Spare at Google"] == ["Lima", "Kilo"]

    def test_it_drops_a_task_list_deleted_at_google_and_takes_one_added_there_last(
        self, merged: _Pulled
    ) -> None:
        assert list(merged.titles()) == [
            "Errands",
            "Fresh",
            "Later here",
            "Spare at Google",
            "New at Google",
        ]


@dataclass
class _PushedAfter:
    """A pull that merged, then `punch push` and `punch status` after it."""

    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]


@pytest.fixture(scope="class")
def pushed_after(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_PushedAfter]:
    """The pull of the merge, then a push and a status."""
    for google in serving(_LISTS, dict(_TASKS)):
        _at_google_elsewhere(google)
        punch = machine(google, tmp_path_factory.mktemp("pull"), _changed_here())
        punch("pull")
        yield _PushedAfter(punch("push"), punch("status"))


class TestAPushAfterThePull:
    def test_it_is_not_refused_and_sends_the_changes_made_here(
        self, pushed_after: _PushedAfter
    ) -> None:
        assert pushed_after.push.stdout.splitlines()[-1] == "Sent 8 changes to Google."

    def test_it_ends_with_the_status_zero(self, pushed_after: _PushedAfter) -> None:
        assert pushed_after.push.returncode == 0

    def test_punch_status_then_says_there_is_no_change(self, pushed_after: _PushedAfter) -> None:
        assert pushed_after.status.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def unchanged_at_google(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull of the store changed in every kind while Google holds what the last pull stored."""
    yield from _pulled(tmp_path_factory, _changed_here(), _unchanged)


class TestAPullWithNoChangeAtGoogle:
    def test_it_says_in_one_line_that_there_is_nothing_new_and_what_it_keeps(
        self, unchanged_at_google: _Pulled
    ) -> None:
        assert unchanged_at_google.pull.stdout == (
            "Nothing new at Google since the last pull; 9 changes made on this machine are kept.\n"
        )

    def test_the_exit_status_is_zero(self, unchanged_at_google: _Pulled) -> None:
        assert unchanged_at_google.pull.returncode == 0

    def test_it_reads_the_task_lists_and_the_tasks_and_writes_nothing_to_google(
        self, unchanged_at_google: _Pulled
    ) -> None:
        methods = [method for method, _ in unchanged_at_google.requests_of_the_pull()]
        assert methods == ["GET"] * 6

    def test_it_stores_nothing_new(self, unchanged_at_google: _Pulled) -> None:
        assert unchanged_at_google.after == unchanged_at_google.before


@pytest.fixture(scope="class")
def forced(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull with the option --force of the store changed in every kind while Google changed in
    other tasks and task lists."""
    yield from _pulled(tmp_path_factory, _changed_here(), _at_google_elsewhere, "--force")


class TestAPullWithTheOptionForce:
    """Held from the first Task: it replaces the store as today."""

    def test_it_stores_what_google_holds(self, forced: _Pulled) -> None:
        assert (forced.pull.stdout, forced.pull.returncode) == (
            "Stored 5 task lists and 9 tasks.\n",
            0,
        )

    def test_it_drops_the_changes_made_here(self, forced: _Pulled) -> None:
        assert forced.status_after.stdout == _NO_CHANGE

    def test_the_store_holds_the_tasks_as_google_holds_them(self, forced: _Pulled) -> None:
        assert forced.titles()["Errands"] == ["Alpha", "Bravo", "Charlie", "India"]


@pytest.fixture(scope="class")
def no_change_here(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull of the store as the last pull left it while Google changed."""
    yield from _pulled(tmp_path_factory, _pulled_store(), _at_google_elsewhere)


class TestAPullWithNoChangeMadeHere:
    """Held from the first Task: it pulls as today."""

    def test_it_stores_what_google_holds(self, no_change_here: _Pulled) -> None:
        assert (no_change_here.pull.stdout, no_change_here.pull.returncode) == (
            "Stored 5 task lists and 9 tasks.\n",
            0,
        )

    def test_punch_status_then_says_there_is_no_change(self, no_change_here: _Pulled) -> None:
        assert no_change_here.status_after.stdout == _NO_CHANGE


def _with_kilo_retitled_at_google(change: Callable[[Google], None]) -> Callable[[Google], None]:
    """The change at Google with Kilo, changed nowhere else, retitled there too, so a pull that
    stored anything would store it."""

    def changed(google: Google) -> None:
        change(google)
        google.tasks["l4"][0]["title"] = "Kilo at Google"

    return changed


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


def _delete_list_at_google(list_id: str) -> Callable[[Google], None]:
    """The task list deleted at Google with its tasks."""

    def changed(google: Google) -> None:
        del google.lists[list_id]
        del google.tasks[list_id]

    return changed


def _rename_list_at_google(list_id: str, title: str) -> Callable[[Google], None]:
    """The task list given another title at Google."""

    def changed(google: Google) -> None:
        google.lists[list_id] = title

    return changed


def _add_subtask_at_google(google: Google) -> None:
    """Alpha Sub added at Google under Alpha."""
    google.tasks["l1"].append(task_to_json(_task("s", "Alpha Sub", "00000010", "a")))


def _golf_under_alpha() -> Store:
    """The pulled store with Golf added below Alpha and made its subtask."""
    store = _pulled_store()
    store = with_added_task(
        store, 0, _row(store, 0, "a"), title="Golf", task_id="local-golf", below=True
    )
    return with_indented_task(store, 0, _row(store, 0, "local-golf"))


_BOTH_SIDES: dict[str, tuple[Callable[[], Store], Callable[[Google], None]]] = {
    "the same task retitled on both sides": (
        lambda: with_retitled_task(_pulled_store(), 0, 0, "Alpha here"),
        _retitle_at_google("l1", 0, "Alpha at Google"),
    ),
    "a task retitled here in a task list deleted at Google": (
        lambda: with_retitled_task(_pulled_store(), 1, 0, "Delta here"),
        _delete_list_at_google("l2"),
    ),
    "a task added here under a parent deleted at Google": (
        _golf_under_alpha,
        _delete_at_google("l1", 0),
    ),
    "a task deleted here and retitled at Google": (
        lambda: with_removed_task(_pulled_store(), 0, 2),
        _retitle_at_google("l1", 2, "Charlie at Google"),
    ),
    "a task retitled here and deleted at Google": (
        lambda: with_retitled_task(_pulled_store(), 0, 2, "Charlie here"),
        _delete_at_google("l1", 2),
    ),
    "a task list renamed on both sides": (
        lambda: with_retitled_list(_pulled_store(), 1, "Later here"),
        _rename_list_at_google("l2", "Later at Google"),
    ),
    "a task list deleted here with a task retitled in it at Google": (
        lambda: with_removed_list(_pulled_store(), 2),
        _retitle_at_google("l3", 0, "Foxtrot at Google"),
    ),
    "a task deleted here and given a subtask at Google": (
        lambda: with_removed_task(_pulled_store(), 0, 0),
        _add_subtask_at_google,
    ),
}


@pytest.fixture(scope="class", params=sorted(_BOTH_SIDES))
def both_sides(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Pulled]:
    """A pull of a store with one task or task list changed on both sides, while Google changed
    Kilo too, changed nowhere else."""
    store, at_google = _BOTH_SIDES[request.param]
    yield from _pulled(tmp_path_factory, store(), _with_kilo_retitled_at_google(at_google))


class TestAPullWithATaskOrATaskListChangedOnBothSides:
    def test_it_ends_with_the_line_that_one_was_changed_on_both_sides(
        self, both_sides: _Pulled
    ) -> None:
        assert both_sides.pull.stdout.splitlines(keepends=True)[-1] == _CONFLICT

    def test_the_exit_status_is_one(self, both_sides: _Pulled) -> None:
        assert both_sides.pull.returncode == 1

    def test_it_stores_nothing(self, both_sides: _Pulled) -> None:
        assert both_sides.after == both_sides.before


def _same_on_both_sides() -> Store:
    """The pulled store with Alpha retitled, Bravo marked done, Charlie deleted and Later renamed,
    as a push can leave it when Google took them and the store did not (S-0050#1)."""
    store = _pulled_store()
    store = with_toggled_task(store, 0, _row(store, 0, "b"))
    store = with_retitled_task(store, 0, _row(store, 0, "a"), "Alpha same")
    store = with_removed_task(store, 0, _row(store, 0, "c"))
    return with_retitled_list(store, 1, "Later same")


def _same_at_google(google: Google) -> None:
    """Google holding the same changes: Alpha retitled, Bravo completed with the time Google sets,
    Charlie deleted and Later renamed."""
    google.tasks["l1"][0]["title"] = "Alpha same"
    google.tasks["l1"][1]["status"] = "completed"
    google.tasks["l1"][1]["completed"] = "2026-12-28T12:00:00.000Z"
    del google.tasks["l1"][2]
    google.lists["l2"] = "Later same"


@dataclass
class _SameBothSides:
    """A push refused, the pull after it, `punch status` and a push after the pull."""

    refused: subprocess.CompletedProcess[str]
    pulled: _Pulled
    push: subprocess.CompletedProcess[str]


@pytest.fixture(scope="class")
def same_both_sides(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_SameBothSides]:
    """The store and Google holding the same changes since the last pull."""
    for google in serving(_LISTS, dict(_TASKS)):
        _same_at_google(google)
        folder = tmp_path_factory.mktemp("pull")
        punch = machine(google, folder, _same_on_both_sides())
        path = folder / "state" / "store.json"
        refused = punch("push")
        before, status_before = path.read_text(encoding="utf-8"), punch("status")
        count = len(google.requests)
        pull = punch("pull")
        after = path.read_text(encoding="utf-8")
        pulled = _Pulled(google, status_before, pull, punch("status"), before, after, count)
        yield _SameBothSides(refused, pulled, punch("push"))


class TestTheSameChangesOnBothSides:
    """A change Google took and the store still counts as made here (S-0050#1) is no conflict."""

    def test_a_push_is_refused_until_the_pull(self, same_both_sides: _SameBothSides) -> None:
        assert same_both_sides.refused.stdout == (
            "Nothing pushed: Google holds 4 changes not yet pulled. Run punch pull first.\n"
        )

    def test_the_pull_stores_what_google_holds(self, same_both_sides: _SameBothSides) -> None:
        pull = same_both_sides.pulled.pull
        assert (pull.stdout, pull.returncode) == ("Stored 5 task lists and 8 tasks.\n", 0)

    def test_punch_status_then_says_there_is_no_change(
        self, same_both_sides: _SameBothSides
    ) -> None:
        assert same_both_sides.pulled.status_after.stdout == _NO_CHANGE

    def test_a_push_then_says_there_is_no_change(self, same_both_sides: _SameBothSides) -> None:
        push = same_both_sides.push
        assert (push.stdout, push.returncode) == (_NO_CHANGE, 0)


@pytest.fixture(scope="class")
def demo(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull of the demo, a store never pulled."""
    yield from _pulled(tmp_path_factory, demo_store(), _unchanged)


class TestAPullOfAStoreNeverPulled:
    """Held from the first Task: a store never pulled is replaced with no question, as today."""

    def test_it_stores_what_google_holds(self, demo: _Pulled) -> None:
        assert (demo.pull.stdout, demo.pull.returncode) == ("Stored 5 task lists and 9 tasks.\n", 0)


@pytest.fixture(scope="class")
def demo_with_a_task_list(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pulled]:
    """A pull of the demo with a task list added to it (S-0041, not decided)."""
    store = with_added_list(demo_store(), 0, title="Fresh", list_id="local-fresh", below=True)
    yield from _pulled(tmp_path_factory, store, _unchanged)


class TestAPullOfAStoreNeverPulledWithATaskListAdded:
    """Held from the first Task: refused before any request as today, since S-0041 is open."""

    def test_it_refuses_in_the_line_of_before(self, demo_with_a_task_list: _Pulled) -> None:
        pull = demo_with_a_task_list.pull
        assert (pull.stdout, pull.returncode) == (_REFUSED_BEFORE, 1)

    def test_it_sends_no_request(self, demo_with_a_task_list: _Pulled) -> None:
        assert demo_with_a_task_list.requests_of_the_pull() == []


# The README as one line of words, so a phrase reads the same wherever its lines break.
_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatAPullDoesWithTheChangesMadeHere:
    def test_that_a_pull_keeps_them_and_takes_those_of_google(self) -> None:
        assert (
            "`punch pull` keeps the changes made on this machine since the last pull and takes "
            "the changes of Google for every task and task list not changed here"
        ) in _README

    def test_the_line_of_a_pull_that_merged(self) -> None:
        assert (
            "`Stored 5 task lists and 9 tasks, keeping 9 changes made on this machine.`" in _README
        )

    def test_that_punch_status_then_lists_the_same_changes(self) -> None:
        assert "`punch status` then lists the same changes as before it" in _README

    def test_that_a_task_list_renamed_at_google_is_named_by_its_new_title(self) -> None:
        assert "a task list renamed at Google named by its new title" in _README

    def test_the_line_of_a_pull_with_nothing_new_at_google(self) -> None:
        assert (
            "`Nothing new at Google since the last pull; 9 changes made on this machine are kept.`"
        ) in _README

    def test_that_a_task_is_not_merged_field_by_field(self) -> None:
        assert "A task is not merged field by field" in _README

    def test_the_line_of_a_pull_that_meets_a_task_changed_on_both_sides(self) -> None:
        assert f"`{_CONFLICT.strip()}`" in _README

    def test_that_no_section_says_no_side_can_be_chosen(self) -> None:
        assert "lets no side be chosen" not in _README

    def test_that_the_same_change_on_both_sides_is_no_conflict(self) -> None:
        assert "is no conflict: the pull takes it, and it is no change left to send" in _README

    def test_that_a_task_added_whose_answer_was_lost_is_sent_again(self) -> None:
        assert "keeps the one made here, and a push sends it again" in _README

    def test_that_the_option_force_drops_the_changes_made_here(self) -> None:
        assert "`punch pull --force` replaces the store by the account and drops the changes" in (
            _README
        )

    def test_that_each_change_is_counted_as_punch_status_lists_it(self) -> None:
        assert "each counted as `punch status` lists it" in _README

    def test_the_line_of_a_store_never_pulled_with_a_task_list_added(self) -> None:
        assert f"`{_REFUSED_BEFORE.strip()}`" in _README

    def test_that_no_section_says_the_pull_refuses_first(self) -> None:
        assert "refuses first" not in _README
