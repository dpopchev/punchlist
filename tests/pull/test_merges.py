"""The pull that keeps the changes made on this machine and takes those of Google: what it stores,
the line it prints and its exit status, once Google is read."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from punchlist.pull import (
    PullOutcome,
    conflict_line,
    pull_outcome,
    run,
    stored_line,
    unchanged_line,
)
from punchlist.store import (
    Store,
    StoredList,
    local_changes,
    merged_store,
    pulled_store,
    store_to_text,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_CLIENT_PATH = Path("client.json")
_TOKEN_PATH = Path("token.json")
_STORE_PATH = Path("store.json")
_API = "http://api.example/tasks/v1"
_NOW = 1000.0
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


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ERRANDS = (_task("a", "Alpha", "1"), _task("b", "Bravo", "2"))
_LATER = (_task("d", "Delta", "1"),)
_GOOGLE = Store(
    (
        StoredList(TaskList("l1", "Errands", ""), _ERRANDS),
        StoredList(TaskList("l2", "Later", ""), _LATER),
    )
)
_PULLED = pulled_store(Store(), _GOOGLE)
_CHANGED = with_toggled_task(_PULLED, 0, 0)  # Alpha done, so Bravo is the first row
_TWO_CHANGED = with_retitled_task(_CHANGED, 0, 0, "Other")
_DELTA_AT_GOOGLE = Store(
    (
        _GOOGLE.lists[0],
        StoredList(TaskList("l2", "Later", ""), (replace(_LATER[0], title="Delta at Google"),)),
    )
)
_ALPHA_AT_GOOGLE = Store(
    (
        StoredList(TaskList("l1", "Errands", ""), (replace(_ERRANDS[0], title="A"), _ERRANDS[1])),
        _GOOGLE.lists[1],
    )
)
_ALPHA_SHOWN = (
    "Alpha (Errands): changed on this machine and at Google",
    "  ~ title      this machine  Alpha",
    "               Google        A",
    "  ~ status     this machine  done",
    "               Google        open",
)


class TestTheLines:
    def test_the_stored_line_of_a_store_with_no_change_is_that_of_before(self) -> None:
        assert stored_line(_PULLED) == "Stored 2 task lists and 3 tasks."

    def test_the_stored_line_says_how_many_changes_made_here_it_kept(self) -> None:
        assert stored_line(_TWO_CHANGED) == (
            "Stored 2 task lists and 3 tasks, keeping 2 changes made on this machine."
        )

    def test_the_stored_line_says_one_change_in_the_singular(self) -> None:
        assert stored_line(_CHANGED) == (
            "Stored 2 task lists and 3 tasks, keeping 1 change made on this machine."
        )

    def test_the_line_of_nothing_new_says_one_change_in_the_singular(self) -> None:
        assert unchanged_line(_CHANGED) == (
            "Nothing new at Google since the last pull; 1 change made on this machine is kept."
        )

    def test_the_line_of_nothing_new_says_more_changes_in_the_plural(self) -> None:
        assert unchanged_line(_TWO_CHANGED) == (
            "Nothing new at Google since the last pull; 2 changes made on this machine are kept."
        )

    def test_the_line_of_one_conflict_is_in_the_singular(self) -> None:
        assert conflict_line(1) == (
            "Nothing pulled: 1 task or task list was changed both on this machine and at Google "
            "since the last pull. Run punch and press c to choose for each, punch pull --mine to "
            "keep the version of this machine for all, or punch pull --theirs to take the version "
            "of Google for all."
        )

    def test_the_line_of_two_conflicts_is_in_the_plural(self) -> None:
        assert conflict_line(2) == (
            "Nothing pulled: 2 tasks or task lists were changed both on this machine and at "
            "Google since the last pull. Run punch and press c to choose for each, punch pull "
            "--mine to keep the version of this machine for all, or punch pull --theirs to take "
            "the version of Google for all."
        )


class TestTheOutcome:
    def test_a_store_with_no_change_is_replaced(self) -> None:
        store = pulled_store(_PULLED, _DELTA_AT_GOOGLE)
        assert pull_outcome(_PULLED, _DELTA_AT_GOOGLE, force=False) == PullOutcome(
            store, stored_line(store), 0
        )

    def test_a_pull_asked_to_go_on_replaces_the_store(self) -> None:
        store = pulled_store(_CHANGED, _ALPHA_AT_GOOGLE)
        assert pull_outcome(_CHANGED, _ALPHA_AT_GOOGLE, force=True) == PullOutcome(
            store, stored_line(store), 0
        )

    def test_with_no_change_at_google_nothing_is_stored(self) -> None:
        assert pull_outcome(_CHANGED, _GOOGLE, force=False) == PullOutcome(
            None, unchanged_line(_CHANGED), 0
        )

    def test_with_a_change_at_google_elsewhere_the_merge_is_stored(self) -> None:
        store = merged_store(_CHANGED, _DELTA_AT_GOOGLE).store
        assert pull_outcome(_CHANGED, _DELTA_AT_GOOGLE, force=False) == PullOutcome(
            store, stored_line(store), 0
        )

    def test_the_merge_stored_keeps_the_changes_made_here(self) -> None:
        outcome = pull_outcome(_CHANGED, _DELTA_AT_GOOGLE, force=False)
        assert local_changes(outcome.store or Store()) == local_changes(_CHANGED)

    def test_a_merge_that_is_stored_shows_no_conflict(self) -> None:
        assert pull_outcome(_CHANGED, _DELTA_AT_GOOGLE, force=False).shown == ()

    def test_with_a_task_changed_on_both_sides_nothing_is_stored_and_both_versions_are_shown(
        self,
    ) -> None:
        assert pull_outcome(_CHANGED, _ALPHA_AT_GOOGLE, force=False) == PullOutcome(
            None, conflict_line(1), 1, _ALPHA_SHOWN
        )


class Pull:
    """One run of the pull over fakes: Google lists the account given, every effect recorded."""

    def __init__(
        self, held: Store, google: Store, *, force: bool = False, expires: float = _NOW + 60
    ) -> None:
        self.google = google
        self.files: dict[Path, str] = {
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", expires)),
            _CLIENT_PATH: _CLIENT_TEXT,
            _STORE_PATH: store_to_text(held),
        }
        self.lines: list[str] = []
        self.requests: list[str] = []
        self.posts: list[str] = []
        self.writes: list[str] = []
        self.status = run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self._read_text,
            post_form=self._post_form,
            get_json=self._get_json,
            write_token=lambda path, text: self.writes.append(text),
            remove_token=lambda path: None,
            write_text=lambda path, text: self.writes.append(text),
            now=lambda: _NOW,
            out=self.lines.append,
            force=force,
        )

    def _read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def _post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append(url)
        return {}

    def _get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        self.requests.append(url)
        path = url.removeprefix(_API).partition("?")[0]
        if path == "/users/@me/lists":
            lists = self.google.lists
            return {"items": [{"id": s.task_list.id, "title": s.task_list.title} for s in lists]}
        list_id = path.split("/")[2]
        held = next(s for s in self.google.lists if s.task_list.id == list_id)
        return {"items": [task_to_json(task) for task in held.tasks]}


class TestARunThatMerges:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(_CHANGED, _DELTA_AT_GOOGLE)

    def test_it_prints_the_stored_line_with_the_changes_kept(self, pull: Pull) -> None:
        assert pull.lines == [
            "Stored 2 task lists and 3 tasks, keeping 1 change made on this machine."
        ]

    def test_the_status_is_zero(self, pull: Pull) -> None:
        assert pull.status == 0

    def test_it_reads_the_task_lists_and_the_tasks_of_each(self, pull: Pull) -> None:
        assert len(pull.requests) == 3

    def test_it_writes_the_merge_as_the_store(self, pull: Pull) -> None:
        assert pull.writes == [store_to_text(merged_store(_CHANGED, _DELTA_AT_GOOGLE).store)]


class TestARunWithNoChangeAtGoogle:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(_CHANGED, _GOOGLE)

    def test_it_prints_the_one_line(self, pull: Pull) -> None:
        assert pull.lines == [unchanged_line(_CHANGED)]

    def test_the_status_is_zero(self, pull: Pull) -> None:
        assert pull.status == 0

    def test_it_reads_the_task_lists_and_the_tasks_of_each(self, pull: Pull) -> None:
        assert len(pull.requests) == 3

    def test_it_writes_nothing(self, pull: Pull) -> None:
        assert pull.writes == []


class TestARunWithATaskChangedOnBothSides:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(_CHANGED, _ALPHA_AT_GOOGLE)

    def test_it_prints_the_conflict_and_then_the_line_of_the_count(self, pull: Pull) -> None:
        assert pull.lines == [*_ALPHA_SHOWN, conflict_line(1)]

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_it_writes_nothing(self, pull: Pull) -> None:
        assert pull.writes == []


class TestARunAskedToGoOnOverAConflict:
    def test_it_replaces_the_store_with_what_google_holds(self) -> None:
        pull = Pull(_CHANGED, _ALPHA_AT_GOOGLE, force=True)
        assert pull.writes == [store_to_text(pulled_store(_CHANGED, _ALPHA_AT_GOOGLE))]


class TestARunOverAChangeInAStoreThatHoldsAPull:
    def test_an_expired_token_is_renewed_since_the_pull_is_not_refused(self) -> None:
        pull = Pull(_CHANGED, _GOOGLE, expires=_NOW - 60)
        assert pull.posts == ["https://oauth.example/token"]
