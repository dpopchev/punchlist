"""The block of one conflict: its name, its way and its rows, each value whole."""

from dataclasses import replace

import pytest

from punchlist.conflict import ConflictBlock, ConflictRow, conflict_block
from punchlist.store import (
    Store,
    StoredList,
    merged_store,
    pulled_store,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view

_LONG = "x" * 100
_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ALPHA))


def _here(task: Task) -> Store:
    """The store of the last pull with the task in the place of Alpha."""
    return Store((replace(_PULLED.lists[0], tasks=(task,)),))


def _block(here: Store, there: Store) -> ConflictBlock:
    """The block of the one conflict of the merge of the two."""
    (conflict,) = merged_store(here, there).conflicts
    return conflict_block(here, there, conflict)


def test_a_value_longer_than_a_printed_line_is_whole() -> None:
    there = _google(replace(_ALPHA, title="Alpha at Google"))
    assert _block(_here(replace(_ALPHA, title=_LONG)), there) == ConflictBlock(
        "Alpha (Errands)",
        "changed on this machine and at Google",
        (
            ConflictRow("  ~ title      this machine  ", _LONG),
            ConflictRow("               Google        ", "Alpha at Google"),
        ),
    )


def test_a_name_longer_than_a_printed_line_is_whole() -> None:
    long = replace(_ALPHA, title=_LONG)
    held = pulled_store(Store(), _google(long)).lists[0]
    here = Store((replace(held, tasks=(replace(long, title="Alpha here"),)),))
    assert _block(here, _google()).name == f"{_LONG} (Errands)"


def test_a_task_list_renamed_on_both_sides_has_a_row_for_each_side() -> None:
    there = Store((StoredList(TaskList("l1", "Errands at Google", ""), (_ALPHA,)),))
    assert _block(with_retitled_list(_PULLED, 0, "Errands here"), there) == ConflictBlock(
        "Errands (task list)",
        "renamed on this machine and at Google",
        (
            ConflictRow("  ~ title      this machine  ", "Errands here"),
            ConflictRow("               Google        ", "Errands at Google"),
        ),
    )


def test_a_deleted_parent_the_store_holds_no_more_is_named_by_its_entry() -> None:
    new = replace(_ALPHA, id="local-new", title="New", parent="a")
    here = Store((replace(_PULLED.lists[0], tasks=(new,)),))
    assert _block(here, _google()).rows == (
        ConflictRow("  + task       this machine  ", "New, under Alpha"),
        ConflictRow("  - parent     Google        ", "deleted: Alpha"),
    )


def test_a_task_list_deleted_here_has_a_row_that_says_so() -> None:
    there = _google(replace(_ALPHA, title="Alpha at Google"))
    assert _block(with_removed_list(_PULLED, 0), there).rows == (
        ConflictRow("  - task list  this machine  ", "deleted"),
        ConflictRow("  + task       Google        ", "Alpha at Google"),
        ConflictRow("  - task       Google        ", "Alpha"),
    )
