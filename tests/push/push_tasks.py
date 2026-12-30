"""The invented task and the time Google sets, which the tests of the run of the push share."""

from punchlist.task import Task, TaskStatus

SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def invented_task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    hidden: bool = False,
) -> Task:
    """An invented task."""
    return Task(id, title, "", status, None, None, "", parent, position, hidden, ())
