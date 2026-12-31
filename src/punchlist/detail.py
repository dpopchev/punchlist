"""The detail of one task -- its fields, the lines its column shows, a link the task lacks left
out, the links numbered when there are several, and the line where each field that is selected
and edited starts."""

from enum import Enum
from typing import assert_never

from punchlist.links import task_links
from punchlist.task import Link, Task, TaskStatus

_DATE_LENGTH = 10


class DetailField(Enum):
    """The fields of the detail that are selected and edited, in the order the detail shows them.

    The status and the links are shown and never selected: x changes the status, and Google sets
    the links.
    """

    TITLE = "title"
    NOTES = "notes"
    DUE = "due"


def _link_text(link: Link) -> str:
    """The link as its description, a colon and its address; the address alone if none."""
    return f"{link.description}: {link.link}" if link.description else link.link


def _links_lines(task: Task) -> list[str]:
    """The links under their name; none for a task Google gave none.

    A task with several links, those of its notes counted, shows them all with the number g then x
    takes each by.
    """
    several = task_links(task)
    if len(several) > 1:
        return [
            "Links:",
            *(f"  {number} {_link_text(link)}" for number, link in enumerate(several, 1)),
        ]
    return ["Links:", *("  " + _link_text(link) for link in task.links)] if task.links else []


def _status_line(task: Task) -> str:
    """The status as open, or done with the completed time when it is given."""
    if task.status is not TaskStatus.COMPLETED:
        return "Status: open"
    if task.completed:
        return f"Status: done, completed {task.completed}"
    return "Status: done"


def _notes_lines(task: Task) -> list[str]:
    """Each line of the notes, indented; none for a task with no notes."""
    return ["  " + line for line in task.notes.split("\n")] if task.notes else []


def due_day(task: Task) -> str:
    """The due date of the task as a day, its first ten characters, since Google discards the
    time; empty for a task with none."""
    return task.due[:_DATE_LENGTH] if task.due else ""


def detail_lines(task: Task) -> list[str]:
    """The lines of the detail: title, notes, due date, status, links; no value is cut.

    The notes and the due date are shown for every task, with no value where it has none, so
    each can be selected and given; links the task lacks are left out, and several links, those of
    the notes too, are numbered (`_links_lines`). The due date is the day alone (`due_day`).
    """
    due = due_day(task)
    lines = [f"Title: {task.title}", "Notes:", *_notes_lines(task)]
    lines.append(f"Due: {due}" if due else "Due:")
    lines.append(_status_line(task))
    lines.extend(_links_lines(task))
    return lines


def field_line(task: Task, field: DetailField) -> int:
    """The index of the line of the detail where the field starts: its name and its value."""
    match field:
        case DetailField.TITLE:
            return 0
        case DetailField.NOTES:
            return 1
        case DetailField.DUE:
            return 2 + len(_notes_lines(task))
        case _:
            assert_never(field)


def field_lines(task: Task, field: DetailField) -> range:
    """The indices of the lines of the detail that belong to the field.

    The title has its own line, the notes their name and each line of them, and the due date its
    line with the status and the links that follow it, which are shown and never selected.
    """
    start = field_line(task, field)
    match field:
        case DetailField.TITLE:
            return range(start, field_line(task, DetailField.NOTES))
        case DetailField.NOTES:
            return range(start, field_line(task, DetailField.DUE))
        case DetailField.DUE:
            return range(start, len(detail_lines(task)))
        case _:
            assert_never(field)
