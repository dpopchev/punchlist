"""The criterion of B-0025: a task list renamed here and then deleted here is one deletion for
`punch push` and for `punch pull`, as a task list deleted and never renamed is, while Google holds
exactly what the last pull stored.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`. A change here is made the way the view
makes it, with the functions of the store. Each scenario runs once per class. No test reaches
Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, list_path, machine, serving

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_to_text,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Later", "l3": "Old"}
_TASKS = {
    "l1": (_task("a", "Alpha", "00000010"),),
    "l2": (_task("e", "Delta", "00000010"),),
    "l3": (_task("f", "Echo", "00000010"), _task("g", "Foxtrot", "00000020")),
}
_THIRD = 2
_NO_CHANGE = "No change since the last pull.\n"
_SENT = "Sent 1 change to Google.\n"
_PULL_FIRST = "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first.\n"
_KEPT = "Nothing new at Google since the last pull; 3 changes made on this machine are kept.\n"
_BOTH_SIDES = (
    "Nothing pulled: 1 task or task list was changed both on this machine and at Google since the "
    "last pull. Run punch and press c to choose for each, punch pull --mine to keep the version "
    "of this machine for all, or punch pull --theirs to take the version of Google for all."
)


def _last_line(run: subprocess.CompletedProcess[str]) -> str:
    """The last line the run printed, empty for none: what a pull that meets a conflict ends with,
    whatever it says before it."""
    lines = run.stdout.splitlines()
    return lines[-1] if lines else ""


def _pulled_store() -> Store:
    """The three task lists as a pull leaves them: each holds the base of its tasks."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _renamed() -> Store:
    """The third task list renamed, as the view does with `i` and Enter."""
    return with_retitled_list(_pulled_store(), _THIRD, "Later on")


def _renamed_then_deleted() -> Store:
    """The third task list renamed and then deleted, as the view does with `dd` and `y`."""
    return with_removed_list(_renamed(), _THIRD)


def _deleted() -> Store:
    """The third task list deleted and never renamed."""
    return with_removed_list(_pulled_store(), _THIRD)


@dataclass
class _Ran:
    """`punch status`, `punch push` and `punch status` again on one machine, then `punch pull` and
    `punch status` on a second machine over the same store, with the stand-in the push ran
    against."""

    google: Google
    status: subprocess.CompletedProcess[str]
    push: subprocess.CompletedProcess[str]
    status_after_push: subprocess.CompletedProcess[str]
    pull: subprocess.CompletedProcess[str]
    status_after_pull: subprocess.CompletedProcess[str]
    store_before: str
    store_after_pull: str

    def writes(self) -> list[tuple[str, str]]:
        """The method and the path of each request of the stand-in that writes, in order."""
        return [(method, path) for method, path, _ in self.google.writes_made()]


def _pulled(
    tmp_path_factory: pytest.TempPathFactory, store: Store, google_title: str | None
) -> tuple[subprocess.CompletedProcess[str], subprocess.CompletedProcess[str], str]:
    """`punch pull` and then `punch status` on a machine of its own over the store, and the store
    file after them."""
    runs: list[tuple[subprocess.CompletedProcess[str], subprocess.CompletedProcess[str], str]] = []
    for google in serving(_LISTS, _TASKS):
        if google_title is not None:
            google.lists["l3"] = google_title
        folder = tmp_path_factory.mktemp("rename")
        punch = machine(google, folder, store)
        pull = punch("pull")
        status = punch("status")
        runs.append((pull, status, (folder / "state" / "store.json").read_text(encoding="utf-8")))
    return runs[0]


def _ran(
    tmp_path_factory: pytest.TempPathFactory, store: Store, google_title: str | None = None
) -> Iterator[_Ran]:
    """The runs over the store, Google holding the third task list under `google_title` when one
    is given; the pull runs on a machine of its own, so the push does not change what it meets."""
    for google in serving(_LISTS, _TASKS):
        if google_title is not None:
            google.lists["l3"] = google_title
        punch = machine(google, tmp_path_factory.mktemp("rename"), store)
        status = punch("status")
        push = punch("push")
        status_after_push = punch("status")
        pull, status_after_pull, after_pull = _pulled(tmp_path_factory, store, google_title)
        yield _Ran(
            google,
            status,
            push,
            status_after_push,
            pull,
            status_after_pull,
            store_to_text(store),
            after_pull,
        )


@pytest.fixture(scope="class")
def renamed_deleted(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A task list renamed and then deleted here, Google holding what the last pull stored."""
    yield from _ran(tmp_path_factory, _renamed_then_deleted())


@pytest.fixture(scope="class")
def only_renamed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A task list renamed here and not deleted."""
    yield from _ran(tmp_path_factory, _renamed())


@pytest.fixture(scope="class")
def only_deleted(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A task list deleted here and never renamed."""
    yield from _ran(tmp_path_factory, _deleted())


@pytest.fixture(scope="class")
def deleted_renamed_there(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A task list deleted here while Google renamed it."""
    yield from _ran(tmp_path_factory, _deleted(), "Old at Google")


@pytest.fixture(scope="class")
def renamed_deleted_renamed_there(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Ran]:
    """A task list renamed and deleted here while Google renamed it to a third title."""
    yield from _ran(tmp_path_factory, _renamed_then_deleted(), "Old at Google")


class TestAPushOfATaskListRenamedThenDeleted:
    def test_it_prints_the_lines_of_punch_status_and_that_it_sent_one_change(
        self, renamed_deleted: _Ran
    ) -> None:
        assert renamed_deleted.push.stdout == renamed_deleted.status.stdout + _SENT

    def test_the_exit_status_is_zero(self, renamed_deleted: _Ran) -> None:
        assert renamed_deleted.push.returncode == 0

    def test_it_sends_one_delete_of_the_task_list_and_no_rename(
        self, renamed_deleted: _Ran
    ) -> None:
        assert renamed_deleted.writes() == [("DELETE", list_path("l3"))]

    def test_google_then_holds_no_third_task_list(self, renamed_deleted: _Ran) -> None:
        assert renamed_deleted.google.lists == {"l1": "Errands", "l2": "Later"}

    def test_punch_status_then_says_there_is_no_change(self, renamed_deleted: _Ran) -> None:
        assert renamed_deleted.status_after_push.stdout == _NO_CHANGE


class TestAPullOfATaskListRenamedThenDeleted:
    def test_it_keeps_the_three_changes_and_ends_with_zero(self, renamed_deleted: _Ran) -> None:
        pull = renamed_deleted.pull
        assert (pull.stdout, pull.returncode) == (_KEPT, 0)


class TestAPullOfATaskListRenamedThenDeletedLeavesTheStore:
    """What holds before the fix because the pull stores nothing, and after it because the pull
    keeps the changes: the store file is as it was and `punch status` lists the same lines."""

    def test_it_leaves_the_store_file_as_it_was(self, renamed_deleted: _Ran) -> None:
        assert renamed_deleted.store_after_pull == renamed_deleted.store_before

    def test_punch_status_lists_the_same_lines_as_before_it(self, renamed_deleted: _Ran) -> None:
        assert renamed_deleted.status_after_pull.stdout == renamed_deleted.status.stdout


class TestAPushOfATaskListRenamedAndNotDeleted:
    def test_it_prints_its_one_line_and_that_it_sent_one_change(self, only_renamed: _Ran) -> None:
        assert only_renamed.push.stdout == "~ Later on (task list)\n" + _SENT

    def test_it_sends_one_patch_of_the_task_list(self, only_renamed: _Ran) -> None:
        assert only_renamed.writes() == [("PATCH", list_path("l3"))]

    def test_google_then_holds_the_new_title(self, only_renamed: _Ran) -> None:
        assert only_renamed.google.lists["l3"] == "Later on"


class TestAPushOfATaskListDeletedAndNeverRenamed:
    def test_it_prints_the_lines_of_punch_status_and_that_it_sent_one_change(
        self, only_deleted: _Ran
    ) -> None:
        assert only_deleted.push.stdout == only_deleted.status.stdout + _SENT

    def test_it_sends_one_delete_of_the_task_list(self, only_deleted: _Ran) -> None:
        assert only_deleted.writes() == [("DELETE", list_path("l3"))]

    def test_a_pull_keeps_its_three_changes(self, only_deleted: _Ran) -> None:
        assert (only_deleted.pull.stdout, only_deleted.pull.returncode) == (_KEPT, 0)


class TestATaskListDeletedHereWhileGoogleRenamedIt:
    def test_a_push_is_refused_with_the_line_to_pull_first(
        self, deleted_renamed_there: _Ran
    ) -> None:
        push = deleted_renamed_there.push
        assert (push.stdout, push.returncode) == (_PULL_FIRST, 1)

    def test_a_push_sends_nothing(self, deleted_renamed_there: _Ran) -> None:
        assert deleted_renamed_there.writes() == []

    def test_a_pull_is_refused_as_changed_on_both_sides(self, deleted_renamed_there: _Ran) -> None:
        pull = deleted_renamed_there.pull
        assert (_last_line(pull), pull.returncode) == (_BOTH_SIDES, 1)

    def test_a_pull_leaves_the_store_file_as_it_was(self, deleted_renamed_there: _Ran) -> None:
        run = deleted_renamed_there
        assert run.store_after_pull == run.store_before


class TestATaskListRenamedAndDeletedHereWhileGoogleRenamedItToo:
    def test_a_push_is_refused_with_the_line_to_pull_first(
        self, renamed_deleted_renamed_there: _Ran
    ) -> None:
        push = renamed_deleted_renamed_there.push
        assert (push.stdout, push.returncode) == (_PULL_FIRST, 1)

    def test_a_push_sends_nothing(self, renamed_deleted_renamed_there: _Ran) -> None:
        assert renamed_deleted_renamed_there.writes() == []

    def test_a_pull_is_refused_as_changed_on_both_sides(
        self, renamed_deleted_renamed_there: _Ran
    ) -> None:
        pull = renamed_deleted_renamed_there.pull
        assert (_last_line(pull), pull.returncode) == (_BOTH_SIDES, 1)

    def test_a_pull_leaves_the_store_file_as_it_was(
        self, renamed_deleted_renamed_there: _Ran
    ) -> None:
        run = renamed_deleted_renamed_there
        assert run.store_after_pull == run.store_before


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatATaskListRenamedThenDeletedIs:
    def test_that_it_is_listed_by_the_title_it_had_at_the_last_pull(self) -> None:
        assert "renamed here and then deleted here is listed by the title it had" in _README

    def test_that_it_is_the_same_one_deletion(self) -> None:
        assert "is the same one deletion, not a rename Google is told of" in _README
