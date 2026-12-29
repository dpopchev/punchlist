"""The push drops the reading a pull that met a conflict kept, before it sends anything."""

from collections.abc import Mapping
from dataclasses import replace

import pytest
from push_fake import CLIENT_PATH, CLIENT_TEXT, NOW, STORE_PATH, TOKEN_PATH, FakePush

from punchlist.http_json import WriteMethod
from punchlist.store import Store, StoredList, pulled_store, store_to_text, with_retitled_task
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.command

_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
_PULLED = pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), (_ALPHA,)),)))
_CHANGED = with_retitled_task(_PULLED, 0, 0, "Alpha here")


class _Push(FakePush):
    """One push of the store, Google holding Alpha with the title given."""

    def __init__(
        self,
        title: str = "Alpha",
        *,
        store: Store = _CHANGED,
        dry_run: bool = False,
        keep_error: Exception | None = None,
    ) -> None:
        self.title = title
        files = {
            TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", NOW + 60)),
            CLIENT_PATH: CLIENT_TEXT,
            STORE_PATH: store_to_text(store),
        }
        super().__init__(files, dry_run=dry_run, keep_error=keep_error)

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        if "/users/@me/lists" in url:
            return {"items": [{"id": "l1", "title": "One"}]}
        return {"items": [task_to_json(replace(_ALPHA, title=self.title))]}

    def _answer(
        self, method: WriteMethod, url: str, body: Mapping[str, object]
    ) -> dict[str, object]:
        return {**task_to_json(_ALPHA), **body}


def test_a_push_that_sends_drops_it_before_the_first_request() -> None:
    assert _Push().kept == [(None, 0)]


def test_a_push_refused_for_a_change_not_yet_pulled_keeps_it() -> None:
    assert _Push("Alpha at Google").kept == []


def test_a_dry_run_keeps_it() -> None:
    assert _Push(dry_run=True).kept == []


def test_a_push_with_no_change_keeps_it() -> None:
    assert _Push(store=_PULLED).kept == []


def test_one_that_cannot_be_removed_ends_the_push_with_nothing_sent() -> None:
    push = _Push(keep_error=OSError("denied"))
    assert (push.status, push.sent) == (1, [])


def test_one_that_cannot_be_removed_is_said_in_the_last_line() -> None:
    assert _Push(keep_error=OSError("denied")).lines[-1] == (
        "Nothing pushed. The version of Google kept for the view could not be removed: denied."
    )
