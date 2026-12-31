"""The process that hands an address to the browser. No browser is opened: the run of a program
and the opening of an address are fakes of this module, and the one real process is given an
address it refuses, with no variable and no path that names a browser."""

import subprocess
import sys

import pytest

from punchlist.browser import open_in_browser, opened_status

pytestmark = pytest.mark.edge

_ADDRESS = "https://example.invalid/a?b=c&d=e"


def _asked(address: str = _ADDRESS, status: int = 0) -> tuple[bool, list[str], dict[str, object]]:
    """Open the address with a fake run that ends with `status`: the answer, the arguments of the
    program and how it was run."""
    arguments: list[str] = []
    options: dict[str, object] = {}

    def run(program: list[str], **given: object) -> subprocess.CompletedProcess[bytes]:
        arguments.extend(program)
        options.update(given)
        return subprocess.CompletedProcess(program, status)

    return open_in_browser(address, run), arguments, options


def test_the_program_is_given_the_address_as_one_argument() -> None:
    assert _asked()[1] == [sys.executable, "-P", "-m", "punchlist.browser", _ADDRESS]


@pytest.mark.parametrize("stream", ["stdin", "stdout", "stderr"])
def test_the_program_has_no_stream_of_the_view(stream: str) -> None:
    assert _asked()[2][stream] == subprocess.DEVNULL


@pytest.mark.parametrize(("status", "taken"), [(0, True), (1, False)])
def test_the_status_of_the_program_says_whether_it_was_taken(status: int, taken: bool) -> None:
    assert _asked(status=status)[0] is taken


def test_a_program_that_cannot_be_started_took_nothing() -> None:
    def run(program: list[str], **given: object) -> subprocess.CompletedProcess[bytes]:
        raise OSError("no such program")

    assert open_in_browser(_ADDRESS, run) is False


def _opened(arguments: list[str], *, takes: bool = True) -> tuple[int, list[str]]:
    """Run the program over the arguments with a fake opener: its status and what it opened."""
    opened: list[str] = []

    def open_url(address: str) -> bool:
        opened.append(address)
        return takes

    return opened_status(arguments, open_url), opened


def test_a_web_address_is_opened() -> None:
    assert _opened([_ADDRESS]) == (0, [_ADDRESS])


def test_an_address_the_opener_does_not_take_gives_1() -> None:
    assert _opened([_ADDRESS], takes=False)[0] == 1


@pytest.mark.parametrize(
    "arguments",
    [[], ["file:///x"], ["javascript:alert(1)"], ["example.invalid"], [_ADDRESS, _ADDRESS]],
)
def test_anything_but_one_web_address_opens_nothing(arguments: list[str]) -> None:
    assert _opened(arguments) == (1, [])


def test_the_program_of_the_module_refuses_a_file_address() -> None:
    done = subprocess.run(
        [sys.executable, "-P", "-m", "punchlist.browser", "file:///invented"],
        env={"PATH": ""},
        capture_output=True,
        check=False,
    )
    assert done.returncode == 1
