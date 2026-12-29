"""The demo of punchlist -- the store of a tour of the view, written at the first run.

The task lists are the stops of the tour and their tasks its steps, each naming a key of the view
and what it does. The ids hold a colon, which no id of Google does, so a pull never mistakes a
demo id for one of the account and always replaces the whole demo.
"""

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

_FULL_DUE = "2030-01-01T00:00:00.000Z"
_DONE_AT = "2026-12-24T00:00:00.000Z"


def _step(
    list_id: str,
    number: int,
    title: str,
    notes: str,
    *,
    due: str | None = None,
    done_at: str | None = None,
    parent: int | None = None,
) -> Task:
    """One task of the demo: the number it has in its task list gives its id and its place."""
    return Task(
        id=f"{list_id}:{number}",
        title=title,
        notes=notes,
        status=TaskStatus.COMPLETED if done_at else TaskStatus.NEEDS_ACTION,
        due=due,
        completed=done_at,
        updated="",
        parent=None if parent is None else f"{list_id}:{parent}",
        position=f"{number:020d}",
        hidden=False,
        links=(),
    )


def _start_here() -> StoredList:
    """The first task list: the keys that move the focus and the selection, the panel of every
    key, then the way out."""
    key = "punchlist:demo:start"
    return StoredList(
        TaskList(key, "Start here", ""),
        (
            _step(
                key,
                1,
                "Press l: go right",
                "You are on the task lists now.\n"
                "l or Enter moves the focus one column to the right, onto these steps.\n"
                "Press l.",
            ),
            _step(
                key,
                2,
                "Press j: next step",
                "j moves the selection one down in the column that has the focus.\n"
                "The detail on the right shows the step you are on.",
            ),
            _step(
                key,
                3,
                "Press k: step back",
                "k moves the selection one up. On the first step it stays there.",
            ),
            _step(
                key,
                4,
                "Press Enter: detail",
                "Enter, like l, moves the focus one column to the right: onto the detail.\n"
                "With the focus on the detail, j and k move between its title, notes and due "
                "date.\n"
                "Press h to leave it.",
            ),
            _step(
                key,
                5,
                "Press h: go left",
                "h moves the focus one column to the left, down to the task lists, where it stays.",
            ),
            _step(
                key,
                6,
                "Press ?: the keys",
                "? opens a list of every key of the view, from any column.\n"
                "It is longer than the screen: j and k go down and up through it "
                "one line at a time.\n"
                "? again, Esc or q closes it; q closes the list and does not leave punch.\n"
                "While it is open, the other keys do nothing. Press ? now.",
            ),
            _step(
                key,
                7,
                "Press q: leave",
                "q leaves the view.\nThis tour is saved, so the next run shows it again.",
            ),
            _step(
                key,
                8,
                "Get your own tasks",
                "After q, run punch login and then punch pull.\n"
                "The pull stores the task lists of your Google account and replaces this "
                "tour by them. The tour is not written again.",
            ),
        ),
    )


def _arrange() -> StoredList:
    """The second task list: J and K, which move a task list or a task and save the order, and
    o, O and dd, which add and delete a task list."""
    key = "punchlist:demo:arrange"
    return StoredList(
        TaskList(key, "Arrange", ""),
        (
            _step(
                key,
                1,
                "Press h: to lists",
                "With the focus on the task lists, J and K move the selected task list.\n"
                "h moves the focus left until it is there.",
            ),
            _step(
                key,
                2,
                "Press J: list down",
                "J, the capital, moves the selected task list one place down.\n"
                "It stays selected, with its tasks beside it.",
            ),
            _step(
                key,
                3,
                "Press K: list up",
                "K, the capital, moves the selected task list one place up.\n"
                "On the first place K changes nothing, nor J on the last.",
            ),
            _step(
                key,
                4,
                "o, O and dd: a list",
                "Press h first: o adds a task list below the selected one, O above it.\n"
                "Its title is typed on the bottom row: Enter saves it, Esc cancels.\n"
                "dd deletes the selected task list. One with tasks asks first: "
                "y deletes it, any other key keeps it.\n"
                "Try it: o, a title, Enter, then dd: it goes at once, and u brings it back.",
            ),
            _step(
                key,
                5,
                "J and K: move a task",
                "Press l first, to put the focus on the tasks: J and K move the selected task.\n"
                "J moves it one place down and K one place up, among the tasks under its parent.\n"
                "The order is saved at once.",
            ),
            _step(
                key,
                6,
                "Order is saved",
                "Press q and run punch again: the task lists and the tasks "
                "stand where you left them.",
            ),
        ),
    )


def _full_task() -> StoredList:
    """The third task list: a task with notes, a due date and a subtask, and a done task."""
    key = "punchlist:demo:full"
    return StoredList(
        TaskList(key, "Full task", ""),
        (
            _step(
                key,
                1,
                "A task with it all",
                "A task can carry notes, like this text.\n"
                "Below them the detail shows the due date and the status.\n"
                "Press j to go on to its subtask.",
                due=_FULL_DUE,
            ),
            _step(
                key,
                2,
                "A subtask",
                "A subtask stands under its task in the middle column.\n"
                "It is read like any other: j and k move onto it.",
                parent=1,
            ),
            _step(
                key,
                3,
                "A done task",
                "[x] marks a task that is done.\n"
                "A done task stands below the open ones.\n"
                "Press h, then j until Empty is selected.",
                done_at=_DONE_AT,
            ),
            _step(
                key,
                4,
                "Press x: mark done",
                "Press l first, to put the focus on the tasks. With the focus on the tasks, "
                "x marks the selected task done, or open again.\n"
                "The task moves below the open ones at once, and the selection stays on its row: "
                "the task that takes its place is selected.\n"
                "Press x on this step.",
            ),
            _step(
                key,
                5,
                "o and O: add a task",
                "Press l first, to put the focus on the tasks: o and O add a task.\n"
                "o opens a row at the bottom for its title, and the task typed is added "
                "below the selected one.\n"
                "O does the same and adds the task above the selected one. Enter saves the "
                "task, Esc leaves the row.",
            ),
            _step(
                key,
                6,
                "Press i: edit title",
                "Press l first, to put the focus on the tasks: i edits the title of the selected "
                "task.\n"
                "With the focus on the task lists, i edits the title of the selected task list.\n"
                "i opens a row at the bottom, under the line of the sync, holding the title with "
                "the cursor at its end.\n"
                "Enter saves the new title, Esc leaves the row and changes nothing.",
            ),
            _step(
                key,
                7,
                "Press dd: delete",
                "Press l first, to put the focus on the tasks: dd deletes the selected task with "
                "its subtasks.\n"
                "The task that takes its row is selected, or the one above it when the last task "
                "is deleted.\n"
                "The first d shows nothing and arms the deletion; any other key ends it and does "
                "nothing else.\n"
                "Press dd on this step: it is deleted, and u brings it back.",
            ),
            _step(
                key,
                8,
                "Press u: undo",
                "u takes back the last change made in the view, with the focus on any column.\n"
                "Each press takes back one change: a second u takes back the change before it.\n"
                "Nothing is kept after q: after you leave and run punch again, "
                "u takes back nothing.\n"
                "Press x on this step, then u: the step is open again.",
            ),
            _step(
                key,
                9,
                "Press i: edit detail",
                "From the tasks, l moves onto the detail; j and k move between its title, notes "
                "and due date.\n"
                "With the focus on a field, i or Enter edits it: the title and the due date are "
                "typed on the row at the bottom.\n"
                "The notes open in the editor the variable EDITOR names.\n"
                "Enter saves the day typed, and Esc leaves the row.",
            ),
            _step(
                key,
                10,
                "Ctrl+d/u/e/y: scroll",
                "A detail longer than its column shows a window over its rows, like this one.\n"
                "Press l to move the focus onto this detail.\n"
                "Ctrl+d scrolls the detail down by half its column.\n"
                "Ctrl+u scrolls it up by half its column.\n"
                "Ctrl+e scrolls it down by one row.\n"
                "Ctrl+y scrolls it up by one row.\n"
                "Each stops at the first row and at the last, where the status is the last row "
                "drawn.\n"
                "They scroll the detail and nothing else: with the focus on the task lists or "
                "on the tasks they do nothing.\n"
                "When j or k moves on to another field, as from the notes to the due date, the "
                "first row of that field comes into view.\n"
                "Press Ctrl+d now, then Ctrl+y.",
            ),
            _step(
                key,
                11,
                "> and <: subtask",
                "Press l first: > makes the selected task the last subtask of the top-level task "
                "above.\n"
                "> does nothing on the first task, a task with subtasks or a subtask.\n"
                "< makes a subtask top-level again, below its former parent; on a top-level "
                "task it does nothing.\n"
                "With the focus on a task list or the detail, both keys do nothing.",
            ),
            _step(
                key,
                12,
                "Next: list Empty",
                "Press j to go on to the done task below.\n"
                "The task list Empty, the next one, holds no task.\n"
                "Press l there: it steps into the empty tasks, and o adds its first task.",
            ),
        ),
    )


def _empty() -> StoredList:
    """The last task list: it holds no task."""
    return StoredList(TaskList("punchlist:demo:empty", "Empty", ""), ())


def demo_store() -> Store:
    """The demo store: task lists that are a tour of the view, their tasks its steps."""
    return Store((_start_here(), _arrange(), _full_task(), _empty()))
