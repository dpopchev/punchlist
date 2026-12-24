"""The criterion of S-0014: a task list is moved up or down in the view and keeps its place.

The view is driven through ViewApp with the test driver of Textual, pressing keys, with a fake
save that keeps what was saved; the pull is run through its run with a fake per effect over a
store the user reordered; never main(). The data is invented, so no test reaches Google, opens
a browser or touches a file.
"""

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from textual.widgets import Static

from punchlist.http_json import HttpError
from punchlist.pull import run
from punchlist.store import Store, StoredList, load_store, store_to_text
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_UNTIL_THE_VIEW = pytest.mark.xfail(strict=True, reason="S-0014: J and K move a task list")
_UNTIL_THE_PULL = pytest.mark.xfail(strict=True, reason="S-0014: the pull keeps the order")


def _task(id: str, title: str, position: str) -> Task:
    """An invented task."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (_task("a", "Plan trip", "1"), _task("b", "Book hotel", "2")),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "Post letter", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)
_FIRST_FRAME = "> Trips\n  Errands\n  Nothing"
_TRIPS = "> [ ] Plan trip\n  [ ] Book hotel"
_ERRANDS = "> [ ] Post letter"


def _titles(store: Store) -> list[str]:
    """The titles of the task lists of the store, in its order."""
    return [stored.task_list.title for stored in store.lists]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the lists and the tasks drawn, and each store the save was given."""

    lists: str
    tasks: str
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append)  # pyright: ignore[reportCallIssue]
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            return _Seen(_text(app, "lists"), _text(app, "tasks"), tuple(saved))

    return asyncio.run(drive())


def _next_run(keys: Sequence[str]) -> _Seen:
    """The first frame of a new run over the store the keys left saved."""
    return _scenario([], _scenario(keys).saved[-1])


@_UNTIL_THE_VIEW
class TestJMovesTheSelectedTaskListDown:
    def test_the_task_list_goes_one_place_down(self) -> None:
        assert _scenario(["J"]).lists == "  Errands\n> Trips\n  Nothing"

    def test_its_tasks_stay_beside_it(self) -> None:
        assert _scenario(["J"]).tasks == _TRIPS

    def test_the_selected_task_stays_selected(self) -> None:
        assert _scenario(["l", "j", "h", "J"]).tasks == "  [ ] Plan trip\n> [ ] Book hotel"


@_UNTIL_THE_VIEW
class TestKMovesTheSelectedTaskListUp:
    def test_the_task_list_goes_one_place_up(self) -> None:
        assert _scenario(["j", "K"]).lists == "> Errands\n  Trips\n  Nothing"

    def test_its_tasks_stay_beside_it(self) -> None:
        assert _scenario(["j", "K"]).tasks == _ERRANDS

    def test_k_after_j_puts_the_task_list_back(self) -> None:
        assert _scenario(["J", "K"]).lists == _FIRST_FRAME


@_UNTIL_THE_VIEW
class TestTheOrderIsSavedAtOnce:
    def test_the_save_is_given_the_store_in_the_new_order(self) -> None:
        assert _titles(_scenario(["J"]).saved[-1]) == ["Errands", "Trips", "Nothing"]

    def test_each_move_is_saved(self) -> None:
        assert len(_scenario(["J", "J"]).saved) == 2

    def test_the_tasks_of_the_moved_task_list_are_saved_with_it(self) -> None:
        assert [t.title for t in _scenario(["J"]).saved[-1].lists[1].tasks] == [
            "Plan trip",
            "Book hotel",
        ]


@_UNTIL_THE_VIEW
class TestTheOrderHoldsAfterQAndANewRun:
    def test_a_new_run_shows_the_moved_task_list_in_its_place(self) -> None:
        assert _next_run(["J", "q"]).lists == "> Errands\n  Trips\n  Nothing"

    def test_a_new_run_shows_two_moves(self) -> None:
        assert _next_run(["J", "J", "q"]).lists == "> Errands\n  Nothing\n  Trips"

    def test_a_new_run_shows_each_task_list_with_its_tasks(self) -> None:
        assert _next_run(["J", "j", "q"]).tasks == _TRIPS


@_UNTIL_THE_VIEW
class TestKOnTheFirstAndJOnTheLastChangeNothing:
    def test_k_on_the_first_task_list_draws_the_same_lists(self) -> None:
        assert _scenario(["K"]).lists == _FIRST_FRAME

    def test_k_on_the_first_task_list_saves_nothing(self) -> None:
        assert _scenario(["K"]).saved == ()

    def test_j_on_the_last_task_list_draws_the_same_lists(self) -> None:
        assert _scenario(["j", "j", "J"]).lists == _scenario(["j", "j"]).lists

    def test_j_on_the_last_task_list_saves_nothing(self) -> None:
        assert _scenario(["j", "j", "J"]).saved == ()


@_UNTIL_THE_VIEW
class TestJAndKWithTheFocusOnTheTasksOrTheDetailDoNothing:
    def test_j_on_the_tasks_saves_nothing(self) -> None:
        assert _scenario(["l", "J"]).saved == ()

    def test_k_on_the_tasks_saves_nothing(self) -> None:
        assert _scenario(["j", "l", "K"]).saved == ()

    def test_j_on_the_detail_saves_nothing(self) -> None:
        assert _scenario(["l", "l", "J"]).saved == ()

    def test_j_on_the_tasks_leaves_the_task_lists_in_their_places(self) -> None:
        assert _scenario(["l", "J"]).lists == _FIRST_FRAME


_CLIENT_PATH = Path("/fake/config/client.json")
_TOKEN_PATH = Path("/fake/state/token.json")
_STORE_PATH = Path("/fake/state/store.json")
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
_LISTS = "/tasks/v1/users/@me/lists"


@dataclass
class _Machine:
    """One machine: its files, the task lists Google gives, and what the pull wrote."""

    files: dict[Path, str] = field(default_factory=dict)
    google: list[str] = field(default_factory=list)
    status: int = -1

    def read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        path = url.removeprefix("http://api.example").partition("?")[0]
        if path == _LISTS:
            return {"items": [{"id": i, "title": f"google {i}"} for i in self.google]}
        if path.endswith("/tasks"):
            return {"items": []}
        raise HttpError(404, "no such page")

    def write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def remove_text(self, path: Path) -> None:
        self.files.pop(path, None)

    def stored(self) -> list[str]:
        """The ids of the stored task lists, in the stored order."""
        store = load_store(_STORE_PATH, read_text=self.read_text)
        return [stored.task_list.id for stored in store.lists]

    def titles(self) -> list[str]:
        """The titles of the stored task lists, in the stored order."""
        return _titles(load_store(_STORE_PATH, read_text=self.read_text))

    def pull(self) -> int:
        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            raise AssertionError("no renewal is expected")

        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self.read_text,
            post_form=post_form,
            get_json=self.get_json,
            write_token=self.write_text,
            remove_token=self.remove_text,
            write_text=self.write_text,
            now=lambda: _NOW,
            out=lambda line: None,
        )


def _reordered(*google: str) -> _Machine:
    """A machine whose store the user reordered to l2, l3, l1 and which Google now answers."""
    held = Store(tuple(StoredList(TaskList(i, f"held {i}", ""), ()) for i in ("l2", "l3", "l1")))
    machine = _Machine(
        files={
            _CLIENT_PATH: _CLIENT_TEXT,
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
            _STORE_PATH: store_to_text(held),
        },
        google=list(google),
    )
    machine.status = machine.pull()
    return machine


@_UNTIL_THE_PULL
class TestPullKeepsThePlacesOfTheTaskListsTheStoreHolds:
    def test_the_places_hold_when_google_gives_the_same_task_lists(self) -> None:
        assert _reordered("l1", "l2", "l3").stored() == ["l2", "l3", "l1"]

    def test_the_places_hold_whatever_order_google_gives(self) -> None:
        assert _reordered("l3", "l1", "l2").stored() == ["l2", "l3", "l1"]

    def test_the_titles_are_those_google_gives(self) -> None:
        assert _reordered("l1", "l2", "l3").titles() == ["google l2", "google l3", "google l1"]


@_UNTIL_THE_PULL
class TestPullPutsATaskListNewAtGoogleLast:
    def test_it_comes_after_the_task_lists_the_store_holds(self) -> None:
        assert _reordered("l4", "l1", "l2", "l3").stored() == ["l2", "l3", "l1", "l4"]

    def test_two_new_ones_come_in_the_order_google_gives_them(self) -> None:
        assert _reordered("l5", "l1", "l4", "l2", "l3").stored() == [
            "l2",
            "l3",
            "l1",
            "l5",
            "l4",
        ]


@_UNTIL_THE_PULL
class TestPullDropsATaskListDeletedAtGoogle:
    def test_it_is_gone(self) -> None:
        assert _reordered("l1", "l3").stored() == ["l3", "l1"]

    def test_the_others_keep_their_places_beside_a_new_one(self) -> None:
        assert _reordered("l4", "l1", "l3").stored() == ["l3", "l1", "l4"]
