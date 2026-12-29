"""The run of the pull keeps what Google lists beside the store while a conflict waits, and drops it
otherwise."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from punchlist.pull import conflict_line, run
from punchlist.side import Side
from punchlist.store import Store, StoredList, pulled_store, store_to_text, with_retitled_task
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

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
_AS_PULLED = _google(_ALPHA, _BRAVO)
_ALPHA_THERE = _google(replace(_ALPHA, title="Alpha at Google"), _BRAVO)
_BRAVO_THERE = _google(_ALPHA, replace(_BRAVO, title="Bravo at Google"))


class _Pull:
    """One run of the pull over fakes; `done` holds each effect in order: the reading kept, None
    for one dropped, or the word saved."""

    def __init__(
        self,
        google: Store,
        *,
        held: Store = _HELD,
        side: Side | None = None,
        force: bool = False,
        error: OSError | None = None,
        save_error: OSError | None = None,
    ) -> None:
        self.google = google
        self.error = error
        self.save_error = save_error
        self.lines: list[str] = []
        self.done: list[Store | str | None] = []
        files = {
            Path("token.json"): token_to_text(Token("access-1", "refresh-1", 60.0)),
            Path("client.json"): _CLIENT_TEXT,
            Path("store.json"): store_to_text(held),
        }
        self.status = run(
            client_path=Path("client.json"),
            token_path=Path("token.json"),
            store_path=Path("store.json"),
            api_url="http://api.example/tasks/v1",
            read_text=files.__getitem__,
            post_form=lambda url, data: {},
            get_json=self._get_json,
            write_token=lambda path, text: None,
            remove_token=lambda path: None,
            write_text=self._write_text,
            now=lambda: 0.0,
            out=self.lines.append,
            force=force,
            side=side,
            keep_reading=self._keep_reading,
        )

    def _keep_reading(self, read: Store | None) -> None:
        if self.error is not None:
            raise self.error
        self.done.append(read)

    def _write_text(self, path: Path, text: str) -> None:
        if self.save_error is not None:
            raise self.save_error
        self.done.append("saved")

    def _get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        if "/users/@me/lists" in url:
            return {"items": [{"id": "l1", "title": "Errands"}]}
        return {"items": [task_to_json(task) for task in self.google.lists[0].tasks]}


class TestAPullThatStoresNothingForAConflict:
    def test_it_keeps_what_google_lists_and_saves_no_store(self) -> None:
        assert _Pull(_ALPHA_THERE).done == [_ALPHA_THERE]

    def test_a_reading_that_cannot_be_written_is_said_after_the_line_of_the_count(self) -> None:
        assert _Pull(_ALPHA_THERE, error=OSError("disk full")).lines[-2:] == [
            conflict_line(1),
            "The version of Google kept for the view could not be written: disk full.",
        ]


class TestAPullThatLeavesNoConflict:
    def test_a_merge_drops_the_reading_before_it_saves(self) -> None:
        assert _Pull(_BRAVO_THERE).done == [None, "saved"]

    @pytest.mark.parametrize("side", Side)
    def test_a_pull_with_a_side_drops_the_reading_before_it_saves(self, side: Side) -> None:
        assert _Pull(_ALPHA_THERE, side=side).done == [None, "saved"]

    def test_a_pull_that_replaces_the_store_drops_the_reading_before_it_saves(self) -> None:
        assert _Pull(_ALPHA_THERE, force=True).done == [None, "saved"]

    def test_a_pull_of_a_store_with_no_change_drops_the_reading_before_it_saves(self) -> None:
        assert _Pull(_ALPHA_THERE, held=_PULLED).done == [None, "saved"]

    def test_a_pull_with_nothing_new_at_google_drops_the_reading(self) -> None:
        assert _Pull(_AS_PULLED).done == [None]

    def test_a_reading_that_cannot_be_removed_is_said_and_the_store_is_saved(self) -> None:
        pull = _Pull(_BRAVO_THERE, error=OSError("denied"))
        assert (pull.status, pull.done, pull.lines[-1]) == (
            0,
            ["saved"],
            "The version of Google kept for the view could not be removed: denied.",
        )

    def test_a_reading_that_cannot_be_removed_is_said_when_the_store_cannot_be_saved_too(
        self,
    ) -> None:
        pull = _Pull(_BRAVO_THERE, error=OSError("denied"), save_error=OSError("disk full"))
        assert pull.lines == [
            "The store could not be written: disk full. The store is as it was.",
            "The version of Google kept for the view could not be removed: denied.",
        ]
