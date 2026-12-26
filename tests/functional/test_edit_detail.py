"""The criterion of S-0027: the notes and the due date of a task are edited from the detail.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved and a fake editor of the notes, a callable that never starts a
process; a new run starts from the last store kept, as its text reads back; never main(). The data
is invented. The first task list holds Alpha, with two lines of notes and a due date, and Bravo,
with neither, and has a base, as a store a pull left; the second holds none. The bottom row is the
Input with the id `title`. The module of the editor comes with a later Task of this work item, so
its error is read by name when a fake editor raises it, and this file imports today.
"""

import asyncio
import importlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from itertools import count

import pytest
from textual.geometry import Region
from textual.widgets import Input, Static

from punchlist.pull import pull_refusal
from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
)
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_EDITED = pytest.mark.xfail(strict=True, reason="S-0027: the detail has no field to edit yet")

_DUE = "2027-01-15T00:00:00.000Z"


def _task(id: str, title: str, notes: str, due: str | None, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, position, False, ())


_TASKS = (
    _task("a", "Alpha", "First line\nSecond line", _DUE, "10"),
    _task("b", "Bravo", "", None, "20"),
)
_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)
_ALPHA_DETAIL = "Title: Alpha\nNotes:\n  First line\n  Second line\nDue: 2027-01-15\nStatus: open"
_SYNC_LINE = "Local only: no sync is set up."
_TO_DETAIL = ["l", "l"]
_TO_NOTES = [*_TO_DETAIL, "j"]
_TO_DUE = [*_TO_DETAIL, "j", "j"]
_TO_BRAVO = ["l", "j", "l"]
_TO_BRAVO_DUE = [*_TO_BRAVO, "j", "j"]
_TO_CLEARED = ["j", "l", "l"]
_U = ["u"]


def _typed(text: str) -> list[str]:
    """The keys that type the text, a space being the key `space` and a dash `minus`."""
    names = {" ": "space", "-": "minus"}
    return [names.get(char, char) for char in text]


def _due_typed(keys: Sequence[str], text: str, erase: int = 10) -> list[str]:
    """The keys, then i, `erase` backspaces, the text typed and Enter."""
    return [*keys, "i", *["backspace"] * erase, *_typed(text), "enter"]


def _retitled(keys: Sequence[str] = _TO_DETAIL) -> list[str]:
    """The keys, then i, Z typed at the end of the title and Enter."""
    return [*keys, "i", "Z", "enter"]


# Edits the notes: gives the text the editor saved from the notes it was given.
EditNotes = Callable[[str], str]


@dataclass
class _Editor:
    """A fake editor of the notes: it keeps each text it is given and saves the text it holds."""

    saves: str
    given: list[str]

    def __call__(self, notes: str) -> str:
        self.given.append(notes)
        return self.saves


def _editor(saves: str = "Other notes") -> _Editor:
    """A fake editor that saves `saves`, whatever it is given."""
    return _Editor(saves, [])


def _failing_editor(line: str) -> EditNotes:
    """A fake editor that ends with an error whose line is `line`."""

    def edit(notes: str) -> str:
        error = importlib.import_module("punchlist.editor").EditorError
        raise error(line)

    return edit


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the line under them, the bottom row and the saves."""

    tasks: str
    detail: str
    marked: str
    line: str
    focused: str
    title: str | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view holds."""
    return str(app.query_one(f"#{column}", Static).render())


def _painted(widget: Static) -> tuple[list[str], str]:
    """The rows the column paints inside its padding, and the text of them drawn in reverse."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    rows = [strip.text[start:-1].rstrip() for strip in strips]
    marked = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return [row for row in rows if row], marked.strip()


def _scenario(
    keys: Sequence[str],
    store: Store = _STORE,
    editor: EditNotes | None = None,
    size: tuple[int, int] = (80, 24),
) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved.

    The editor of the notes is given to the app only when the scenario has one.
    """
    saved: list[Store] = []
    numbers = count(1)

    async def drive() -> _Seen:
        extra = {} if editor is None else {"edit_notes": editor}
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append, lambda: f"n{next(numbers)}", **extra)
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows = [row for row in app.query("#title").results(Input) if row.display]
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                _text(app, "tasks"),
                _text(app, "detail"),
                _painted(app.query_one("#detail", Static))[1],
                _text(app, "sync"),
                focused[0],
                rows[0].value if rows else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _painted_detail(keys: Sequence[str], store: Store, size: tuple[int, int]) -> list[str]:
    """The rows the detail paints after the keys, in a terminal of that size."""

    async def drive() -> list[str]:
        app = ViewApp(store, Sync.LOCAL_ONLY, lambda _: None, lambda: "n")
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _painted(app.query_one("#detail", Static))[0]

    return asyncio.run(drive())


def _kept(seen: _Seen, store: Store = _STORE) -> Store:
    """The store the scenario left saved, as the file holds it and reads back."""
    return store_from_text(store_to_text((store, *seen.saved)[-1]))


def _alpha(store: Store) -> Task:
    """The task Alpha of the store."""
    return store.lists[0].tasks[0]


def _bravo(store: Store) -> Task:
    """The task Bravo of the store."""
    return store.lists[0].tasks[1]


def _saved_alpha(seen: _Seen) -> Task:
    """Alpha as the last store saved holds it, as the store of the start holds it when none was."""
    return _alpha((_STORE, *seen.saved)[-1])


def _new_run(seen: _Seen, keys: Sequence[str] = ()) -> _Seen:
    """A new run of the view over the store the scenario left, as its text reads back."""
    return _scenario(keys, _kept(seen))


def _marked_whole(seen: _Seen) -> tuple[str, str]:
    """The text of the detail drawn in reverse, and the whole text the detail holds."""
    return seen.marked, seen.detail


@_NOT_EDITED
class TestJAndKMoveBetweenTheFields:
    def test_j_selects_the_notes_and_moves_no_line(self) -> None:
        assert _marked_whole(_scenario(_TO_NOTES)) == ("Notes:", _ALPHA_DETAIL)

    def test_j_twice_selects_the_due_date(self) -> None:
        assert _scenario(_TO_DUE).marked == "Due: 2027-01-15"

    def test_j_on_the_due_date_keeps_it_selected(self) -> None:
        assert _scenario([*_TO_DUE, "j"]).marked == "Due: 2027-01-15"

    def test_k_goes_back_to_the_notes(self) -> None:
        assert _marked_whole(_scenario([*_TO_DUE, "k"])) == ("Notes:", _ALPHA_DETAIL)

    def test_j_moves_no_line_of_the_detail_out_of_it(self) -> None:
        assert _scenario(_TO_NOTES).detail == _ALPHA_DETAIL

    def test_a_task_with_no_notes_and_no_due_date_offers_both(self) -> None:
        assert _scenario(_TO_BRAVO).detail == "Title: Bravo\nNotes:\nDue:\nStatus: open"

    def test_the_due_date_of_a_task_with_none_can_be_selected(self) -> None:
        assert _scenario(_TO_BRAVO_DUE).marked == "Due:"


class TestJAndKKeepWhatTheyDoNotMove:
    def test_the_title_is_selected_when_the_detail_takes_the_focus(self) -> None:
        assert _scenario(_TO_DETAIL).marked == "Title: Alpha"

    def test_another_task_shows_its_title_selected(self) -> None:
        assert _scenario([*_TO_DUE, "h", "j", "l"]).marked == "Title: Bravo"

    def test_k_on_the_title_selects_no_other_task(self) -> None:
        assert _scenario([*_TO_DETAIL, "k", "j", "j", "j"]).tasks == "> [ ] Alpha\n  [ ] Bravo"

    def test_j_and_k_save_nothing(self) -> None:
        assert _scenario([*_TO_DUE, "k", "k"]).saved == ()

    def test_with_the_focus_on_the_tasks_nothing_in_the_detail_is_reversed(self) -> None:
        assert _scenario(["l", "j"]).marked == ""


def _long_notes(lines: int, width: int) -> Store:
    """The store with the notes of Alpha `lines` lines of `width` letters, the words five long."""
    word = "abcd "
    line = (word * (width // len(word) + 1))[:width].rstrip()
    notes = "\n".join([line] * lines)
    tasks = (replace(_TASKS[0], notes=notes), _TASKS[1])
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


@_NOT_EDITED
class TestTheSelectedFieldStaysInSight:
    def test_the_due_date_below_notes_longer_than_the_terminal_is_painted(self) -> None:
        assert "Due: 2027-01-15" in _painted_detail(_TO_DUE, _long_notes(30, 10), (80, 12))

    def test_the_due_date_below_notes_wider_than_the_column_is_painted(self) -> None:
        assert "Due: 2027-01-15" in _painted_detail(_TO_DUE, _long_notes(4, 70), (80, 12))


class TestTheTitleStaysInSight:
    def test_the_title_is_painted_again_after_k_back(self) -> None:
        rows = _painted_detail([*_TO_DUE, "k", "k"], _long_notes(30, 10), (80, 12))
        assert rows[0] == "Title: Alpha"


class TestTheTitleInTheDetail:
    @_NOT_EDITED
    def test_i_opens_the_row_holding_the_title(self) -> None:
        assert _scenario([*_TO_DETAIL, "i"]).title == "Alpha"

    @_NOT_EDITED
    def test_enter_opens_the_row_holding_the_title(self) -> None:
        assert _scenario([*_TO_DETAIL, "enter"]).title == "Alpha"

    @_NOT_EDITED
    def test_enter_on_the_row_shows_the_new_title_in_the_tasks(self) -> None:
        assert _scenario(_retitled()).tasks == "> [ ] AlphaZ\n  [ ] Bravo"

    @_NOT_EDITED
    def test_enter_on_the_row_saves_the_new_title(self) -> None:
        assert _saved_alpha(_scenario(_retitled())).title == "AlphaZ"

    def test_the_focus_stays_on_the_detail(self) -> None:
        assert _scenario(_retitled()).focused == "detail"

    @_NOT_EDITED
    def test_the_title_stays_selected(self) -> None:
        assert _scenario(_retitled()).marked == "Title: AlphaZ"

    def test_esc_saves_nothing(self) -> None:
        assert _scenario([*_TO_DETAIL, "i", "Z", "escape"]).saved == ()

    def test_l_on_the_detail_opens_no_row(self) -> None:
        assert _scenario([*_TO_DETAIL, "l"]).title is None


class TestTheDueDateTyped:
    @_NOT_EDITED
    def test_i_opens_the_row_holding_the_day(self) -> None:
        assert _scenario([*_TO_DUE, "i"]).title == "2027-01-15"

    @_NOT_EDITED
    def test_enter_opens_the_row_holding_the_day(self) -> None:
        assert _scenario([*_TO_DUE, "enter"]).title == "2027-01-15"

    @_NOT_EDITED
    def test_a_day_typed_is_saved_in_the_form_of_google(self) -> None:
        seen = _scenario(_due_typed(_TO_DUE, "2027-02-01"))
        assert _saved_alpha(seen).due == "2027-02-01T00:00:00.000Z"

    @_NOT_EDITED
    def test_a_day_typed_is_shown_in_the_detail(self) -> None:
        assert "Due: 2027-02-01" in _scenario(_due_typed(_TO_DUE, "2027-02-01")).detail

    @_NOT_EDITED
    def test_a_day_typed_is_one_save(self) -> None:
        assert len(_scenario(_due_typed(_TO_DUE, "2027-02-01")).saved) == 1

    @_NOT_EDITED
    def test_a_day_given_to_a_task_with_none_is_saved(self) -> None:
        seen = _scenario(_due_typed(_TO_BRAVO_DUE, "2027-03-01", erase=0))
        assert _bravo(_kept(seen)).due == "2027-03-01T00:00:00.000Z"

    @_NOT_EDITED
    def test_the_row_closes_on_the_save(self) -> None:
        seen = _scenario(_due_typed(_TO_DUE, "2027-02-01"))
        assert (seen.title, len(seen.saved)) == (None, 1)

    @_NOT_EDITED
    def test_the_due_date_stays_selected(self) -> None:
        assert _scenario(_due_typed(_TO_DUE, "2027-02-01")).marked == "Due: 2027-02-01"

    def test_the_line_under_the_columns_stays(self) -> None:
        assert _scenario(_due_typed(_TO_DUE, "2027-02-01")).line == _SYNC_LINE


class TestAnEmptyDueDate:
    @_NOT_EDITED
    def test_it_takes_the_date_away(self) -> None:
        assert _saved_alpha(_scenario(_due_typed(_TO_DUE, ""))).due is None

    @_NOT_EDITED
    def test_the_detail_shows_no_day(self) -> None:
        detail = _scenario(_due_typed(_TO_DUE, "")).detail
        assert detail == "Title: Alpha\nNotes:\n  First line\n  Second line\nDue:\nStatus: open"

    @_NOT_EDITED
    def test_it_is_one_save(self) -> None:
        assert len(_scenario(_due_typed(_TO_DUE, "")).saved) == 1


_NO_DAYS = pytest.mark.parametrize("typed", ["2027-02-30", "2027-13-01", "tomorrow", "15-01-2027"])


class TestAValueThatIsNoDay:
    @_NO_DAYS
    def test_nothing_is_saved(self, typed: str) -> None:
        assert _scenario(_due_typed(_TO_DUE, typed)).saved == ()

    @_NOT_EDITED
    @_NO_DAYS
    def test_one_line_names_the_value(self, typed: str) -> None:
        assert typed in _scenario(_due_typed(_TO_DUE, typed)).line

    @_NOT_EDITED
    @_NO_DAYS
    def test_the_line_says_how_a_day_is_typed(self, typed: str) -> None:
        assert "YYYY-MM-DD" in _scenario(_due_typed(_TO_DUE, typed)).line

    @_NOT_EDITED
    def test_the_line_is_one_line(self) -> None:
        line = _scenario(_due_typed(_TO_DUE, "2027-02-30")).line
        assert [said for said in line.splitlines() if "YYYY-MM-DD" in said] == [line]

    @_NOT_EDITED
    def test_the_detail_keeps_the_day(self) -> None:
        assert _scenario(_due_typed(_TO_DUE, "2027-02-30")).detail == _ALPHA_DETAIL

    @_NOT_EDITED
    def test_i_opens_the_row_holding_the_day_kept(self) -> None:
        assert _scenario([*_due_typed(_TO_DUE, "2027-02-30"), "i"]).title == "2027-01-15"


class TestADueDateThatChangesNothing:
    def test_the_same_day_saves_nothing(self) -> None:
        assert _scenario(_due_typed(_TO_DUE, "2027-01-15")).saved == ()

    def test_enter_on_the_day_as_it_was_saves_nothing(self) -> None:
        assert _scenario([*_TO_DUE, "i", "enter"]).saved == ()

    def test_an_empty_one_on_a_task_with_none_saves_nothing(self) -> None:
        assert _scenario(_due_typed(_TO_BRAVO_DUE, "", erase=0)).saved == ()

    def test_esc_saves_nothing(self) -> None:
        assert _scenario([*_TO_DUE, "i", "backspace", "escape"]).saved == ()


class TestTheNotesInTheEditor:
    @_NOT_EDITED
    def test_i_gives_the_editor_the_notes(self) -> None:
        editor = _editor()
        _scenario([*_TO_NOTES, "i"], editor=editor)
        assert editor.given == ["First line\nSecond line"]

    @_NOT_EDITED
    def test_enter_gives_the_editor_the_notes(self) -> None:
        editor = _editor()
        _scenario([*_TO_NOTES, "enter"], editor=editor)
        assert editor.given == ["First line\nSecond line"]

    @_NOT_EDITED
    def test_what_the_editor_saves_becomes_the_notes(self) -> None:
        assert _saved_alpha(_scenario([*_TO_NOTES, "i"], editor=_editor())).notes == "Other notes"

    @_NOT_EDITED
    def test_the_detail_shows_the_new_notes(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_editor())
        assert seen.detail == "Title: Alpha\nNotes:\n  Other notes\nDue: 2027-01-15\nStatus: open"

    @_NOT_EDITED
    def test_the_new_notes_are_one_save(self) -> None:
        assert len(_scenario([*_TO_NOTES, "i"], editor=_editor()).saved) == 1

    @_NOT_EDITED
    def test_the_notes_stay_selected(self) -> None:
        assert _scenario([*_TO_NOTES, "i"], editor=_editor()).marked == "Notes:"

    @_NOT_EDITED
    def test_a_task_with_no_notes_gives_the_editor_an_empty_text(self) -> None:
        editor = _editor()
        _scenario([*_TO_BRAVO, "j", "i"], editor=editor)
        assert editor.given == [""]

    @_NOT_EDITED
    def test_a_task_with_no_notes_takes_the_notes_saved(self) -> None:
        seen = _scenario([*_TO_BRAVO, "j", "i"], editor=_editor())
        assert _bravo(_kept(seen)).notes == "Other notes"

    @_NOT_EDITED
    def test_notes_saved_as_they_were_save_nothing(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_editor("First line\nSecond line"))
        assert seen.saved == ()

    @_NOT_EDITED
    def test_the_editor_is_not_given_the_notes_on_the_title(self) -> None:
        editor = _editor()
        _scenario([*_TO_DETAIL, "i", "escape"], editor=editor)
        assert editor.given == []


_NO_EDITOR = "No editor is set: set the variable EDITOR to edit the notes."
_EDITOR_ERROR = "The editor ended with the status 1: the notes are as they were."


class TestAnEditorThatChangesNothing:
    @_NOT_EDITED
    def test_with_no_editor_set_one_line_says_so(self) -> None:
        assert _scenario([*_TO_NOTES, "i"], editor=_failing_editor(_NO_EDITOR)).line == _NO_EDITOR

    @_NOT_EDITED
    def test_with_no_editor_set_nothing_is_saved(self) -> None:
        assert _scenario([*_TO_NOTES, "i"], editor=_failing_editor(_NO_EDITOR)).saved == ()

    @_NOT_EDITED
    def test_an_editor_that_ends_with_an_error_is_said_in_one_line(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_failing_editor(_EDITOR_ERROR))
        assert seen.line == _EDITOR_ERROR

    @_NOT_EDITED
    def test_an_editor_that_ends_with_an_error_saves_nothing(self) -> None:
        assert _scenario([*_TO_NOTES, "i"], editor=_failing_editor(_EDITOR_ERROR)).saved == ()

    @_NOT_EDITED
    def test_the_notes_stay_as_they_were(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_failing_editor(_EDITOR_ERROR))
        assert seen.detail == _ALPHA_DETAIL

    @_NOT_EDITED
    def test_the_next_change_brings_the_line_of_the_sync_back(self) -> None:
        keys = [*_TO_NOTES, "i", "k", *_retitled([])]
        assert _scenario(keys, editor=_failing_editor(_EDITOR_ERROR)).line == _SYNC_LINE


class TestEachChangeHoldsAfterANewRun:
    @_NOT_EDITED
    def test_the_title(self) -> None:
        assert _new_run(_scenario(_retitled())).tasks == "> [ ] AlphaZ\n  [ ] Bravo"

    @_NOT_EDITED
    def test_the_due_date(self) -> None:
        seen = _scenario(_due_typed(_TO_DUE, "2027-02-01"))
        assert "Due: 2027-02-01" in _new_run(seen).detail

    @_NOT_EDITED
    def test_the_due_date_taken_away(self) -> None:
        assert "Due:\n" in _new_run(_scenario(_due_typed(_TO_DUE, ""))).detail

    @_NOT_EDITED
    def test_the_notes(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_editor())
        assert "  Other notes" in _new_run(seen).detail

    def test_a_new_run_opens_with_the_title_of_the_detail_unselected(self) -> None:
        assert _new_run(_scenario([])).marked == ""


# Each kind of change made from the detail, the keys and the editor that make it.
_DETAIL_CHANGES = {
    "the title": (_retitled(), None),
    "the due date": (_due_typed(_TO_DUE, "2027-02-01"), None),
    "the due date taken away": (_due_typed(_TO_DUE, ""), None),
    "the notes": ([*_TO_NOTES, "i"], _editor),
}
_DETAIL_KINDS = pytest.mark.parametrize(
    ("keys", "editor"), list(_DETAIL_CHANGES.values()), ids=list(_DETAIL_CHANGES)
)


def _made(keys: Sequence[str], editor: Callable[[], _Editor] | None, more: Sequence[str]) -> _Seen:
    """The scenario of the keys, a new fake editor when it has one, then `more`."""
    return _scenario([*keys, *more], editor=None if editor is None else editor())


@_NOT_EDITED
class TestEachChangeIsUndoneWithU:
    @_DETAIL_KINDS
    def test_u_saves_the_store_of_the_start(
        self, keys: Sequence[str], editor: Callable[[], _Editor] | None
    ) -> None:
        assert _made(keys, editor, _U).saved[-1:] == (_STORE,)

    @_DETAIL_KINDS
    def test_u_saves_the_store_of_the_start_as_text(
        self, keys: Sequence[str], editor: Callable[[], _Editor] | None
    ) -> None:
        saved = _made(keys, editor, _U).saved[-1:]
        assert [store_to_text(store) for store in saved] == [store_to_text(_STORE)]

    @_DETAIL_KINDS
    def test_the_change_and_the_undo_are_two_saves(
        self, keys: Sequence[str], editor: Callable[[], _Editor] | None
    ) -> None:
        assert len(_made(keys, editor, _U).saved) == 2

    @_DETAIL_KINDS
    def test_the_detail_is_as_it_was(
        self, keys: Sequence[str], editor: Callable[[], _Editor] | None
    ) -> None:
        seen = _made(keys, editor, _U)
        assert (seen.detail, len(seen.saved)) == (_ALPHA_DETAIL, 2)


class TestThePullCountsTheChanges:
    @_NOT_EDITED
    def test_new_notes_count_one(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_editor())
        assert local_change_count(_kept(seen)) == 1

    @_NOT_EDITED
    def test_a_new_due_date_counts_one(self) -> None:
        assert local_change_count(_kept(_scenario(_due_typed(_TO_DUE, "2027-02-01")))) == 1

    @_NOT_EDITED
    def test_a_due_date_taken_away_counts_one(self) -> None:
        assert local_change_count(_kept(_scenario(_due_typed(_TO_DUE, "")))) == 1

    @_NOT_EDITED
    def test_a_due_date_given_back_counts_none(self) -> None:
        keys = [*_due_typed(_TO_DUE, "2027-02-01"), *_due_typed([], "2027-01-15")]
        seen = _scenario(keys)
        assert (len(seen.saved), local_change_count(_kept(seen))) == (2, 0)

    @_NOT_EDITED
    def test_notes_given_back_count_none(self) -> None:
        first = _scenario([*_TO_NOTES, "i"], editor=_editor())
        back = _scenario([*_TO_NOTES, "i"], _kept(first), _editor("First line\nSecond line"))
        assert (len(back.saved), local_change_count(_kept(back, _kept(first)))) == (1, 0)

    @_NOT_EDITED
    def test_the_line_of_the_refusal_says_1_change(self) -> None:
        seen = _scenario([*_TO_NOTES, "i"], editor=_editor())
        refusal = pull_refusal(_kept(seen), force=False) or ""
        assert refusal.startswith("Nothing pulled: 1 change ")

    @_NOT_EDITED
    def test_new_notes_then_u_count_none(self) -> None:
        seen = _scenario([*_TO_NOTES, "i", *_U], editor=_editor())
        assert (len(seen.saved), local_change_count(_kept(seen))) == (2, 0)


class TestTheKeysElsewhereStayAsTheyWere:
    def test_enter_on_the_task_lists_focuses_the_tasks(self) -> None:
        assert _scenario(["enter"]).focused == "tasks"

    def test_enter_on_the_tasks_focuses_the_detail(self) -> None:
        assert _scenario(["l", "enter"]).focused == "detail"

    def test_i_on_the_tasks_opens_the_row_holding_the_title(self) -> None:
        assert _scenario(["l", "i"]).title == "Alpha"

    def test_i_on_the_task_lists_opens_the_row_holding_its_title(self) -> None:
        assert _scenario(["i"]).title == "Errands"

    def test_h_on_the_detail_focuses_the_tasks(self) -> None:
        assert _scenario([*_TO_DUE, "h"]).focused == "tasks"


_CLEARED_KEYS = pytest.mark.parametrize("key", ["i", "enter", "j", "k"])


class TestATaskListThatShowsNoTask:
    @_CLEARED_KEYS
    def test_the_detail_takes_no_focus(self, key: str) -> None:
        assert _scenario([*_TO_CLEARED, key]).focused == "tasks"

    @_CLEARED_KEYS
    def test_a_key_saves_nothing(self, key: str) -> None:
        assert _scenario([*_TO_CLEARED, key]).saved == ()

    @_NOT_EDITED
    @_CLEARED_KEYS
    def test_a_key_opens_no_editor(self, key: str) -> None:
        editor = _editor()
        _scenario([*_TO_CLEARED, key], editor=editor)
        assert editor.given == []

    def test_the_detail_is_empty(self) -> None:
        assert _scenario([*_TO_CLEARED, "i", "enter", "j", "k"]).detail == ""
