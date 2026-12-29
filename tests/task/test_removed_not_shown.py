"""The removal of an open parent whose completed subtask is not shown, the setting false."""

import pytest

from punchlist.task import Task, TaskStatus, removed_tasks

pytestmark = pytest.mark.model


def _ids(tasks: tuple[Task, ...]) -> list[str]:
    """The ids in the order of the tuple."""
    return [task.id for task in tasks]


# Drawn with the setting false: c, then p, its completed subtask s not drawn, then b.
_TASKS = (
    Task("c", "c", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "0", False, ()),
    Task("p", "p", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ()),
    Task("s", "s", "", TaskStatus.COMPLETED, None, None, "", "p", "1", False, ()),
    Task("b", "b", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "2", False, ()),
)


class TestTheOpenParentWithACompletedSubtaskNotShown:
    def test_the_parent_goes_with_its_completed_subtask_and_the_others_keep_their_order(
        self,
    ) -> None:
        assert _ids(removed_tasks(_TASKS, 1, show_completed=False)) == ["c", "b"]
