"""The body of the POST that makes a task added here at Google: what the task holds that Google
takes on an insert."""

from dataclasses import replace

import pytest

from punchlist.task import Task, TaskStatus, task_insert_json

pytestmark = pytest.mark.model

_NEW = Task("local-1", "Golf", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "25", False, ())


class TestTheBodyOfAnInsert:
    def test_a_task_with_a_title_alone_sends_its_title_alone(self) -> None:
        assert task_insert_json(_NEW) == {"title": "Golf"}

    def test_notes_are_sent_when_there_are_some(self) -> None:
        assert task_insert_json(replace(_NEW, notes="Call first")) == {
            "title": "Golf",
            "notes": "Call first",
        }

    def test_a_due_date_is_sent_when_there_is_one(self) -> None:
        body = task_insert_json(replace(_NEW, due="2027-01-15T00:00:00.000Z"))
        assert body == {"title": "Golf", "due": "2027-01-15T00:00:00.000Z"}

    def test_a_task_marked_done_after_it_was_added_is_sent_with_its_status(self) -> None:
        assert task_insert_json(replace(_NEW, status=TaskStatus.COMPLETED)) == {
            "title": "Golf",
            "status": "completed",
        }

    def test_an_empty_title_is_sent_as_the_empty_text(self) -> None:
        assert task_insert_json(replace(_NEW, title="")) == {"title": ""}

    def test_the_id_the_parent_the_position_and_the_times_are_never_sent(self) -> None:
        body = task_insert_json(
            replace(
                _NEW, parent="p", completed="2026-12-01T09:00:00.000Z", updated="u", hidden=True
            )
        )
        assert body == {"title": "Golf"}
