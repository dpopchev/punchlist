"""The sync set up and the line that says it: pure, no effect."""

import pytest

from punchlist.sync import Sync, make_sync, sync_line

pytestmark = pytest.mark.model


def test_with_no_token_stored_no_sync_is_set_up() -> None:
    assert make_sync(token_stored=False) is Sync.LOCAL_ONLY


def test_with_a_token_stored_google_tasks_is_the_sync_set_up() -> None:
    assert make_sync(token_stored=True) is Sync.GOOGLE_TASKS


def test_the_line_of_no_sync_says_local_only_and_no_sync_is_set_up() -> None:
    assert sync_line(Sync.LOCAL_ONLY) == "Local only: no sync is set up."


def test_the_line_of_google_tasks_names_it_as_the_sync() -> None:
    assert sync_line(Sync.GOOGLE_TASKS) == "Sync: Google Tasks."


@pytest.mark.parametrize("sync", list(Sync))
def test_a_line_is_one_line(sync: Sync) -> None:
    assert "\n" not in sync_line(sync)


@pytest.mark.parametrize("sync", list(Sync))
def test_a_line_asks_for_no_pull(sync: Sync) -> None:
    assert "punch pull" not in sync_line(sync)


@pytest.mark.parametrize("sync", list(Sync))
def test_a_line_asks_for_no_login(sync: Sync) -> None:
    assert "punch login" not in sync_line(sync)
