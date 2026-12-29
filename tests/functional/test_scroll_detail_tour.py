"""The criterion of S-0058: the demo holds a step for reading a long detail with the scroll keys.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the rows the view paints are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given. The frame leaves the detail 21 rows.
"""

import pytest
from tour_first_run import first_run_tasks, first_runs

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(strict=True, reason="S-0058: the demo has no step for the scroll keys")

_TITLE = "Ctrl+d/u/e/y: scroll"
_STATUS = "Status: open"
_FIRST_ROW = f"Title: {_TITLE}"
# Full task with j twice, the focus to the tasks with l, then the step, the ninth row.
_TO_STEP = ["j", "j", "l", *["j"] * 8]
_TO_DETAIL = [*_TO_STEP, "l"]
_TO_END = [*_TO_DETAIL, *["ctrl+d"] * 4]
_HALF = 10
_OTHER_START_HERE = [
    "> [ ] Press l: go right",
    "  [ ] Press j: next step",
    "  [ ] Press k: step back",
    "  [ ] Press Enter: detail",
    "  [ ] Press h: go left",
    "  [ ] Press ?: the keys",
    "  [ ] Press q: leave",
    "  [ ] Get your own tasks",
]
_OTHER_ARRANGE = [
    "> [ ] Press h: to lists",
    "  [ ] Press J: list down",
    "  [ ] Press K: list up",
    "  [ ] o, O and dd: a list",
    "  [ ] J and K: move a task",
    "  [ ] Order is saved",
]
_OTHER_FULL_TASK = [
    "> [ ] A task with it all",
    "    [ ] A subtask",
    "  [ ] Press x: mark done",
    "  [ ] o and O: add a task",
    "  [ ] Press i: edit title",
    "  [ ] Press dd: delete",
    "  [ ] Press u: undo",
    "  [ ] Press i: edit detail",
    "  [ ] > and <: subtask",
    "  [ ] Next: list Empty",
    "  [x] A done task",
]


@_NOT_YET
def test_full_task_draws_the_step_that_names_the_scroll_keys() -> None:
    assert f"> [ ] {_TITLE}" in first_run_tasks(_TO_STEP).splitlines()


@_NOT_YET
def test_one_step_of_the_whole_demo_names_the_scroll_keys() -> None:
    drawn = [first_run_tasks(["j"] * index) for index in range(4)]
    assert sum("Ctrl+" in line for tasks in drawn for line in tasks.splitlines()) == 1


@_NOT_YET
def test_the_detail_of_the_step_is_longer_than_its_column() -> None:
    assert _STATUS not in first_runs(_TO_STEP)[0].detail_rows


@_NOT_YET
def test_ctrl_d_on_it_scrolls_down_by_half_the_column() -> None:
    before = first_runs(_TO_DETAIL)[0].detail_rows
    after = first_runs([*_TO_DETAIL, "ctrl+d"])[0].detail_rows
    assert after[: len(after) - _HALF] == before[_HALF:]


@_NOT_YET
def test_ctrl_u_on_it_scrolls_up_by_half_the_column() -> None:
    end = first_runs(_TO_END)[0].detail_rows
    after = first_runs([*_TO_END, "ctrl+u"])[0].detail_rows
    assert after[_HALF:] == end[: len(end) - _HALF]


@_NOT_YET
def test_ctrl_e_on_it_scrolls_down_by_one_row() -> None:
    before = first_runs(_TO_DETAIL)[0].detail_rows
    after = first_runs([*_TO_DETAIL, "ctrl+e"])[0].detail_rows
    assert after[:-1] == before[1:]


@_NOT_YET
def test_ctrl_y_on_it_scrolls_up_by_one_row() -> None:
    end = first_runs(_TO_END)[0].detail_rows
    after = first_runs([*_TO_END, "ctrl+y"])[0].detail_rows
    assert after[1:] == end[:-1]


@_NOT_YET
def test_the_scroll_keys_stop_at_the_last_row_where_the_status_is_drawn() -> None:
    end = first_runs(_TO_END)[0].detail_rows
    further = first_runs([*_TO_END, "ctrl+d", "ctrl+e"])[0].detail_rows
    assert (further[-1], further) == (_STATUS, end)


@_NOT_YET
def test_the_scroll_keys_stop_at_the_first_row() -> None:
    top = first_runs(_TO_DETAIL)[0].detail_rows
    end = first_runs(_TO_END)[0].detail_rows
    back = first_runs([*_TO_END, *["ctrl+u"] * 4, "ctrl+y"])[0].detail_rows
    assert (back, end[-1]) == (top, _STATUS)


@_NOT_YET
def test_with_the_focus_on_the_tasks_the_scroll_keys_do_nothing_to_it() -> None:
    before = first_runs(_TO_STEP)[0].detail_rows
    after = first_runs([*_TO_STEP, "ctrl+d", "ctrl+e"])[0].detail_rows
    assert (after, after[0]) == (before, _FIRST_ROW)


@_NOT_YET
def test_with_the_focus_on_the_task_lists_the_scroll_keys_do_nothing_to_it() -> None:
    before = first_runs([*_TO_STEP, "h"])[0].detail_rows
    after = first_runs([*_TO_STEP, "h", "ctrl+d", "ctrl+e"])[0].detail_rows
    assert (after, after[0]) == (before, _FIRST_ROW)


@_NOT_YET
def test_j_after_a_scroll_brings_the_first_row_of_the_due_date_into_view() -> None:
    scrolled = first_runs([*_TO_DETAIL, "ctrl+d"])[0].detail_rows
    moved = first_runs([*_TO_DETAIL, "ctrl+d", "j"])[0].detail_rows
    assert "Due:" in set(moved) - set(scrolled)


@_NOT_YET
def test_k_after_a_scroll_brings_the_first_row_of_the_notes_into_view() -> None:
    moved = first_runs([*_TO_DETAIL, "ctrl+d", "j", "k"])[0].detail_rows
    assert moved[0] == "Notes:"


def test_every_other_task_of_the_demo_is_drawn_as_before() -> None:
    drawn = [first_run_tasks(["j"] * index) for index in range(4)]
    others = [[line for line in tasks.splitlines() if "Ctrl+" not in line] for tasks in drawn]
    assert others == [_OTHER_START_HERE, _OTHER_ARRANGE, _OTHER_FULL_TASK, []]


def test_a_second_run_draws_the_same_first_frame_as_the_first() -> None:
    first, second = first_runs([], runs=2)
    assert second == first
