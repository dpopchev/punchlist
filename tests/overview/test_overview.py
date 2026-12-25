"""The pure model of the overview: what the left column shows for a store and a selection."""

import pytest

from punchlist.overview import (
    Overview,
    moved_down_overview,
    moved_up_overview,
    overview_lines,
    overview_of,
)
from punchlist.store import Store, StoredList
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view

_STORE = Store(
    (
        StoredList(TaskList("l1", "Home", ""), ()),
        StoredList(TaskList("l2", "Work", ""), ()),
        StoredList(TaskList("l3", "Trips", ""), ()),
    )
)


def test_the_titles_are_those_of_the_store_in_order() -> None:
    assert overview_of(_STORE).titles == ("Home", "Work", "Trips")


def test_the_first_title_is_selected() -> None:
    assert overview_of(_STORE).selected == 0


def test_next_moves_the_selection_by_one() -> None:
    assert moved_down_overview(Overview(("a", "b", "c"), 0)).selected == 1


def test_next_stays_on_the_last_title() -> None:
    assert moved_down_overview(Overview(("a", "b"), 1)).selected == 1


def test_next_on_an_empty_overview_stays_at_zero() -> None:
    assert moved_down_overview(Overview()).selected == 0


def test_previous_moves_the_selection_by_one() -> None:
    assert moved_up_overview(Overview(("a", "b", "c"), 2)).selected == 1


def test_previous_stays_on_the_first_title() -> None:
    assert moved_up_overview(Overview(("a", "b"), 0)).selected == 0


def test_the_lines_mark_the_selected_title() -> None:
    assert overview_lines(Overview(("a", "b"), 1)) == ["  a", "> b"]
