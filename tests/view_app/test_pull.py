"""The keys g then l of the view app: the pull beside the view, the keys meanwhile and its end.

Through ViewApp with the test driver of Textual; the pull is a callable of this test that waits
until the test lets it go, so what is seen while it runs was not waited for, and gives an end made
here. No address is reached and nothing is read from Google. The data is invented.
"""

import asyncio
import threading
from collections.abc import Sequence
from dataclasses import dataclass, replace

import pytest
from textual.widgets import Input, Static

from punchlist.store import Store, StoredList, pulled_store, with_retitled_task
from punchlist.sync import Sync, Synced
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ColumnText, ViewApp

pytestmark = pytest.mark.view

_READING = "Google is being read: moving goes on, no change is taken until it answers."
_NOT_DONE = "Not done: Google is being read. Press the key again once the pull has ended."


def _task(key: str, title: str, position: str, notes: str = "") -> Task:
    """An invented open task."""
    return Task(
        key, title, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ()
    )


_LONG = "\n".join(f"line {number}" for number in range(60))
_ALPHA, _BRAVO, _CHARLIE = _task("a", "Alpha", "2"), _task("b", "Bravo", "3"), _task("c", "C", "4")
_ZULU = _task("z", "Zulu", "1")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given, and Later with none."""
    return Store(
        (
            StoredList(TaskList("l1", "Errands", ""), tasks),
            StoredList(TaskList("l2", "Later", ""), ()),
        )
    )


_HELD = pulled_store(Store(), _google(_ALPHA, _BRAVO, _CHARLIE))
_PULLED = pulled_store(Store(), _google(_ZULU, _ALPHA, _BRAVO, _CHARLIE))
_STORED = Synced("Stored.", _PULLED)
_CONFLICT_HELD = with_retitled_task(_HELD, 0, 0, "Alpha here")
_CONFLICT = Synced(
    "Nothing pulled.",
    _CONFLICT_HELD,
    _google(replace(_ALPHA, title="Alpha at Google"), _BRAVO, _CHARLIE),
)


@dataclass(frozen=True)
class _Seen:
    """What the keys left: the row under the columns, the row marked in the tasks, the first row
    of the detail shown, the title typed, the screens, the pulls started and the stores saved."""

    line: str
    selected: str
    top: int
    title: str
    screens: int
    pulls: int
    saved: tuple[Store, ...]


def _seen(
    during: Sequence[str],
    *,
    before: Sequence[str] = ("l",),
    after: Sequence[str] | None = None,
    end: Synced | Exception = _STORED,
    held: Store = _HELD,
    sync: Sync = Sync.GOOGLE_TASKS,
) -> _Seen:
    """Press `before`, then g and l, then `during` while the pull waits; with `after` let the pull
    end first and press those too. Read what is shown then."""
    saved: list[Store] = []
    pulls: list[None] = []
    let_go = threading.Event()

    def pull() -> Synced:
        pulls.append(None)
        let_go.wait(60)
        if isinstance(end, Exception):
            raise end
        return end

    async def drive() -> _Seen:
        app = ViewApp(held, sync, saved.append, lambda: "n", pull=pull)

        def line() -> str:
            return str(app.screen_stack[0].query_one("#sync", Static).render())

        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*before, "g", "l", *during)
            await pilot.pause()
            if after is not None:
                waiting = line()
                let_go.set()
                while line() == waiting:
                    await pilot.pause(0.01)
                await pilot.press(*after)
                await pilot.pause()
            view = app.screen_stack[0]
            tasks = str(view.query_one("#tasks", ColumnText).render()).splitlines()
            seen = _Seen(
                line(),
                next((row for row in tasks if row.startswith(">")), ""),
                view.query_one("#detail", ColumnText).top,
                view.query_one("#title", Input).value,
                len(app.screen_stack),
                len(pulls),
                tuple(saved),
            )
        let_go.set()
        return seen

    return asyncio.run(drive())


class TestWhileGoogleIsRead:
    def test_the_row_says_so(self) -> None:
        assert _seen([]).line == _READING

    def test_it_starts_with_the_focus_on_the_task_lists_too(self) -> None:
        assert _seen([], before=[]).pulls == 1

    def test_the_selection_moves(self) -> None:
        assert _seen(["j"]).selected == "> [ ] Bravo"

    def test_a_move_keeps_the_row(self) -> None:
        assert _seen(["j"]).line == _READING

    @pytest.mark.parametrize(
        "key",
        [
            *("x", "J", "K", "o", "O", "i"),
            *("greater_than_sign", "less_than_sign", "d", "u", "c"),
        ],
    )
    def test_a_key_that_changes_something_is_not_done_and_the_row_says_so(self, key: str) -> None:
        seen = _seen([key])
        assert (seen.line, seen.title, seen.screens, seen.saved) == (_NOT_DONE, "", 1, ())

    def test_one_after_a_g_on_the_task_lists_is_not_done_either(self) -> None:
        seen = _seen(["g", "J"], before=[])
        assert (seen.line, seen.saved) == (_NOT_DONE, ())

    def test_enter_that_edits_the_detail_is_not_done(self) -> None:
        assert _seen(["enter"], before=["l", "l"]).line == _NOT_DONE

    def test_enter_that_moves_the_focus_is_done(self) -> None:
        assert _seen(["enter"], before=[]).line == _READING

    def test_dd_deletes_nothing_once_the_pull_has_ended_either(self) -> None:
        assert _seen(["d"], after=["d"]).saved == ()

    def test_a_second_pull_starts_nothing(self) -> None:
        assert _seen(["g", "l"]).pulls == 1

    def test_the_panel_of_the_keys_opens(self) -> None:
        assert _seen(["question_mark"]).screens == 2


class TestOnceThePullHasEnded:
    def test_the_row_says_how(self) -> None:
        assert _seen([], after=[]).line == "Stored."

    def test_the_selection_stays_on_its_task(self) -> None:
        assert _seen(["j"], after=[]).selected == "> [ ] Bravo"

    def test_a_task_that_is_gone_leaves_its_row_to_the_next(self) -> None:
        end = Synced("Stored.", pulled_store(Store(), _google(_ALPHA, _CHARLIE)))
        assert _seen(["j"], after=[], end=end).selected == "> [ ] C"

    def test_a_key_that_changes_something_changes_the_store_pulled(self) -> None:
        saved = _seen([], after=["x"]).saved
        assert [len(store.lists[0].tasks) for store in saved] == [4]

    def test_another_pull_starts(self) -> None:
        assert _seen([], after=["g", "l"]).pulls == 2

    def test_it_draws_behind_the_panel_of_the_keys(self) -> None:
        seen = _seen(["question_mark"], after=[])
        assert (seen.line, seen.screens) == ("Stored.", 2)

    def test_the_line_of_a_view_opened_with_no_login_names_the_sync_after_the_next_change(
        self,
    ) -> None:
        seen = _seen([], after=["x"], sync=Sync.LOCAL_ONLY)
        assert seen.line == "Sync: Google Tasks."


class TestAScrollOfTheDetail:
    _SCROLLED = ("l", "l", "ctrl+d")

    def _held(self) -> Store:
        return pulled_store(Store(), _google(replace(_ALPHA, notes=_LONG)))

    def test_it_stays_where_the_task_is_still_there(self) -> None:
        end = Synced("Stored.", pulled_store(Store(), _google(_ZULU, replace(_ALPHA, notes=_LONG))))
        seen = _seen([], before=self._SCROLLED, after=[], end=end, held=self._held())
        assert seen.top == _seen([], before=self._SCROLLED, held=self._held()).top

    def test_it_ends_where_the_task_is_gone(self) -> None:
        end = Synced("Stored.", pulled_store(Store(), _google(replace(_ZULU, notes=_LONG))))
        assert _seen([], before=self._SCROLLED, after=[], end=end, held=self._held()).top == 0


class TestUndoAfterThePull:
    def test_u_never_saves_the_store_from_before_a_pull_that_stored(self) -> None:
        assert len(_seen([], before=["l", "x"], after=["u"]).saved) == 1

    def test_u_takes_a_change_back_after_a_pull_that_failed(self) -> None:
        seen = _seen([], before=["l", "x"], after=["u"], end=Synced("No login."))
        assert seen.saved[-1] == _HELD


class TestAPullThatMeetsAConflict:
    def test_the_row_says_how_many_wait(self) -> None:
        assert _seen([], after=[], end=_CONFLICT, held=_CONFLICT_HELD).line == (
            "Nothing pulled. 1 conflict with Google waits: c shows it."
        )

    def test_c_shows_them(self) -> None:
        assert _seen([], after=["c"], end=_CONFLICT, held=_CONFLICT_HELD).screens == 2


class TestAPullThatFails:
    def test_the_view_keeps_its_store(self) -> None:
        saved = _seen([], after=["x"], end=Synced("No login.")).saved
        assert [len(store.lists[0].tasks) for store in saved] == [3]

    def test_an_error_with_no_line_of_its_own_is_said(self) -> None:
        assert _seen([], after=[], end=TimeoutError("timed out")).line == (
            "Nothing pulled, the store is as it was: timed out."
        )

    def test_the_keys_act_again_after_it(self) -> None:
        assert len(_seen([], after=["x"], end=TimeoutError("timed out")).saved) == 1


def test_an_end_that_comes_while_the_app_closes_is_dropped() -> None:
    async def drive() -> ViewApp:
        app = ViewApp(_HELD, Sync.GOOGLE_TASKS, lambda store: None, lambda: "n")
        async with app.run_test() as pilot:
            await pilot.press("q")
        app.on_view_app_pull_ended(ViewApp.PullEnded(_STORED))
        return app

    assert asyncio.run(drive()).return_code == 0


@dataclass(frozen=True)
class _Pressed:
    """What keys with no pull under way left: the pulls started, the tasks column and its focus."""

    pulls: int
    tasks: str
    is_on_tasks: bool


def _pressed(keys: Sequence[str]) -> _Pressed:
    """Press the keys in a view whose pull ends at once."""
    pulls: list[None] = []

    def pull() -> Synced:
        pulls.append(None)
        return Synced("Ended.")

    async def drive() -> _Pressed:
        app = ViewApp(_HELD, Sync.GOOGLE_TASKS, lambda store: None, lambda: "n", pull=pull)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            tasks = app.screen_stack[0].query_one("#tasks", ColumnText)
            return _Pressed(len(pulls), str(tasks.render()), tasks.has_class("focused"))

    return asyncio.run(drive())


class TestTheKeysAroundIt:
    @pytest.mark.parametrize("keys", [["p"], ["P"], ["g", "p"], ["g", "P"]])
    @pytest.mark.parametrize("focus", [[], ["l"]], ids=["task lists", "tasks"])
    def test_p_alone_or_after_g_pulls_nothing(self, focus: list[str], keys: list[str]) -> None:
        assert _pressed([*focus, *keys]).pulls == 0

    def test_g_then_another_key_pulls_nothing(self) -> None:
        assert _pressed(["l", "g", "j", "l"]).pulls == 0

    def test_l_alone_moves_the_focus(self) -> None:
        seen = _pressed(["l"])
        assert (seen.pulls, seen.is_on_tasks) == (0, True)

    def test_g_then_l_moves_no_focus(self) -> None:
        seen = _pressed(["g", "l"])
        assert (seen.pulls, seen.is_on_tasks) == (1, False)

    def test_on_the_task_lists_a_key_after_g_acts_as_it_does_alone(self) -> None:
        assert _pressed(["g", "j"]).tasks == _pressed(["j"]).tasks != _pressed([]).tasks

    def test_on_the_tasks_a_key_after_g_is_used_up(self) -> None:
        assert _pressed(["l", "g", "j"]).tasks == _pressed(["l"]).tasks

    def test_a_count_before_it_changes_nothing(self) -> None:
        assert _pressed(["l", "2", "g", "l"]).pulls == 1

    def test_in_the_row_of_a_title_the_keys_type_their_letters(self) -> None:
        assert _pressed(["l", "o", "g", "l"]).pulls == 0
