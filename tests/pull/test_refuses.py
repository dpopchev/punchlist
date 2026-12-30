"""The pull refuses to replace a change made on this machine in a store that holds no pull to merge
it against, as the demo with a task list added, unless it is asked to go on."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.pull import pull_refusal, run
from punchlist.store import (
    Store,
    StoredList,
    store_to_text,
    with_added_list,
    with_added_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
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
_FRESH = Token("access-1", "refresh-1", _NOW + 60)
_ONE = (
    "Nothing pulled: 1 change made on this machine would be replaced, and the store holds no pull "
    "to merge against. Run punch pull --force to pull anyway."
)
_TWO = (
    "Nothing pulled: 2 changes made on this machine would be replaced, and the store holds no pull "
    "to merge against. Run punch pull --force to pull anyway."
)


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_TASKS = (_task("a", "1"), _task("b", "2"))
_PULLED = Store((StoredList(TaskList("l1", "One", ""), _TASKS, based_tasks(_TASKS)),))
_NO_PULL = Store((StoredList(TaskList("l1", "One", ""), _TASKS),))
_DEMO = demo_store()
_ONE_CHANGE = with_added_list(_DEMO, 0, title="Fresh", list_id="local-fresh", below=True)
_TWO_CHANGES = with_added_task(_ONE_CHANGE, 1, 0, title="Golf", task_id="local-g", below=True)


class TestPullRefusalOfTheDemo:
    def test_an_untouched_demo_gives_none(self) -> None:
        assert pull_refusal(_DEMO, force=False) is None

    def test_a_task_added_gives_the_line(self) -> None:
        changed = with_added_task(_DEMO, 0, 0, title="Golf", task_id="local-g", below=True)
        assert pull_refusal(changed, force=False) == _ONE

    def test_a_task_marked_done_gives_the_line(self) -> None:
        assert pull_refusal(with_toggled_task(_DEMO, 0, 0), force=False) == _ONE

    def test_a_task_marked_done_and_marked_back_gives_none(self) -> None:
        last_row = len(_DEMO.lists[0].tasks) - 1  # a task marked done is drawn below the open ones
        changed = with_toggled_task(with_toggled_task(_DEMO, 0, 0), 0, last_row)
        assert pull_refusal(changed, force=False) is None

    def test_a_task_deleted_gives_the_line(self) -> None:
        assert pull_refusal(with_removed_task(_DEMO, 0, 0), force=False) == _ONE

    def test_a_task_list_renamed_gives_the_line(self) -> None:
        assert pull_refusal(with_retitled_list(_DEMO, 0, "Golf"), force=False) == _ONE

    def test_a_task_list_deleted_counts_it_and_each_of_its_tasks(self) -> None:
        line = pull_refusal(with_removed_list(_DEMO, 0), force=False) or ""
        count = 1 + len(_DEMO.lists[0].tasks)
        assert line.startswith(f"Nothing pulled: {count} changes made on this machine")

    def test_a_store_with_no_task_list_of_the_demo_and_no_base_keeps_its_count(self) -> None:
        assert pull_refusal(with_toggled_task(_NO_PULL, 0, 0), force=False) is None


class TestPullRefusal:
    def test_a_store_with_no_change_gives_none(self) -> None:
        assert pull_refusal(_PULLED, force=False) is None

    def test_one_change_gives_the_line_in_the_singular(self) -> None:
        assert pull_refusal(_ONE_CHANGE, force=False) == _ONE

    def test_the_line_says_the_store_holds_no_pull_to_merge_against(self) -> None:
        assert "holds no pull to merge against" in (pull_refusal(_ONE_CHANGE, force=False) or "")

    def test_two_changes_give_the_line_in_the_plural(self) -> None:
        assert pull_refusal(_TWO_CHANGES, force=False) == _TWO

    def test_a_pull_asked_to_go_on_gives_none(self) -> None:
        assert pull_refusal(_ONE_CHANGE, force=True) is None

    def test_a_store_with_no_base_gives_none(self) -> None:
        assert pull_refusal(_NO_PULL, force=False) is None

    def test_a_store_that_holds_a_pull_and_a_change_gives_none_since_it_is_merged(self) -> None:
        assert pull_refusal(with_toggled_task(_PULLED, 0, 0), force=False) is None

    def test_a_store_that_holds_a_task_list_removed_gives_none_since_it_is_merged(self) -> None:
        assert pull_refusal(with_removed_list(_PULLED, 0), force=False) is None


class Pull:
    """One run of the pull over fakes: the held store, the token, what was asked and written."""

    def __init__(
        self,
        held: str | None,
        *,
        force: bool = False,
        token: Token | None = _FRESH,
        client: str | None = _CLIENT_TEXT,
    ) -> None:
        self.files: dict[Path, str] = {}
        if token is not None:
            self.files[_TOKEN_PATH] = token_to_text(token)
        if client is not None:
            self.files[_CLIENT_PATH] = client
        if held is not None:
            self.files[_STORE_PATH] = held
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

    def _get_json(self, url: str, bearer: str) -> dict[str, object]:
        self.requests.append(url)
        return {"items": []}


class TestARunOverAChange:
    @pytest.fixture
    def pull(self) -> Pull:
        return Pull(store_to_text(_ONE_CHANGE))

    def test_it_prints_the_one_line(self, pull: Pull) -> None:
        assert pull.lines == [_ONE]

    def test_the_status_is_one(self, pull: Pull) -> None:
        assert pull.status == 1

    def test_no_request_is_sent(self, pull: Pull) -> None:
        assert pull.requests == []

    def test_nothing_is_written(self, pull: Pull) -> None:
        assert pull.writes == []


class TestARunAskedToGoOn:
    def test_the_status_is_zero(self) -> None:
        assert Pull(store_to_text(_ONE_CHANGE), force=True).status == 0

    def test_the_store_is_written(self) -> None:
        assert len(Pull(store_to_text(_ONE_CHANGE), force=True).writes) == 1


class TestARunBeforeTheRenewal:
    def test_an_expired_token_is_not_renewed_over_a_change(self) -> None:
        expired = Token("access-1", "refresh-1", _NOW - 60)
        assert Pull(store_to_text(_ONE_CHANGE), token=expired).posts == []


class TestARunWithNoChange:
    def test_the_status_is_zero(self) -> None:
        assert Pull(store_to_text(_PULLED)).status == 0


class TestARunWithAStoreThatCannotBeRead:
    def test_it_pulls_as_it_does_today(self) -> None:
        assert Pull("not a store").status == 0


class TestARunWithTheLoginMissing:
    def test_the_login_is_said_first(self) -> None:
        pull = Pull(store_to_text(_ONE_CHANGE), token=None)
        assert pull.lines == ["No login is stored. Run punch login first."]


class TestARunWithTheClientFileMissing:
    def test_the_client_file_is_said_first(self) -> None:
        pull = Pull(store_to_text(_ONE_CHANGE), client=None)
        assert pull.lines[0].startswith("The client file is missing or unusable")
