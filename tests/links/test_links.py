"""The web addresses of the notes, the links of a task and the guard of what a browser is given."""

import pytest

from punchlist.links import addresses_in, opens_in_browser, task_links
from punchlist.task import Link, Task, TaskStatus

pytestmark = pytest.mark.model


def _task(notes: str = "", links: tuple[Link, ...] = ()) -> Task:
    """An invented open task."""
    return Task(
        "t", "Alpha", notes, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, links
    )


@pytest.mark.parametrize(
    "address",
    [
        "http://example.invalid",
        "https://example.invalid/a?b=c&d=e#f",
        "HTTPS://EXAMPLE.INVALID/A",
        "http://127.0.0.1:8080/x",
    ],
)
def test_a_web_address_may_be_opened(address: str) -> None:
    assert opens_in_browser(address)


@pytest.mark.parametrize(
    "address",
    [
        "",
        "file:///invented/file",
        "javascript:alert(1)",
        "mailto:someone@example.invalid",
        "ftp://example.invalid/x",
        "data:text/html,x",
        "example.invalid",
        "www.example.invalid",
        "//example.invalid/x",
        "http:example.invalid",
        "https://",
        "https:///invented",
        " https://example.invalid",
        "https://example.invalid/a b",
        "https://example.invalid/\nfile:///x",
        "ht\ntps://example.invalid",
        "https://example.invalid/\x00",
        "-https://example.invalid",
    ],
)
def test_any_other_address_is_refused(address: str) -> None:
    assert not opens_in_browser(address)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("", []),
        ("no address here", []),
        ("see https://example.invalid/a.", ["https://example.invalid/a"]),
        ("(https://example.invalid/a), then", ["https://example.invalid/a"]),
        ("https://example.invalid/a_(b)", ["https://example.invalid/a_(b)"]),
        ("<https://example.invalid/a>", ["https://example.invalid/a"]),
        ('"http://example.invalid"', ["http://example.invalid"]),
        ("https://a.invalid\nhttp://b.invalid", ["https://a.invalid", "http://b.invalid"]),
        ("www.example.invalid and file:///x and javascript:x", []),
        ("https://", []),
    ],
)
def test_the_web_addresses_of_a_text(text: str, found: list[str]) -> None:
    assert addresses_in(text) == found


class TestTheLinksOfATask:
    def test_a_task_with_none_has_no_link(self) -> None:
        assert task_links(_task("nothing")) == ()

    def test_the_notes_come_before_the_links_of_google(self) -> None:
        task = _task("https://a.invalid", (Link("email", "Mail", "https://b.invalid"),))
        assert [link.link for link in task_links(task)] == [
            "https://a.invalid",
            "https://b.invalid",
        ]

    def test_an_address_stands_once(self) -> None:
        task = _task(
            "https://a.invalid https://a.invalid", (Link("email", "Mail", "https://a.invalid"),)
        )
        assert len(task_links(task)) == 1

    def test_a_link_of_google_of_another_scheme_is_kept_to_be_refused(self) -> None:
        link = Link("email", "", "file:///x")
        assert task_links(_task(links=(link,))) == (link,)

    def test_a_link_of_google_with_no_address_is_none(self) -> None:
        assert task_links(_task(links=(Link("email", "Mail", ""),))) == ()
