"""The keys g then p of the view app: the question of a push, its answer, the sending and its end.

Through ViewApp with the test driver of Textual; the question and the push are callables of this
test, and the push waits until the test lets it go, so what is seen while it runs was not waited
for. No address is reached and nothing is sent to Google. The data is invented.
"""

import asyncio
import threading
from collections.abc import Sequence
from dataclasses import dataclass, replace

import pytest
from textual import events
from textual.containers import VerticalScroll
from textual.widgets import Static

from punchlist.detail import DetailField
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_list,
    with_added_task,
    with_retitled_task,
)
from punchlist.sync import PushQuestion, Sync, Synced
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, pushed_view
from punchlist.view_app import ColumnText, PushScreen, ViewApp

pytestmark = pytest.mark.view

_SENDING = "Sending 2 changes to Google: moving goes on, no change is taken meanwhile."
_NOT_DONE = "Not done: changes are being sent. Press the key again once the push has ended."
_LEAVING = "Leaving once the changes are sent; a push that stops is said here instead."
_STANDING = "Sync: Google Tasks."


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA, _BRAVO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given, and Later with none."""
    return Store(
        (
            StoredList(TaskList("l1", "Errands", ""), tasks),
            StoredList(TaskList("l2", "Later", ""), ()),
        )
    )


_HELD = with_added_task(
    with_retitled_task(pulled_store(Store(), _google(_ALPHA, _BRAVO)), 0, 0, "Alpha here"),
    *(0, 0),
    title="Delta",
    task_id="local-d",
    below=True,
)
_LEFT = pulled_store(
    Store(), _google(replace(_ALPHA, title="Alpha here"), _task("made-1", "Delta", "15"), _BRAVO)
)
_SENT = Synced("Sent 2 changes to Google.", _LEFT)
_STOPPED = Synced("Push stopped: 1 change sent, 1 not sent, gp again: no.", _HELD)
_QUESTION = PushQuestion(("~ Alpha here (Errands)", "+ Delta (Errands)"))
_LONG = PushQuestion(tuple(f"~ Task {number} (Errands)" for number in range(60)))


@dataclass(frozen=True)
class _Seen:
    """What the keys left: the row under the columns, the row marked in the tasks, the screens,
    the edge, the first row and the text of the question, all empty with none open, the stores
    pushed and saved, the pulls started and whether the view has ended."""

    line: str
    selected: str
    screens: int
    edge: str
    top: int
    asked: str
    pushed: tuple[Store, ...]
    saved: tuple[Store, ...]
    pulls: int
    has_ended: bool


@dataclass(frozen=True)
class _Given:
    """What the view is given: its store, what the push asks, its end and the reading kept."""

    asked: PushQuestion | str = _QUESTION
    end: Synced | Exception = _SENT
    held: Store = _HELD
    reading: Store | None = None


def _seen(
    keys: Sequence[str], after: Sequence[str] | None = None, given: _Given | None = None
) -> _Seen:
    """Press the keys while a push started by them waits; with `after` let it end first and press
    those too. Read what is shown then."""
    given = given or _Given()
    saved: list[Store] = []
    pushed: list[Store] = []
    pulls: list[None] = []
    let_go = threading.Event()

    def push(store: Store) -> Synced:
        pushed.append(store)
        let_go.wait(60)
        if isinstance(given.end, Exception):
            raise given.end
        return given.end

    def pull() -> Synced:
        pulls.append(None)
        let_go.wait(60)
        return Synced("Pulled.")

    async def drive() -> _Seen:
        app = ViewApp(
            given.held,
            Sync.GOOGLE_TASKS,
            saved.append,
            lambda: "n",
            reading=given.reading,
            pull=pull,
            ask_push=lambda store: given.asked,
            push=push,
        )

        def line() -> str:
            return str(app.screen_stack[0].query_one("#sync", Static).render())

        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            view = app.screen_stack[0]
            if after is not None:
                waiting = line()
                let_go.set()
                while app.is_running and line() == waiting:
                    await pilot.pause(0.01)
                await pilot.press(*after)
                await pilot.pause()
            question = app.screen if isinstance(app.screen, PushScreen) else None
            scroll = question.query_one(VerticalScroll) if question else None
            tasks = str(view.query_one("#tasks", ColumnText).render()).splitlines()
            seen = _Seen(
                line(),
                next((row for row in tasks if row.startswith(">")), ""),
                len(app.screen_stack),
                str(scroll.border_subtitle) if scroll else "",
                round(scroll.scroll_y) if scroll else 0,
                str(question.query_one("#push", Static).render()) if question else "",
                tuple(pushed),
                tuple(saved),
                len(pulls),
                not app.is_running or app.return_code is not None,
            )
            let_go.set()
        return seen

    try:
        return asyncio.run(drive())
    finally:
        let_go.set()


class TestTheQuestion:
    @pytest.mark.parametrize("focus", [[], ["l"], ["l", "l"]], ids=["lists", "tasks", "detail"])
    def test_it_opens_with_the_focus_on_any_column(self, focus: list[str]) -> None:
        assert _seen([*focus, "g", "p"]).screens == 2

    def test_it_lists_the_changes_as_they_are_with_square_brackets_whole(self) -> None:
        given = _Given(PushQuestion(("+ Call [bold]Echo[/] (Errands)", "- [x] (Errands)")))
        assert _seen(["g", "p"], given=given).asked == (
            "+ Call [bold]Echo[/] (Errands)\n- [x] (Errands)"
        )

    def test_its_edge_names_the_key_that_sends_and_how_many(self) -> None:
        assert _seen(["g", "p"]).edge == "y sends 2 changes, any other key sends nothing"

    def test_the_edge_of_one_change_names_one(self) -> None:
        given = _Given(PushQuestion(("~ Alpha here (Errands)",)))
        assert _seen(["g", "p"], given=given).edge == (
            "y sends 1 change, any other key sends nothing"
        )

    def test_the_edge_of_a_list_longer_than_the_terminal_names_the_keys_that_scroll(self) -> None:
        assert _seen(["g", "p"], given=_Given(_LONG)).edge == (
            "y sends 60 changes, j and k scroll, any other key sends nothing"
        )

    @pytest.mark.parametrize(
        ("keys", "top"),
        [
            (["j", "j", "j"], 3),
            (["j", "j", "k"], 1),
            (["ctrl+d"], 11),
            (["ctrl+d", "ctrl+d", "ctrl+u"], 11),
            (["ctrl+d"] * 9, 38),
        ],
    )
    def test_its_keys_scroll_it_as_far_as_its_ends(self, keys: list[str], top: int) -> None:
        assert _seen(["g", "p", *keys], given=_Given(_LONG)).top == top

    @pytest.mark.parametrize("key", ["j", "k", "ctrl+d", "ctrl+u"])
    def test_a_key_that_scrolls_leaves_one_that_fits_open(self, key: str) -> None:
        assert _seen(["g", "p", key]).screens == 2

    def test_nothing_is_pushed_while_it_is_open(self) -> None:
        assert _seen(["g", "p"]).pushed == ()


class TestTheAnswer:
    def test_y_pushes_the_store_that_was_shown(self) -> None:
        assert _seen(["g", "p", "y"]).pushed == (_HELD,)

    @pytest.mark.parametrize("key", ["n", "Y", "escape", "q", "enter", "x", "d", "g", "down"])
    def test_any_other_key_closes_it_and_does_nothing_else(self, key: str) -> None:
        seen = _seen(["l", "g", "p", key])
        assert (seen.screens, seen.pushed, seen.saved, seen.line, seen.has_ended) == (
            1,
            (),
            (),
            _STANDING,
            False,
        )

    def test_a_y_typed_before_the_changes_are_drawn_agrees_to_nothing(self) -> None:
        pushed: list[Store] = []

        def push(store: Store) -> Synced:
            pushed.append(store)
            return _SENT

        async def drive() -> int:
            app = ViewApp(
                *(_HELD, Sync.GOOGLE_TASKS, lambda store: None, lambda: "n"),
                ask_push=lambda store: _QUESTION,
                push=push,
            )
            async with app.run_test() as pilot:
                await pilot.pause()
                for key in "gpy":
                    app.post_message(events.Key(key, key))
                await pilot.pause()
                return len(app.screen_stack)

        assert (asyncio.run(drive()), pushed) == (2, [])


class TestNothingToAsk:
    def test_the_row_says_why(self) -> None:
        seen = _seen(["g", "p"], given=_Given("No change since the last pull."))
        assert (seen.line, seen.screens) == ("No change since the last pull.", 1)

    def test_while_a_conflict_waits_the_row_says_how_many(self) -> None:
        given = _Given(reading=_google(replace(_ALPHA, title="Alpha at Google"), _BRAVO))
        seen = _seen(["g", "p"], given=given)
        assert (seen.line, seen.screens) == (
            "Nothing pushed. 1 conflict with Google waits: c shows it.",
            1,
        )

    def test_while_a_pull_runs_it_says_so(self) -> None:
        seen = _seen(["g", "l", "g", "p"])
        assert (seen.line, seen.screens) == (
            "Google is being read: moving goes on, no change is taken until it answers.",
            1,
        )


class TestWhileChangesAreSent:
    def test_the_row_says_how_many(self) -> None:
        assert _seen(["g", "p", "y"]).line == _SENDING

    def test_the_selection_moves(self) -> None:
        assert _seen(["l", "g", "p", "y", "j"]).selected == "> [ ] Delta"

    @pytest.mark.parametrize(
        "key",
        [
            *("x", "J", "K", "o", "O", "i"),
            *("greater_than_sign", "less_than_sign", "d", "u", "c"),
        ],
    )
    def test_a_key_that_changes_something_is_not_done_and_the_row_says_so(self, key: str) -> None:
        seen = _seen(["l", "g", "p", "y", key])
        assert (seen.line, seen.screens, seen.saved) == (_NOT_DONE, 1, ())

    @pytest.mark.parametrize("key", ["l", "p"])
    def test_another_pull_or_push_starts_nothing(self, key: str) -> None:
        seen = _seen(["g", "p", "y", "g", key])
        assert (seen.line, seen.screens, seen.pulls, len(seen.pushed)) == (_SENDING, 1, 0, 1)

    @pytest.mark.parametrize("key", ["q", "ctrl+q"])
    def test_q_does_not_leave_yet_and_the_row_says_so(self, key: str) -> None:
        seen = _seen(["g", "p", "y", key])
        assert (seen.line, seen.has_ended) == (_LEAVING, False)


class TestOnceThePushHasEnded:
    def test_the_row_says_how_and_the_view_goes_on(self) -> None:
        seen = _seen(["g", "p", "y"], after=[])
        assert (seen.line, seen.has_ended) == ("Sent 2 changes to Google.", False)

    def test_a_key_that_changes_something_changes_the_store_it_left(self) -> None:
        saved = _seen(["l", "g", "p", "y"], after=["x"]).saved
        assert [[task.id for task in store.lists[0].tasks] for store in saved] == [
            ["a", "made-1", "b"]
        ]

    def test_u_takes_back_no_change_that_was_sent(self) -> None:
        assert len(_seen(["l", "x", "g", "p", "y"], after=["u"]).saved) == 1

    def test_u_takes_a_change_back_where_nothing_was_sent(self) -> None:
        given = _Given(end=Synced("Nothing pushed."))
        assert _seen(["l", "x", "g", "p", "y"], after=["u"], given=given).saved[-1] == _HELD

    def test_an_error_with_no_line_of_its_own_is_said(self) -> None:
        given = _Given(end=TimeoutError("timed out"))
        assert _seen(["g", "p", "y"], after=[], given=given).line == (
            "Nothing pushed, the store is as it was: timed out."
        )

    def test_another_push_asks_again(self) -> None:
        assert _seen(["g", "p", "y"], after=["g", "p"]).screens == 2


class TestQWhileChangesAreSent:
    def test_it_leaves_once_they_are_all_sent(self) -> None:
        assert _seen(["g", "p", "y", "q"], after=[]).has_ended

    @pytest.mark.parametrize("end", [_STOPPED, Synced("Nothing pushed."), TimeoutError("no")])
    def test_it_stays_where_some_are_not(self, end: Synced | Exception) -> None:
        assert not _seen(["g", "p", "y", "q"], after=[], given=_Given(end=end)).has_ended

    def test_the_next_q_then_leaves(self) -> None:
        assert _seen(["g", "p", "y", "q"], after=["q"], given=_Given(end=_STOPPED)).has_ended


_IN_DELTA = View(task_selected=1, focus=Column.DETAIL, field_selected=DetailField.DUE)


class TestTheViewAfterAPush:
    def test_a_task_given_the_id_of_google_stays_selected_with_its_field(self) -> None:
        assert pushed_view(_IN_DELTA, _HELD, _LEFT) == _IN_DELTA

    def test_a_task_list_given_the_id_of_google_stays_selected(self) -> None:
        view = View(list_selected=1)
        held = with_added_list(_LEFT, 0, title="New", list_id="local-n", below=True)
        left = with_added_list(_LEFT, 0, title="New", list_id="list-made-1", below=True)
        assert pushed_view(view, held, left) == view

    def test_a_task_below_one_another_punch_added_is_followed(self) -> None:
        left = with_added_task(_HELD, 0, 0, title="Zulu", task_id="local-z", below=False)
        assert pushed_view(_IN_DELTA, _HELD, left).task_selected == 2


def test_an_end_that_comes_while_the_app_closes_is_dropped() -> None:
    async def drive() -> ViewApp:
        app = ViewApp(_HELD, Sync.GOOGLE_TASKS, lambda store: None, lambda: "n")
        async with app.run_test() as pilot:
            await pilot.press("q")
        app.on_view_app_push_ended(ViewApp.PushEnded(_SENT))
        return app

    assert asyncio.run(drive()).return_code == 0
