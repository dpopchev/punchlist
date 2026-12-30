"""The expected of B-0032: punch pull prints the two versions of a conflict so that a reader sees
they differ, when two long titles or two long notes share their first characters, or differ only
past the room of a row.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`. The task of the store is held here with
one value, and the stand-in holds the same task with another. No test reaches Google or opens a
browser.

A test marked as an expected failure fails while each row is cut at 80 columns from its end.
"""

from collections.abc import Iterator
from dataclasses import dataclass, replace

import pytest
from google_standin import machine, serving

from punchlist.store import Store, StoredList, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_HEAD = 29  # the columns of a row before its value
_SHARED = "Pack the car for the long drive to the lake house and the cabin up north, and so"
_HERE = f"{_SHARED} on Monday"
_AT_GOOGLE = f"{_SHARED} on Friday"

_cut = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="B-0032: a row cut at 80 columns hides where values differ",
)


def _task(title: str, notes: str = "") -> Task:
    """An invented open task of the one task list."""
    return Task("a", title, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())


def _in_the_middle(day: str) -> str:
    """A title whose day starts near character 70."""
    return f"{_SHARED[:66]} {day} and take the long ropes"


@dataclass(frozen=True)
class _Case:
    """The task as this machine and as Google hold it, and the long value of each."""

    held: Task
    at_google: Task
    values: tuple[str, str]


_CASES = {
    "title": _Case(_task(_HERE), _task(_AT_GOOGLE), (_HERE, _AT_GOOGLE)),
    "notes": _Case(_task("Alpha", _HERE), _task("Alpha", _AT_GOOGLE), (_HERE, _AT_GOOGLE)),
    "middle": _Case(
        _task(_in_the_middle("Monday")),
        _task(_in_the_middle("Friday")),
        (_in_the_middle("Monday"), _in_the_middle("Friday")),
    ),
}


@dataclass
class _Pulled:
    """What one pull printed and left behind."""

    case: _Case
    status: int
    lines: list[str]
    writes: list[tuple[str, str, object]]
    before: bytes
    after: bytes

    def rows(self) -> list[str]:
        """The rows of the one block, between its header and the line of the count."""
        return self.lines[1:-1]

    def values(self) -> tuple[str, str]:
        """The value printed for this machine and for Google, its rows joined by one space."""
        rows = self.rows()
        google = next(n for n, row in enumerate(rows) if row.startswith(f"{'':<15}Google"))
        here, at_google = (
            " ".join(row[_HEAD:] for row in part) for part in (rows[:google], rows[google:])
        )
        return here, at_google


@pytest.fixture(scope="module", params=list(_CASES))
def pulled(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Pulled]:
    """The pull of a store whose one task, "Alpha" at the last pull, was changed on both sides."""
    case = _CASES[request.param]
    read = Store((StoredList(TaskList("l1", "Errands", ""), (_task("Alpha"),)),))
    base = pulled_store(Store(), read)
    changed = replace(base.lists[0], tasks=(case.held,))
    for google in serving({"l1": "Errands"}, {"l1": (case.at_google,)}):
        folder = tmp_path_factory.mktemp("pull")
        punch = machine(google, folder, replace(base, lists=(changed,)))
        path = folder / "state" / "store.json"
        before = path.read_bytes()
        done = punch("pull")
        yield _Pulled(
            case,
            done.returncode,
            done.stdout.splitlines(),
            google.writes_made(),
            before,
            path.read_bytes(),
        )


def test_the_exit_status_is_one(pulled: _Pulled) -> None:
    assert pulled.status == 1


@_cut
def test_the_two_versions_print_rows_that_differ(pulled: _Pulled) -> None:
    here, at_google = pulled.values()
    assert here != at_google


@_cut
def test_the_value_of_this_machine_stands_whole(pulled: _Pulled) -> None:
    assert pulled.values()[0] == pulled.case.values[0]


@_cut
def test_the_value_at_google_stands_whole(pulled: _Pulled) -> None:
    assert pulled.values()[1] == pulled.case.values[1]


def test_no_row_is_wider_than_80_columns(pulled: _Pulled) -> None:
    assert max(len(row) for row in pulled.rows()) <= 80


def test_nothing_is_written_to_google(pulled: _Pulled) -> None:
    assert pulled.writes == []


def test_the_store_is_as_it_was_byte_for_byte(pulled: _Pulled) -> None:
    assert pulled.after == pulled.before
