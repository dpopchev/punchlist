"""The choice of a version for the conflict the panel shows: the store saved once, what the view has
selected after it, and the panel that follows it or comes back when it is undone."""

from dataclasses import dataclass, replace

import pytest

from punchlist.conflict import ConflictBlock
from punchlist.conflict_panel import (
    PANEL_KEYS,
    ConflictPanel,
    chosen_version,
    panel_after_choice,
)
from punchlist.detail import DetailField
from punchlist.side import Side, chosen_store
from punchlist.store import (
    Store,
    StoredList,
    merged_store,
    pulled_store,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Arrangement, Column, View

pytestmark = pytest.mark.command


def _task(key: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(key, key, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_A, _B, _D = _task("a", "10"), _task("b", "20"), _task("d", "10")


def _lists(errands: tuple[Task, ...], later: tuple[Task, ...] | None = (_D,)) -> Store:
    """What Google lists: Errands and Later with the tasks given, no Later for None."""
    lists = [StoredList(TaskList("l1", "Errands", ""), errands)]
    if later is not None:
        lists.append(StoredList(TaskList("l2", "Later", ""), later))
    return Store(tuple(lists))


_PULLED = pulled_store(Store(), _lists((_A, _B)))
_HELD = with_retitled_task(with_retitled_task(_PULLED, 0, 0, "a here"), 0, 1, "b here")
_READING = _lists((replace(_A, title="a there"), replace(_B, title="b there")))
_VIEW = View()


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


@dataclass(frozen=True)
class _Chosen:
    """What a choice gave and the stores it saved."""

    after: Arrangement
    saved: tuple[Store, ...]


def _chosen(
    selected: int = 0,
    side: Side = Side.HERE,
    *,
    view: View = _VIEW,
    held: Store = _HELD,
    reading: Store | None = _READING,
) -> _Chosen:
    """Choose the side for the conflict at that index, with a save that keeps what it is given."""
    saved: list[Store] = []
    after = chosen_version(view, held, saved.append, reading, selected, side)
    return _Chosen(after, tuple(saved))


class TestTheStoreAfterAChoice:
    @pytest.mark.parametrize("side", list(Side))
    def test_the_conflict_shown_takes_the_version_of_the_side(self, side: Side) -> None:
        shown = merged_store(_HELD, _READING).conflicts[1]
        wanted = chosen_store(_HELD, _READING, shown, side)
        assert _chosen(1, side).after.store == wanted

    def test_it_is_saved_whole_and_once(self) -> None:
        chosen = _chosen()
        assert chosen.saved == (chosen.after.store,)

    def test_the_last_choice_is_saved_once_with_its_merge(self) -> None:
        one_left = _chosen().after.store
        assert len(_chosen(held=one_left).saved) == 1

    def test_a_save_that_fails_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            chosen_version(_VIEW, _HELD, _full, _READING, 0, Side.HERE)

    def test_with_no_reading_nothing_changes_and_nothing_is_saved(self) -> None:
        assert _chosen(reading=None) == _Chosen(Arrangement(_VIEW, _HELD), ())

    def test_past_the_last_conflict_nothing_changes_and_nothing_is_saved(self) -> None:
        assert _chosen(2) == _Chosen(Arrangement(_VIEW, _HELD), ())


class TestTheViewAfterAChoice:
    def test_the_selected_task_is_followed_to_its_new_row(self) -> None:
        held = with_retitled_task(_PULLED, 0, 0, "a here")
        reading = _lists((replace(_A, title="a there"), _task("c", "05"), _B))
        view = View(focus=Column.DETAIL, task_selected=1, field_selected=DetailField.NOTES)
        assert _chosen(view=view, held=held, reading=reading).after.view == replace(
            view, task_selected=2
        )

    def test_a_selected_task_that_goes_leaves_the_row_to_the_one_after_it(self) -> None:
        held = with_retitled_task(_PULLED, 0, 0, "a here")
        view = View(focus=Column.TASKS)
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=_lists((_B,)))
        assert chosen.after.view == view

    def test_the_task_that_took_the_row_has_the_title_of_its_detail_selected(self) -> None:
        held = with_retitled_task(_PULLED, 0, 0, "a here")
        view = View(focus=Column.DETAIL, field_selected=DetailField.NOTES)
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=_lists((_B,)))
        assert chosen.after.view == replace(view, field_selected=DetailField.TITLE)

    def test_the_detail_gives_the_focus_to_the_tasks_when_the_last_task_goes(self) -> None:
        held = with_retitled_task(_PULLED, 1, 0, "d here")
        view = View(focus=Column.DETAIL, list_selected=1)
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=_lists((_A, _B), ()))
        assert chosen.after.view == replace(view, focus=Column.TASKS)

    def test_the_selected_task_list_is_followed_when_one_above_it_goes(self) -> None:
        held = with_retitled_task(_PULLED, 0, 0, "a here")
        view = View(focus=Column.TASKS, list_selected=1)
        later = Store(_lists((_A, _B)).lists[1:])
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=later)
        assert chosen.after.view == replace(view, list_selected=0)

    def test_a_selected_task_list_that_goes_selects_the_last_one_from_its_first_task(self) -> None:
        held = with_retitled_task(_PULLED, 1, 0, "d here")
        view = View(focus=Column.TASKS, list_selected=1)
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=_lists((_A, _B), None))
        assert chosen.after.view == replace(view, list_selected=0)

    def test_the_task_lists_take_the_focus_when_none_is_left(self) -> None:
        one = pulled_store(Store(), Store(_lists((_A, _B)).lists[:1]))
        held = with_retitled_list(one, 0, "Errands here")
        view = View(focus=Column.DETAIL, task_selected=1)
        chosen = _chosen(0, Side.GOOGLE, view=view, held=held, reading=Store())
        assert chosen.after.view == View()


def _panel(*names: str, selected: int = 0, before: ConflictPanel | None = None) -> ConflictPanel:
    """A panel of invented conflicts of those names."""
    blocks = tuple(ConflictBlock(name, "changed", ()) for name in names)
    return ConflictPanel(blocks, selected, before)


class TestThePanelAfterAChoice:
    def test_the_conflict_that_took_the_place_of_the_one_settled_is_shown(self) -> None:
        panel = _panel("a", "b", "c", selected=1)
        after = panel_after_choice(panel, _panel("a", "c"))
        assert after == _panel("a", "c", selected=1, before=panel)

    def test_after_the_last_of_the_list_the_one_now_last_is_shown(self) -> None:
        panel = _panel("a", "b", selected=1)
        assert panel_after_choice(panel, _panel("a")) == _panel("a", before=panel)

    def test_with_none_left_there_is_no_panel(self) -> None:
        assert panel_after_choice(_panel("a"), None) is None


def test_the_words_of_the_keys_name_the_two_versions_and_the_undo() -> None:
    assert PANEL_KEYS == "m keeps mine, t takes theirs, u undoes, j next, k previous, q closes"
