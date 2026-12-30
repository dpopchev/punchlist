"""The lines that show each conflict of a pull with the version of this machine and of Google, in
the form the developer chose (S-0051#4)."""

from dataclasses import replace

import pytest

from punchlist.conflict import conflict_lines
from punchlist.store import (
    MergeConflict,
    Store,
    StoredList,
    merged_store,
    pulled_store,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Conflict, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view


def _task(key: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_ALPHA = _task("a", "Alpha", "10")
_BRAVO = _task("b", "Bravo", "20")
_CHARLIE = _task("c", "Charlie", "30")
_ERRANDS = (_ALPHA, _BRAVO, _CHARLIE)


def _google(tasks: tuple[Task, ...], title: str = "Errands") -> Store:
    """What Google lists: the one task list with the tasks given."""
    return Store((StoredList(TaskList("l1", title, ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ERRANDS))


def _here(tasks: tuple[Task, ...]) -> Store:
    """The store of the last pull with the tasks given in the place of its tasks."""
    return Store((replace(_PULLED.lists[0], tasks=tasks),))


def _shown(here: Store, there: Store) -> list[str]:
    """The lines of the conflicts of the merge of the two."""
    return conflict_lines(here, there, merged_store(here, there).conflicts)


class TestATaskChangedOnBothSides:
    def test_the_second_row_of_a_field_leaves_its_mark_and_its_name_blank(self) -> None:
        here = _here((replace(_ALPHA, title="Alpha here"), _BRAVO, _CHARLIE))
        there = replace(_ALPHA, title="Alpha at Google", notes="Two bags\nand a box")
        assert _shown(here, _google((there, _BRAVO, _CHARLIE))) == [
            "Alpha (Errands): changed on this machine and at Google",
            "  ~ title      this machine  Alpha here",
            "               Google        Alpha at Google",
            "  ~ notes      this machine  (none)",
            "               Google        Two bags and a box",
        ]

    def test_a_due_date_reads_as_its_day_and_a_status_as_done_or_open(self) -> None:
        here = replace(_ALPHA, status=TaskStatus.COMPLETED)
        there = replace(_ALPHA, due="2027-01-15T00:00:00.000Z")
        assert _shown(_here((here, _BRAVO)), _google((there, _BRAVO))) == [
            "Alpha (Errands): changed on this machine and at Google",
            "  ~ due        this machine  (none)",
            "               Google        2027-01-15",
            "  ~ status     this machine  done",
            "               Google        open",
        ]

    def test_a_task_moved_on_both_sides_reads_as_below_a_task_or_at_the_top(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, position="35"), _CHARLIE))
        there = _google((_ALPHA, replace(_BRAVO, position="05"), _CHARLIE))
        assert _shown(here, there) == [
            "Bravo (Errands): changed on this machine and at Google",
            "  ~ place      this machine  below Charlie",
            "               Google        at the top",
        ]

    def test_a_task_made_a_subtask_here_shows_its_parent_and_its_place(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, parent="a", position="5"), _CHARLIE))
        there = _google((_ALPHA, replace(_BRAVO, title="Bravo at Google"), _CHARLIE))
        assert _shown(here, there)[3:] == [
            "  ~ parent     this machine  Alpha",
            "               Google        (none)",
            "  ~ place      this machine  at the top",
            "               Google        below Alpha",
        ]

    def test_a_title_taken_away_reads_as_no_title_in_brackets(self) -> None:
        here = _here((replace(_ALPHA, title=""), _BRAVO))
        there = _google((replace(_ALPHA, title="Alpha at Google"), _BRAVO))
        assert _shown(here, there)[1] == "  ~ title      this machine  (no title)"

    def test_a_place_that_reads_the_same_is_left_out_beside_another_field(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, title="Bravo here"), _CHARLIE))
        there = _google((_ALPHA, replace(_BRAVO, position="25"), _CHARLIE))
        assert _shown(here, there) == [
            "Bravo (Errands): changed on this machine and at Google",
            "  ~ title      this machine  Bravo here",
            "               Google        Bravo",
        ]

    def test_where_no_field_reads_differently_the_place_is_shown(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, position="22"), _CHARLIE))
        there = _google((_ALPHA, replace(_BRAVO, position="25"), _CHARLIE))
        assert _shown(here, there) == [
            "Bravo (Errands): changed on this machine and at Google",
            "  ~ place      this machine  below Alpha",
            "               Google        below Alpha",
        ]


class TestATaskDeletedOnOneSideAndChangedOnTheOther:
    def test_deleted_at_google_has_one_row_of_google_below_those_of_this_machine(self) -> None:
        changed = replace(_ALPHA, title="Alpha here", notes="Two bags")
        assert _shown(_here((changed, _BRAVO)), _google((_BRAVO,))) == [
            "Alpha (Errands): changed on this machine and deleted at Google",
            "  ~ title      this machine  Alpha here",
            "  ~ notes      this machine  Two bags",
            "  - task       Google        deleted",
        ]

    def test_deleted_here_has_one_row_of_this_machine_above_those_of_google(self) -> None:
        there = _google((_ALPHA, replace(_BRAVO, position="35"), _CHARLIE))
        assert _shown(_here((_ALPHA, _CHARLIE)), there) == [
            "Bravo (Errands): deleted on this machine and changed at Google",
            "  - task       this machine  deleted",
            "  ~ place      Google        below Charlie",
        ]

    def test_with_no_field_that_differs_the_place_is_shown(self) -> None:
        conflict = MergeConflict(Conflict.DELETED_HERE, "Bravo", "Errands", "l1", "b")
        assert conflict_lines(_here((_ALPHA, _CHARLIE)), _google(_ERRANDS), (conflict,)) == [
            "Bravo (Errands): deleted on this machine and changed at Google",
            "  - task       this machine  deleted",
            "  ~ place      Google        below Alpha",
        ]


class TestATaskUnderATaskDeletedOnTheOtherSide:
    def test_added_here_it_reads_with_its_parent_above_the_parent_deleted(self) -> None:
        here = _here((*_ERRANDS, _task("local-g", "Golf", "5", "a")))
        assert _shown(here, _google((_BRAVO, _CHARLIE))) == [
            "Golf (Errands): under a task deleted at Google",
            "  + task       this machine  Golf, under Alpha",
            "  - parent     Google        deleted: Alpha",
        ]

    def test_added_at_google_the_row_of_google_stands_above_that_of_this_machine(self) -> None:
        there = _google((*_ERRANDS, _task("s", "Alpha Sub", "5", "a")))
        assert _shown(_here((_BRAVO, _CHARLIE)), there) == [
            "Alpha Sub (Errands): under a task deleted on this machine",
            "  + task       Google        Alpha Sub, under Alpha",
            "  - parent     this machine  deleted: Alpha",
        ]

    def test_moved_there_here_it_reads_the_same_way(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, parent="a", position="5"), _CHARLIE))
        assert _shown(here, _google((_BRAVO, _CHARLIE))) == [
            "Bravo (Errands): under a task deleted at Google",
            "  + task       this machine  Bravo, under Alpha",
            "  - parent     Google        deleted: Alpha",
        ]

    def test_retitled_at_google_too_the_title_is_shown_before_the_parent(self) -> None:
        here = _here((_ALPHA, replace(_BRAVO, parent="a", position="20"), _CHARLIE))
        there = _google((replace(_BRAVO, title="Bravo at Google"), _CHARLIE))
        assert _shown(here, there) == [
            "Bravo (Errands): changed on this machine and at Google",
            "  ~ title      this machine  Bravo",
            "               Google        Bravo at Google",
            "  + task       this machine  Bravo, under Alpha",
            "  - parent     Google        deleted: Alpha",
        ]


class TestATaskListChangedOnBothSides:
    def test_renamed_on_both_sides_it_is_named_by_its_title_at_the_last_pull(self) -> None:
        here = with_retitled_list(_PULLED, 0, "Errands here")
        assert _shown(here, _google(_ERRANDS, "Errands at Google")) == [
            "Errands (task list): renamed on this machine and at Google",
            "  ~ title      this machine  Errands here",
            "               Google        Errands at Google",
        ]

    def test_renamed_here_and_deleted_at_google(self) -> None:
        here = with_retitled_list(_PULLED, 0, "Errands here")
        assert _shown(here, Store()) == [
            "Errands (task list): changed on this machine and deleted at Google",
            "  ~ title      this machine  Errands here",
            "  - task list  Google        deleted",
        ]

    def test_deleted_at_google_each_task_changed_here_is_named_on_its_row(self) -> None:
        golf = _task("local-g", "Golf", "40")
        here = _here((replace(_ALPHA, title="Alpha here"), replace(_BRAVO, notes="x"), golf))
        assert _shown(here, Store()) == [
            "Errands (task list): changed on this machine and deleted at Google",
            "  + task       this machine  Golf",
            "  ~ task       this machine  Alpha here",
            "  ~ task       this machine  Bravo",
            "  - task       this machine  Charlie",
            "  - task list  Google        deleted",
        ]

    def test_deleted_here_and_renamed_at_google(self) -> None:
        here = with_removed_list(_PULLED, 0)
        assert _shown(here, _google(_ERRANDS, "Errands at Google")) == [
            "Errands (task list): deleted on this machine and changed at Google",
            "  - task list  this machine  deleted",
            "  ~ title      Google        Errands at Google",
        ]

    def test_deleted_here_the_title_google_holds_stands_above_the_one_it_had(self) -> None:
        here = with_removed_list(_PULLED, 0)
        there = _google((replace(_ALPHA, title="Alpha at Google"), _BRAVO, _CHARLIE))
        assert _shown(here, there) == [
            "Errands (task list): deleted on this machine and changed at Google",
            "  - task list  this machine  deleted",
            "  + task       Google        Alpha at Google",
            "  - task       Google        Alpha",
        ]


class TestARowOf80Columns:
    def test_a_longer_value_is_wrapped_under_its_first_row(self) -> None:
        here = _here((replace(_ALPHA, title="x" * 100), _BRAVO))
        there = _google((replace(_ALPHA, title="Alpha at Google"), _BRAVO))
        assert _shown(here, there)[1:3] == [
            f"  ~ title      this machine  {'x' * 51}",
            f"{' ' * 29}{'x' * 49}",
        ]

    def test_a_wide_character_counts_two_columns(self) -> None:
        here = _here((replace(_ALPHA, title="\u6f22" * 40), _BRAVO))
        there = _google((replace(_ALPHA, title="Alpha at Google"), _BRAVO))
        assert _shown(here, there)[1:3] == [
            f"  ~ title      this machine  {'\u6f22' * 25}",
            f"{' ' * 29}{'\u6f22' * 15}",
        ]

    def test_a_long_title_in_the_header_is_cut_and_the_way_stays_whole(self) -> None:
        long = replace(_ALPHA, title="x" * 100)
        held = pulled_store(Store(), _google((long,)))
        here = Store((replace(held.lists[0], tasks=(replace(long, title="Alpha here"),)),))
        assert _shown(here, _google(()))[0] == (
            f"{'x' * 32}\u2026: changed on this machine and deleted at Google"
        )


class TestTheConflictsOfAPull:
    def test_none_give_no_line(self) -> None:
        assert conflict_lines(_PULLED, _google(_ERRANDS), ()) == []

    def test_they_come_one_block_after_the_other_in_the_order_given(self) -> None:
        here = _here(
            (replace(_ALPHA, title="Alpha here"), _BRAVO, replace(_CHARLIE, title="Charlie here"))
        )
        headers = [line for line in _shown(here, _google((_BRAVO,))) if not line.startswith(" ")]
        assert headers == [
            "Alpha (Errands): changed on this machine and deleted at Google",
            "Charlie (Errands): changed on this machine and deleted at Google",
        ]
