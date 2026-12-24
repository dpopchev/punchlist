"""The first run of the overview -- with no store file the demo is saved and shown; fakes only."""

import pytest

from punchlist.demo import demo_store
from punchlist.overview import DEMO_NOT_WRITTEN, STORE_NOT_READ, run
from punchlist.store import SaveStore, Store, StoreError
from punchlist.sync import Sync

pytestmark = pytest.mark.command

_FULL = demo_store()


class Run:
    """One run over fakes; the file is missing or not as `exists` says. It records what happened.

    A missing file loads as the empty store, as the real load gives it, so a run that asked the
    load instead of the file would show an empty store.
    """

    def __init__(
        self, *, exists: bool, store: Store | None = None, fails: OSError | StoreError | None = None
    ) -> None:
        self.events: list[str] = []
        self.shown: list[Store] = []
        self.saved: list[Store] = []
        self.syncs: list[Sync] = []
        self.said: list[str] = []
        self.loaded = 0
        self._store = Store() if store is None else store
        self._fails = fails
        self.status = run(
            self._load,
            store_exists=lambda: exists,
            save=self._save(),
            token_is_stored=lambda: False,
            show=self._show,
            out=self.said.append,
        )

    def _load(self) -> Store:
        self.loaded += 1
        return self._store

    def _save(self) -> SaveStore:
        def save(store: Store) -> None:
            self.events.append("save")
            if self._fails is not None:
                raise self._fails
            self.saved.append(store)

        return save

    def _show(self, store: Store, sync: Sync) -> None:
        self.events.append("show")
        self.shown.append(store)
        self.syncs.append(sync)


class TestWithNoStoreFile:
    def test_the_view_is_shown_with_the_demo(self) -> None:
        assert Run(exists=False).shown == [demo_store()]

    def test_the_demo_is_saved_whole_once(self) -> None:
        assert Run(exists=False).saved == [demo_store()]

    def test_the_demo_is_saved_before_the_view_opens(self) -> None:
        assert Run(exists=False).events == ["save", "show"]

    def test_the_store_is_not_loaded(self) -> None:
        assert Run(exists=False).loaded == 0

    def test_the_sync_is_given_to_the_view_as_before(self) -> None:
        assert Run(exists=False).syncs == [Sync.LOCAL_ONLY]

    def test_nothing_is_said(self) -> None:
        assert Run(exists=False).said == []

    def test_the_status_is_0(self) -> None:
        assert Run(exists=False).status == 0


class TestWithAStoreFileOfNoTaskList:
    def test_the_view_is_shown_with_the_empty_store(self) -> None:
        assert Run(exists=True).shown == [Store()]

    def test_nothing_is_saved(self) -> None:
        assert Run(exists=True).saved == []

    def test_the_status_is_0(self) -> None:
        assert Run(exists=True).status == 0


class TestWithAStoreFileOfTaskLists:
    def test_the_store_of_the_file_is_shown_not_the_demo(self) -> None:
        other = Store(_FULL.lists[:1])
        assert Run(exists=True, store=other).shown == [other]

    def test_nothing_is_saved(self) -> None:
        assert Run(exists=True, store=Store(_FULL.lists[:1])).saved == []


class TestWithADemoThatCannotBeWritten:
    def test_the_line_names_the_error_and_that_no_store_file_was_made(self) -> None:
        ran = Run(exists=False, fails=PermissionError("denied"))
        assert ran.said == [DEMO_NOT_WRITTEN.format(error="denied")]

    def test_the_line_of_a_store_that_is_refused_is_the_same(self) -> None:
        ran = Run(exists=False, fails=StoreError("the store is not JSON"))
        assert ran.said == [DEMO_NOT_WRITTEN.format(error="the store is not JSON")]

    def test_no_view_is_shown(self) -> None:
        assert Run(exists=False, fails=OSError("disk full")).shown == []

    def test_the_status_is_1(self) -> None:
        assert Run(exists=False, fails=OSError("disk full")).status == 1

    def test_the_line_is_not_the_one_of_a_store_that_cannot_be_read(self) -> None:
        assert STORE_NOT_READ not in Run(exists=False, fails=OSError("disk full")).said
