"""The id the entry gives a task added on this machine, which Google has never seen."""

import re

import pytest

from punchlist.cli import new_task_id

pytestmark = pytest.mark.edge


class TestTheIdOfATaskAddedHere:
    def test_it_begins_with_local(self) -> None:
        assert new_task_id().startswith("local-")

    def test_it_ends_with_the_32_hex_digits_of_a_uuid(self) -> None:
        assert re.fullmatch(r"local-[0-9a-f]{32}", new_task_id()) is not None

    def test_two_ids_differ(self) -> None:
        assert new_task_id() != new_task_id()

    def test_a_thousand_ids_are_a_thousand_ids(self) -> None:
        assert len({new_task_id() for _ in range(1000)}) == 1000
