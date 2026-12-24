"""Tests for punchlist.task_list -- the titles of the task lists of an account."""

from collections.abc import Mapping

import pytest

from punchlist.task_list import list_titles

pytestmark = pytest.mark.view


def test_an_answer_with_no_items_gives_no_titles() -> None:
    assert list_titles(lambda token: {}) == []


def test_one_page_gives_its_titles() -> None:
    page = {"items": [{"title": "Home"}, {"title": "Work"}]}
    assert list_titles(lambda token: page) == ["Home", "Work"]


def test_two_pages_give_the_titles_of_both_in_order() -> None:
    pages: Mapping[str | None, dict[str, object]] = {
        None: {"items": [{"title": "A"}], "nextPageToken": "p2"},
        "p2": {"items": [{"title": "B"}]},
    }
    assert list_titles(lambda token: pages[token]) == ["A", "B"]
