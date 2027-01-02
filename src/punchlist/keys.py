"""The keys of the view and what each does -- plain data, and the lines the panel of them shows."""

from dataclasses import dataclass
from enum import Enum


class KeyGroup(Enum):
    """The groups the keys are listed in, in the order they stand; each holds its title."""

    MOVING = "Moving"
    TASK_LISTS = "Task lists"
    TASKS = "Tasks"
    DETAIL = "Detail"
    GOOGLE = "Google"
    CONFLICTS = "Conflicts with Google, while one waits"
    UNDOING = "Undoing"
    QUITTING = "Quitting"
    PANEL = "This list"


@dataclass(frozen=True)
class KeyHelp:
    """One row of the list: the keys that do one thing, as the user names them, and what it is."""

    group: KeyGroup
    keys: tuple[str, ...]
    does: str


# The cells the keys of a row take in its line, after the two spaces that open it.
_KEY_CELLS = 10

_ROWS = (
    KeyHelp(KeyGroup.MOVING, ("j", "k"), "Move down or up in the column"),
    KeyHelp(KeyGroup.MOVING, ("h", "l"), "Move the focus left or right"),
    KeyHelp(KeyGroup.MOVING, ("Enter",), "Move the focus right; in the detail, edit the field"),
    KeyHelp(KeyGroup.TASK_LISTS, ("J", "K"), "Move the task list down or up"),
    KeyHelp(KeyGroup.TASK_LISTS, ("o", "O"), "Add a task list below or above"),
    KeyHelp(KeyGroup.TASK_LISTS, ("i",), "Edit the title of the task list"),
    KeyHelp(KeyGroup.TASK_LISTS, ("dd",), "Delete the task list; asks first if it holds tasks"),
    KeyHelp(KeyGroup.TASKS, ("J", "K"), "Move the task down or up among its own group"),
    KeyHelp(KeyGroup.TASKS, ("x",), "Mark the task done, below the open ones, or open again"),
    KeyHelp(KeyGroup.TASKS, ("o", "O"), "Add a task below or above"),
    KeyHelp(KeyGroup.TASKS, ("i",), "Edit the title of the task"),
    KeyHelp(KeyGroup.TASKS, (">", "<"), "Make the task a subtask, or top-level again"),
    KeyHelp(KeyGroup.TASKS, ("dd",), "Delete the task with its subtasks"),
    KeyHelp(KeyGroup.TASKS, ("gx",), "Open the link of the task in the browser; 2gx the 2nd"),
    KeyHelp(KeyGroup.TASKS, ("gy",), "Ask the terminal to copy the link of the task; 2gy the 2nd"),
    KeyHelp(KeyGroup.DETAIL, ("j", "k"), "Select the next or the previous field"),
    KeyHelp(KeyGroup.DETAIL, ("i", "Enter"), "Edit the selected field"),
    KeyHelp(KeyGroup.DETAIL, ("gx",), "Open the link of the task, as with the focus on it"),
    KeyHelp(KeyGroup.DETAIL, ("gy",), "Copy the link of the task, as with the focus on it"),
    KeyHelp(KeyGroup.DETAIL, ("Ctrl+d",), "Scroll the detail down by half a column"),
    KeyHelp(KeyGroup.DETAIL, ("Ctrl+u",), "Scroll the detail up by half a column"),
    KeyHelp(KeyGroup.DETAIL, ("Ctrl+e",), "Scroll the detail down by one row"),
    KeyHelp(KeyGroup.DETAIL, ("Ctrl+y",), "Scroll the detail up by one row"),
    KeyHelp(KeyGroup.GOOGLE, ("gl",), "Pull from Google, as punch pull; your changes are kept"),
    KeyHelp(KeyGroup.GOOGLE, ("gp",), "Push to Google, as punch push; lists the changes and asks"),
    KeyHelp(KeyGroup.CONFLICTS, ("c",), "Show the conflicts, one at a time, or close them"),
    KeyHelp(KeyGroup.CONFLICTS, ("j", "k"), "Show the next or the previous conflict"),
    KeyHelp(KeyGroup.CONFLICTS, ("m",), "Keep the version of this machine for the one shown"),
    KeyHelp(KeyGroup.CONFLICTS, ("t",), "Take the version of Google for the one shown"),
    KeyHelp(KeyGroup.CONFLICTS, ("u",), "Take back the last choice made there"),
    KeyHelp(KeyGroup.CONFLICTS, ("Ctrl+d",), "Scroll a long conflict down by half the panel"),
    KeyHelp(KeyGroup.CONFLICTS, ("Ctrl+u",), "Scroll a long conflict up by half the panel"),
    KeyHelp(KeyGroup.UNDOING, ("u",), "Take back the last change made in this run"),
    KeyHelp(KeyGroup.QUITTING, ("q",), "Leave punch"),
    KeyHelp(KeyGroup.PANEL, ("?",), "Show this list"),
    KeyHelp(KeyGroup.PANEL, ("?", "Esc", "q"), "Close this list"),
    KeyHelp(KeyGroup.PANEL, ("j", "k"), "Scroll this list down or up"),
)


def key_help() -> tuple[KeyHelp, ...]:
    """Every key of the view with what it does, the rows of a group together, groups in order."""
    return _ROWS


def key_help_lines() -> list[str]:
    """The lines of the panel: each group under its title, a blank line between groups.

    A row is two spaces, its keys padded to ten cells and what it does; no line is longer than 72
    cells, which a panel in a terminal of 80 columns holds with its border and its padding.
    """
    lines: list[str] = []
    for group in KeyGroup:
        if lines:
            lines.append("")
        lines.append(group.value)
        lines.extend(
            "  " + " ".join(row.keys).ljust(_KEY_CELLS) + row.does
            for row in _ROWS
            if row.group is group
        )
    return lines
