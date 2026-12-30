"""The pull given a side: every task and task list changed on both sides stored with the version of
that side, the conflicts shown, a line that says which side was kept and the status 0."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from punchlist.pull import PullOutcome, pull_outcome, run, side_line, stored_line, unchanged_line
from punchlist.side import Side, settled_store
from punchlist.store import (
    Store,
    StoredList,
    merged_store,
    pulled_store,
    store_to_text,
    with_added_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_CLIENT_PATH = Path("client.json")
_TOKEN_PATH = Path("token.json")
_STORE_PATH = Path("store.json")
_API = "http://api.example/tasks/v1"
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


_ALPHA, _BRAVO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ALPHA, _BRAVO))
_HELD = with_retitled_task(_PULLED, 0, 0, "Alpha here")
_NEVER_PULLED = with_added_list(Store(), 0, title="Fresh", list_id="local-f", below=True)
_ALPHA_THERE = _google(replace(_ALPHA, title="Alpha at Google"), _BRAVO)
_BRAVO_THERE = _google(_ALPHA, replace(_BRAVO, title="Bravo at Google"))
_SHOWN = (
    "Alpha (Errands): changed on this machine and at Google",
    "  ~ title      this machine  Alpha here",
    "               Google        Alpha at Google",
)


class TestTheLineOfTheSide:
    def test_for_this_machine_it_says_the_version_was_kept(self) -> None:
        assert side_line(Side.HERE, 2) == (
            "Kept the version of this machine for 2 tasks or task lists changed on both sides."
        )

    def test_for_google_it_says_the_version_was_taken(self) -> None:
        assert side_line(Side.GOOGLE, 2) == (
            "Took the version of Google for 2 tasks or task lists changed on both sides."
        )

    def test_one_is_in_the_singular(self) -> None:
        assert side_line(Side.HERE, 1) == (
            "Kept the version of this machine for 1 task or task list changed on both sides."
        )


@pytest.mark.parametrize("side", Side)
class TestTheOutcomeWithASide:
    def test_a_conflict_is_settled_shown_and_counted(self, side: Side) -> None:
        store = settled_store(_HELD, _ALPHA_THERE, side).store
        assert pull_outcome(_HELD, _ALPHA_THERE, force=False, side=side) == PullOutcome(
            store, stored_line(store), 0, (*_SHOWN, side_line(side, 1))
        )

    def test_with_no_conflict_the_merge_is_stored_as_with_no_side(self, side: Side) -> None:
        store = merged_store(_HELD, _BRAVO_THERE).store
        assert pull_outcome(_HELD, _BRAVO_THERE, force=False, side=side) == PullOutcome(
            store, stored_line(store), 0
        )

    def test_with_nothing_new_at_google_nothing_is_stored(self, side: Side) -> None:
        there = _google(_ALPHA, _BRAVO)
        assert pull_outcome(_HELD, there, force=False, side=side) == PullOutcome(
            None, unchanged_line(_HELD), 0
        )

    def test_with_no_change_made_here_the_store_is_replaced(self, side: Side) -> None:
        store = pulled_store(_PULLED, _ALPHA_THERE)
        assert pull_outcome(_PULLED, _ALPHA_THERE, force=False, side=side) == PullOutcome(
            store, stored_line(store), 0
        )


class _Pull:
    """One run of the pull of a store with a side over fakes, Google holding Alpha retitled."""

    def __init__(self, side: Side, held: Store = _HELD) -> None:
        self.files = {
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", 60.0)),
            _CLIENT_PATH: _CLIENT_TEXT,
            _STORE_PATH: store_to_text(held),
        }
        self.lines: list[str] = []
        self.writes: list[tuple[Path, str]] = []
        self.status = run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self.files.__getitem__,
            post_form=lambda url, data: {},
            get_json=self._get_json,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            write_text=lambda path, text: self.writes.append((path, text)),
            now=lambda: 0.0,
            out=self.lines.append,
            side=side,
        )

    def _get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        if "/users/@me/lists" in url:
            return {"items": [{"id": "l1", "title": "Errands"}]}
        return {"items": [task_to_json(task) for task in _ALPHA_THERE.lists[0].tasks]}


@pytest.mark.parametrize("side", Side)
class TestARunWithASide:
    def test_it_prints_the_conflict_the_side_and_what_it_stored(self, side: Side) -> None:
        store = settled_store(_HELD, _ALPHA_THERE, side).store
        assert _Pull(side).lines == [*_SHOWN, side_line(side, 1), stored_line(store)]

    def test_it_writes_the_store_settled_with_that_side(self, side: Side) -> None:
        store = settled_store(_HELD, _ALPHA_THERE, side).store
        assert _Pull(side).writes == [(_STORE_PATH, store_to_text(store))]

    def test_the_status_is_zero(self, side: Side) -> None:
        assert _Pull(side).status == 0

    def test_a_store_never_pulled_that_holds_a_change_is_still_refused(self, side: Side) -> None:
        assert _Pull(side, _NEVER_PULLED).lines == [
            "Nothing pulled: 1 change made on this machine would be replaced, and the store holds "
            "no pull to merge against. Run punch pull --force to pull anyway."
        ]
