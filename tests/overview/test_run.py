"""The run of the overview -- every effect a fake over invented data."""

import pytest

from punchlist.overview import NOTHING_PULLED, STORE_NOT_READ, run
from punchlist.store import Store, StoredList, StoreError
from punchlist.task_list import TaskList

pytestmark = pytest.mark.command

_FULL = Store((StoredList(TaskList("l1", "Home", ""), ()),))


def _holds_no_store() -> Store:
    raise StoreError("the store is not JSON")


class Run:
    """One run over fakes; it records the stores shown and the lines said."""

    def __init__(self, store: Store) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(lambda: store, show=self.shown.append, out=self.said.append)


class _NotAStore:
    """One run whose store file holds no store; it records the stores shown and the lines said."""

    def __init__(self) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(_holds_no_store, show=self.shown.append, out=self.said.append)


class TestWithATaskList:
    def test_the_store_is_shown(self) -> None:
        assert Run(_FULL).shown == [_FULL]

    def test_nothing_is_said(self) -> None:
        assert Run(_FULL).said == []

    def test_the_status_is_0(self) -> None:
        assert Run(_FULL).status == 0


class TestWithNoTaskList:
    def test_the_line_is_said(self) -> None:
        assert Run(Store()).said == [NOTHING_PULLED]

    def test_the_line_names_gtasks_pull(self) -> None:
        assert "gtasks pull" in NOTHING_PULLED

    def test_no_view_is_shown(self) -> None:
        assert Run(Store()).shown == []

    def test_the_status_is_1(self) -> None:
        assert Run(Store()).status == 1


class TestWithAStoreThatHoldsNoStore:
    def test_the_line_says_the_store_could_not_be_read(self) -> None:
        assert _NotAStore().said == [STORE_NOT_READ]

    def test_no_view_is_shown(self) -> None:
        assert _NotAStore().shown == []

    def test_the_status_is_1(self) -> None:
        assert _NotAStore().status == 1
