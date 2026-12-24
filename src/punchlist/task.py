"""The tasks of a task list -- the Task type, its status and links, and its form of Google."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class TaskError(ValueError):
    """An item of the tasks answer does not hold a task."""


class TaskStatus(StrEnum):
    """The two statuses of a task, each the word Google gives."""

    NEEDS_ACTION = "needsAction"
    COMPLETED = "completed"


@dataclass(frozen=True)
class Link:
    """A link attached to a task: its type, its description and its address."""

    type: str
    description: str
    link: str


@dataclass(frozen=True)
class Task:
    """One thing to do, as Google gives it; times and position stay the text of Google.

    The position is compared as text among the siblings under one parent, so it is kept as is.
    """

    id: str
    title: str
    notes: str
    status: TaskStatus
    due: str | None
    completed: str | None
    updated: str
    parent: str | None
    position: str
    hidden: bool
    links: tuple[Link, ...]


def _text(raw: Mapping[str, object], key: str, what: str) -> str:
    """The text at `key`, empty when absent; raises TaskError when it is no text."""
    value = raw.get(key, "")
    if not isinstance(value, str):
        raise TaskError(f"the {what} has a {key} that is no text")
    return value


def _text_or_none(raw: Mapping[str, object], key: str) -> str | None:
    """The text at `key`, None when absent or null; raises TaskError when it is no text."""
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TaskError(f"the task has a {key} that is no text")
    return value


def _link_from_json(raw: object) -> Link:
    """Build a link from one item of the links; raises TaskError for a value of no shape."""
    if not isinstance(raw, dict):
        raise TaskError("a link of the task is no object")
    return Link(
        _text(raw, "type", "link"), _text(raw, "description", "link"), _text(raw, "link", "link")
    )


def _status_from_json(raw: Mapping[str, object]) -> TaskStatus:
    """The status at `status`, needsAction when absent; raises TaskError outside the enum."""
    word = raw.get("status", TaskStatus.NEEDS_ACTION.value)
    try:
        return TaskStatus(word)
    except ValueError:
        raise TaskError(f"the task has the status {word!r}, which Google does not give") from None


def task_from_json(raw: object) -> Task:
    """Build the task from one item of the tasks answer; the other keys of Google are dropped.

    Raises TaskError for a value that is no object, an item with no id, a status outside the
    enum, a value of the wrong type, links that are no list or a link that is no object.
    """
    if not isinstance(raw, dict):
        raise TaskError("the task is no object")
    identity = raw.get("id")
    if not isinstance(identity, str) or not identity:
        raise TaskError("the task has no id")
    hidden = raw.get("hidden", False)
    if not isinstance(hidden, bool):
        raise TaskError("the task has a hidden that is no bool")
    links = raw.get("links", [])
    if not isinstance(links, list):
        raise TaskError("the links of the task are no list")
    return Task(
        id=identity,
        title=_text(raw, "title", "task"),
        notes=_text(raw, "notes", "task"),
        status=_status_from_json(raw),
        due=_text_or_none(raw, "due"),
        completed=_text_or_none(raw, "completed"),
        updated=_text(raw, "updated", "task"),
        parent=_text_or_none(raw, "parent"),
        position=_text(raw, "position", "task"),
        hidden=hidden,
        links=tuple(_link_from_json(link) for link in links),
    )


def task_to_json(task: Task) -> dict[str, object]:
    """The keys of Google for the task, every one written, None kept."""
    return {
        "id": task.id,
        "title": task.title,
        "notes": task.notes,
        "status": task.status.value,
        "due": task.due,
        "completed": task.completed,
        "updated": task.updated,
        "parent": task.parent,
        "position": task.position,
        "hidden": task.hidden,
        "links": [
            {"type": link.type, "description": link.description, "link": link.link}
            for link in task.links
        ],
    }
