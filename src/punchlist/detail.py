"""The detail of one task -- the lines its column shows, a part the task lacks left out."""

from punchlist.task import Link, Task, TaskStatus

_DATE_LENGTH = 10


def _link_line(link: Link) -> str:
    """The link as its description, a colon and its address; the address alone if none."""
    shown = f"{link.description}: {link.link}" if link.description else link.link
    return "  " + shown


def _status_line(task: Task) -> str:
    """The status as open, or done with the completed time when it is given."""
    if task.status is not TaskStatus.COMPLETED:
        return "Status: open"
    if task.completed:
        return f"Status: done, completed {task.completed}"
    return "Status: done"


def detail_lines(task: Task) -> list[str]:
    """The lines of the detail: title, notes, due date, status, links; no value is cut.

    The due date is its first ten characters, the date alone, since Google discards the time.
    """
    lines = [f"Title: {task.title}"]
    if task.notes:
        lines.append("Notes:")
        lines.extend("  " + line for line in task.notes.split("\n"))
    if task.due:
        lines.append(f"Due: {task.due[:_DATE_LENGTH]}")
    lines.append(_status_line(task))
    if task.links:
        lines.append("Links:")
        lines.extend(_link_line(link) for link in task.links)
    return lines
