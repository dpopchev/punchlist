"""The body of the PATCH of a task changed here: the fields that differ from its base entry."""

from dataclasses import replace

import pytest

from punchlist.task import Link, Task, TaskStatus, based_tasks, task_patch_json, toggled_task

pytestmark = pytest.mark.model

_OPEN = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_DONE = Task(
    "e",
    "Echo",
    "Old notes",
    TaskStatus.COMPLETED,
    "2027-01-15T00:00:00.000Z",
    "2026-12-01T09:00:00.000Z",
    "2026-12-01T09:00:00.000Z",
    None,
    "20",
    True,
    (),
)
(_OPEN_ENTRY,) = based_tasks((_OPEN,))
(_DONE_ENTRY,) = based_tasks((_DONE,))


class TestABodyOfOneField:
    def test_a_task_retitled_sends_its_title(self) -> None:
        assert task_patch_json(replace(_OPEN, title="Alpha now"), _OPEN_ENTRY) == {
            "title": "Alpha now"
        }

    def test_a_task_given_notes_sends_its_notes(self) -> None:
        assert task_patch_json(replace(_OPEN, notes="Call first"), _OPEN_ENTRY) == {
            "notes": "Call first"
        }

    def test_a_task_whose_notes_are_emptied_sends_empty_notes(self) -> None:
        assert task_patch_json(replace(_DONE, notes=""), _DONE_ENTRY) == {"notes": ""}

    def test_a_task_given_a_due_date_sends_its_due_date(self) -> None:
        due = "2027-01-15T00:00:00.000Z"
        assert task_patch_json(replace(_OPEN, due=due), _OPEN_ENTRY) == {"due": due}

    def test_a_task_whose_due_date_is_taken_away_sends_a_null_due_date(self) -> None:
        assert task_patch_json(replace(_DONE, due=None), _DONE_ENTRY) == {"due": None}


class TestTheStatus:
    def test_a_task_marked_done_sends_its_status_alone(self) -> None:
        assert task_patch_json(toggled_task(_OPEN), _OPEN_ENTRY) == {"status": "completed"}

    def test_a_task_opened_again_is_sent_open_with_no_completed_time(self) -> None:
        assert task_patch_json(toggled_task(_DONE), _DONE_ENTRY) == {
            "status": "needsAction",
            "completed": None,
        }

    def test_a_task_marked_done_that_keeps_a_completed_time_sends_no_time(self) -> None:
        reopened_then_done = replace(_DONE, status=TaskStatus.COMPLETED)
        entry = replace(_DONE_ENTRY, status=TaskStatus.NEEDS_ACTION)
        assert task_patch_json(reopened_then_done, entry) == {"status": "completed"}


class TestWhatIsNeverSent:
    def test_a_task_as_its_entry_gives_an_empty_body(self) -> None:
        assert task_patch_json(_DONE, _DONE_ENTRY) == {}

    def test_the_hidden_flag_the_times_and_the_links_are_not_sent(self) -> None:
        changed = replace(
            _DONE,
            hidden=False,
            updated="2026-12-28T12:00:00.000Z",
            completed=None,
            links=(Link("email", "a mail", "https://example.invalid/m"),),
        )
        assert task_patch_json(changed, _DONE_ENTRY) == {}

    def test_the_parent_and_the_position_are_not_sent(self) -> None:
        assert task_patch_json(replace(_OPEN, parent="x", position="05"), _OPEN_ENTRY) == {}


class TestSeveralFields:
    def test_a_task_retitled_and_opened_again_sends_the_title_and_the_open_status(self) -> None:
        changed = replace(toggled_task(_DONE), title="Echo now")
        assert task_patch_json(changed, _DONE_ENTRY) == {
            "title": "Echo now",
            "status": "needsAction",
            "completed": None,
        }
