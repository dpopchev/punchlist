"""The run of the overview -- every effect a fake over invented data."""

import pytest

from punchlist.overview import STORE_NOT_READ, run
from punchlist.store import Store, StoredList, StoreError
from punchlist.sync import Sync
from punchlist.task_list import TaskList

pytestmark = pytest.mark.command

_FULL = Store((StoredList(TaskList("l1", "Home", ""), ()),))


def _no_save(store: Store) -> None:
    raise AssertionError("a store file that exists is never saved at the first run")


def _holds_no_store() -> Store:
    raise StoreError("the store is not JSON")


class Run:
    """One run over fakes; it records the stores shown and the lines said."""

    def __init__(self, store: Store, *, token_stored: bool = False) -> None:
        self.shown: list[Store] = []
        self.syncs: list[Sync] = []
        self.said: list[str] = []
        self.status = run(
            lambda: store,
            store_exists=lambda: True,
            save=_no_save,
            token_is_stored=lambda: token_stored,
            show=self._show,
            out=self.said.append,
        )

    def _show(self, store: Store, sync: Sync) -> None:
        self.shown.append(store)
        self.syncs.append(sync)


class _NotAStore:
    """One run whose store file holds no store; it records the stores shown and the lines said."""

    def __init__(self) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(
            _holds_no_store,
            store_exists=lambda: True,
            save=_no_save,
            token_is_stored=lambda: False,
            show=lambda store, sync: self.shown.append(store),
            out=self.said.append,
        )


class TestWithATaskList:
    def test_the_store_is_shown(self) -> None:
        assert Run(_FULL).shown == [_FULL]

    def test_nothing_is_said(self) -> None:
        assert Run(_FULL).said == []

    def test_the_status_is_0(self) -> None:
        assert Run(_FULL).status == 0


class TestTheSyncGivenToTheView:
    def test_with_no_token_stored_it_is_local_only(self) -> None:
        assert Run(_FULL, token_stored=False).syncs == [Sync.LOCAL_ONLY]

    def test_with_a_token_stored_it_is_google_tasks(self) -> None:
        assert Run(_FULL, token_stored=True).syncs == [Sync.GOOGLE_TASKS]


class TestWithNoTaskList:
    def test_the_view_is_shown_with_the_store(self) -> None:
        assert Run(Store()).shown == [Store()]

    def test_nothing_is_said(self) -> None:
        assert Run(Store()).said == []

    def test_the_status_is_0(self) -> None:
        assert Run(Store()).status == 0

    def test_with_no_token_stored_the_view_is_given_local_only(self) -> None:
        assert Run(Store(), token_stored=False).syncs == [Sync.LOCAL_ONLY]

    def test_with_a_token_stored_the_view_is_given_google_tasks(self) -> None:
        assert Run(Store(), token_stored=True).syncs == [Sync.GOOGLE_TASKS]


class TestWithAStoreThatHoldsNoStore:
    def test_the_line_says_the_store_could_not_be_read(self) -> None:
        assert _NotAStore().said == [STORE_NOT_READ]

    def test_no_view_is_shown(self) -> None:
        assert _NotAStore().shown == []

    def test_the_status_is_1(self) -> None:
        assert _NotAStore().status == 1
