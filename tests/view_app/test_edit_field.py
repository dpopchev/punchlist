"""The shell of the view over i and Enter in the detail: the row of the title and of the due
date, the editor of the notes, the lines that say why nothing changed, and the keys around them."""

import asyncio
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from textual.geometry import Region
from textual.widgets import Static

from punchlist.editor import NO_EDITOR_LINE, EditorError, EditText, edit_in_editor, no_editor
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import no_day_line
from punchlist.view_app import TitleRow, ViewApp

pytestmark = pytest.mark.view

_DUE = "2027-01-15T00:00:00.000Z"
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (
                Task(
                    "a", "a", "n1", TaskStatus.NEEDS_ACTION, _DUE, None, "", None, "10", False, ()
                ),
                Task("b", "b", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "20", False, ()),
            ),
        ),
    )
)
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."
_DETAIL = ["l", "l"]
_NOTES = [*_DETAIL, "j"]
_DUE_KEYS = [*_DETAIL, "j", "j"]


@dataclass
class _Editor:
    """A fake editor: it keeps what it is given and saves `saves`, or raises `fails` when given."""

    saves: str = "edited"
    fails: str = ""
    given: list[str] = field(default_factory=list)

    def __call__(self, notes: str) -> str:
        self.given.append(notes)
        if self.fails:
            raise EditorError(self.fails)
        return self.saves


@dataclass(frozen=True)
class _Seen:
    """The screen after the keys: the focus, the line, the row at the bottom and the saves."""

    focused: str
    line: str
    row_shown: bool
    row_value: str
    row_hint: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], editor: _Editor | None = None, *, full: bool = False) -> _Seen:
    """Run the app with a fake save and a fake editor, press the keys, and read the screen.

    With `full` the first save fails, as a disk that is full does.
    """
    saved: list[Store] = []

    def save(stored: Store) -> None:
        saved.append(stored)
        if full and len(saved) == 1:
            raise OSError("disk full")

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "n", editor or _Editor())
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            row = app.query_one(TitleRow)
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                focused[0],
                str(app.query_one("#sync", Static).render()),
                row.display,
                row.value,
                row.placeholder,
                tuple(saved),
            )

    return asyncio.run(drive())


def _typed_due(text: str) -> list[str]:
    """The keys that open the row of the due date, empty it and type the text and Enter."""
    names = {"-": "minus"}
    return [*_DUE_KEYS, "i", *["backspace"] * 10, *[names.get(c, c) for c in text], "enter"]


class TestTheRowOfTheDueDate:
    def test_it_holds_the_day(self) -> None:
        assert _seen([*_DUE_KEYS, "i"]).row_value == "2027-01-15"

    def test_emptied_it_says_how_a_day_is_typed(self) -> None:
        hint = _seen([*_DUE_KEYS, "i", *["backspace"] * 10]).row_hint
        assert hint == "Due date as YYYY-MM-DD, empty for none: Enter saves, Esc cancels"

    def test_a_task_with_none_opens_it_empty(self) -> None:
        seen = _seen(["l", "j", "l", "j", "j", "i"])
        assert (seen.row_shown, seen.row_value) == (True, "")

    def test_enter_on_it_saves_the_day_once(self) -> None:
        saved = _seen(_typed_due("2027-02-01")).saved
        assert [store.lists[0].tasks[0].due for store in saved] == ["2027-02-01T00:00:00.000Z"]

    def test_a_text_that_is_no_day_is_said_in_the_line(self) -> None:
        assert _seen(_typed_due("2027-02-30")).line == no_day_line("2027-02-30")

    def test_a_text_that_is_no_day_saves_nothing(self) -> None:
        assert _seen(_typed_due("2027-02-30")).saved == ()

    def test_a_text_that_is_no_day_closes_the_row(self) -> None:
        assert _seen(_typed_due("2027-02-30")).row_shown is False

    def test_a_save_that_fails_shows_the_line_of_the_unsaved_change(self) -> None:
        assert _seen(_typed_due("2027-02-01"), full=True).line == _UNSAVED_LINE

    def test_while_it_is_open_j_types_its_letter(self) -> None:
        assert _seen([*_DUE_KEYS, "i", "j"]).row_value == "2027-01-15j"

    def test_while_it_is_open_enter_saves_and_opens_no_second_row(self) -> None:
        assert _seen([*_DUE_KEYS, "i", "enter"]).row_shown is False

    def test_esc_closes_it_and_saves_nothing(self) -> None:
        assert _seen([*_DUE_KEYS, "i", "backspace", "escape"]).saved == ()


class TestTheNotesInTheEditor:
    def test_the_editor_is_given_the_notes(self) -> None:
        editor = _Editor()
        _seen([*_NOTES, "i"], editor)
        assert editor.given == ["n1"]

    def test_what_it_saved_is_saved_once(self) -> None:
        saved = _seen([*_NOTES, "i"]).saved
        assert [store.lists[0].tasks[0].notes for store in saved] == ["edited"]

    def test_no_row_opens(self) -> None:
        assert _seen([*_NOTES, "i"]).row_shown is False

    def test_the_focus_stays_on_the_detail(self) -> None:
        assert _seen([*_NOTES, "i"]).focused == "detail"

    def test_an_editor_that_fails_is_said_in_the_line(self) -> None:
        assert _seen([*_NOTES, "i"], _Editor(fails="It failed.")).line == "It failed."

    def test_an_editor_that_fails_saves_nothing(self) -> None:
        assert _seen([*_NOTES, "i"], _Editor(fails="It failed.")).saved == ()

    def test_the_next_change_brings_the_line_of_the_sync_back(self) -> None:
        seen = _seen([*_NOTES, "i", "h", "x"], _Editor(fails="It failed."))
        assert seen.line == _SYNC_LINE

    def test_a_save_that_fails_shows_the_line_of_the_unsaved_change(self) -> None:
        assert _seen([*_NOTES, "i"], full=True).line == _UNSAVED_LINE

    def test_u_takes_the_notes_back(self) -> None:
        saved = _seen([*_NOTES, "i", "u"]).saved
        assert [store.lists[0].tasks[0].notes for store in saved] == ["edited", "n1"]

    def test_a_d_in_the_detail_arms_nothing_and_i_still_edits(self) -> None:
        editor = _Editor()
        _seen([*_NOTES, "d", "i"], editor)
        assert editor.given == ["n1"]

    def test_a_pending_d_on_the_tasks_uses_up_the_enter(self) -> None:
        assert _seen(["l", "d", "enter"]).focused == "tasks"


class TestNoEditorGiven:
    def test_the_app_says_no_editor_is_set(self) -> None:
        async def drive() -> str:
            app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda stored: None, lambda: "n")
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.press(*_NOTES, "i")
                await pilot.pause()
                return str(app.query_one("#sync", Static).render())

        assert asyncio.run(drive()) == NO_EDITOR_LINE

    def test_the_default_is_the_editor_of_none(self) -> None:
        with pytest.raises(EditorError):
            no_editor("n1")


class TestEnter:
    def test_on_the_title_of_the_detail_it_opens_the_row_holding_the_title(self) -> None:
        assert _seen([*_DETAIL, "enter"]).row_value == "a"

    def test_on_the_due_date_it_opens_the_row_holding_the_day(self) -> None:
        assert _seen([*_DUE_KEYS, "enter"]).row_value == "2027-01-15"

    def test_on_the_notes_it_gives_them_to_the_editor(self) -> None:
        editor = _Editor()
        _seen([*_NOTES, "enter"], editor)
        assert editor.given == ["n1"]

    def test_on_the_task_lists_it_moves_the_focus_to_the_tasks(self) -> None:
        assert _seen(["enter"]).focused == "tasks"

    def test_on_the_tasks_it_moves_the_focus_to_the_detail(self) -> None:
        assert _seen(["l", "enter"]).focused == "detail"

    def test_on_the_tasks_it_opens_no_row(self) -> None:
        assert _seen(["l", "enter"]).row_shown is False

    def test_l_on_the_detail_opens_no_row(self) -> None:
        assert _seen([*_DETAIL, "l"]).row_shown is False


def _no_refusal() -> None:
    """The refusal of an editor that may run: none, so the editor is given the notes."""
    return None


class _Suspending(ViewApp):
    """The app as it runs in a terminal, its suspension a fake that resumes only when its body
    ends without an error, as the suspension of Textual does."""

    def __init__(self, editor: EditText, refusal: Callable[[], str | None] = _no_refusal) -> None:
        super().__init__(
            _STORE,
            Sync.LOCAL_ONLY,
            lambda stored: None,
            lambda: "n",
            editor,
            refusal_of_editor=refusal,
        )
        self.steps: list[str] = []

    @property
    def is_headless(self) -> bool:
        return False

    @contextmanager
    def suspend(self) -> Iterator[None]:
        self.steps.append("suspended")
        yield
        self.steps.append("resumed")


def _drive(
    editor: EditText, refusal: Callable[[], str | None] = _no_refusal
) -> tuple[list[str], str]:
    """The steps of the suspension and the line under the columns, after i on the notes."""

    async def drive() -> tuple[list[str], str]:
        app = _Suspending(editor, refusal)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*_NOTES, "i")
            await pilot.pause()
            return app.steps, str(app.query_one("#sync", Static).render())

    return asyncio.run(drive())


def _steps(editor: EditText, refusal: Callable[[], str | None] = _no_refusal) -> list[str]:
    """The steps of the suspension while i on the notes gives them to the editor."""
    return _drive(editor, refusal)[0]


class TestTheTerminalIsGivenBack:
    def test_after_an_editor_that_saved(self) -> None:
        assert _steps(_Editor()) == ["suspended", "resumed"]

    def test_after_an_editor_that_failed(self) -> None:
        assert _steps(_Editor(fails="It failed.")) == ["suspended", "resumed"]


_UNSPLITTABLE_LINE = "The variable EDITOR cannot be split as a shell would: No closing quotation."


class TestARefusalHoldsTheTerminal:
    def test_with_no_editor_set_the_terminal_is_not_given_away(self) -> None:
        assert _steps(no_editor, lambda: NO_EDITOR_LINE) == []

    def test_with_no_editor_set_the_line_says_so(self) -> None:
        assert _drive(no_editor, lambda: NO_EDITOR_LINE)[1] == NO_EDITOR_LINE

    def test_with_an_editor_that_cannot_be_split_the_terminal_is_not_given_away(self) -> None:
        assert _steps(_Editor(), lambda: _UNSPLITTABLE_LINE) == []

    def test_with_an_editor_that_cannot_be_split_the_editor_is_not_asked(self) -> None:
        editor = _Editor()
        _steps(editor, lambda: _UNSPLITTABLE_LINE)
        assert editor.given == []

    def test_with_an_editor_that_cannot_be_split_the_line_says_so(self) -> None:
        assert _drive(_Editor(), lambda: _UNSPLITTABLE_LINE)[1] == _UNSPLITTABLE_LINE


def _drawn_line(editor: EditText) -> str:
    """The row under the columns as the terminal draws it at 80 wide, after i on the notes."""

    async def drive() -> str:
        app = _Suspending(editor)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*_NOTES, "i")
            await pilot.pause()
            line = app.query_one("#sync", Static)
            outer = line.outer_size
            strips = line.render_lines(Region(0, 0, outer.width, outer.height))
            return strips[0].text[1:-1].rstrip()

    return asyncio.run(drive())


class TestTheLineUnderTheColumnsIsDrawnWhole:
    def test_the_line_of_an_editor_that_cannot_be_started_ends_with_its_reason(
        self, tmp_path: Path
    ) -> None:
        missing = tmp_path / "nonexistent-editor-s0027"
        drawn = _drawn_line(lambda text: edit_in_editor(str(missing), text))
        assert drawn.endswith("No such file or directory.")
