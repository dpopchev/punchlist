"""The program that takes an address: which it is, how it is started, and the program of the module.

No browser is opened: the start of a program, the run of one and the opening of an address are
fakes of this module, and the one real process is given an address it refuses, with no variable and
no path that names a browser.
"""

import os
import subprocess
import sys
import threading
from dataclasses import dataclass, field

import pytest

from punchlist.browser import browser_commands, open_in_browser, opened_status

pytestmark = pytest.mark.edge

_ADDRESS = "https://example.invalid/a?b=c&d=e"
_PICKED = {"BROWSER": "/invented/browser"}
_DISPLAY = {"DISPLAY": ":0"}
_STANDARD = [sys.executable, "-P", "-m", "punchlist.browser", "--standard", _ADDRESS]
_NOT_WEB = ["file:///x", "javascript:alert(1)", "example.invalid", "https://a b", "-x"]


def _entries(*entries: str) -> dict[str, str]:
    return {"BROWSER": os.pathsep.join(entries)}


@pytest.mark.parametrize(
    ("environ", "commands"),
    [
        ({}, []),
        (_PICKED, [["/invented/browser", _ADDRESS]]),
        (_DISPLAY, [["xdg-open", _ADDRESS]]),
        ({"WAYLAND_DISPLAY": "w"}, [["xdg-open", _ADDRESS]]),
        (_PICKED | _DISPLAY, [["/invented/browser", _ADDRESS], ["xdg-open", _ADDRESS]]),
        (_entries("first", "", "second"), [["first", _ADDRESS], ["second", _ADDRESS]]),
        (_entries("/a folder/browser"), [["/a folder/browser", _ADDRESS]]),
        (_entries("opener -n %s"), [["opener", "-n", _ADDRESS]]),
        (_entries("opener --url=%s"), [["opener", f"--url={_ADDRESS}"]]),
        (_entries("'/a folder/opener' %s &"), [["/a folder/opener", _ADDRESS]]),
        (_entries("opener '%s"), []),
    ],
)
def test_the_variables_say_which_programs_may_take_the_address(
    environ: dict[str, str], commands: list[list[str]]
) -> None:
    assert browser_commands(_ADDRESS, environ, "linux") == commands


def test_on_macos_xdg_open_is_not_tried() -> None:
    assert browser_commands(_ADDRESS, _DISPLAY, "darwin") == []


@dataclass
class _Process:
    """A program that runs until the test ends it, for ten seconds at most."""

    end: threading.Event = field(default_factory=threading.Event)
    ended: threading.Event = field(default_factory=threading.Event)
    waited: threading.Event = field(default_factory=threading.Event)

    def wait(self) -> int:
        self.waited.set()
        self.end.wait(10)
        self.ended.set()
        return 0


@dataclass
class _System:
    """Fakes of the start and the run of a program: those in `missing` cannot be started, and the
    run of the standard module ends with `status`."""

    missing: tuple[str, ...] = ()
    status: int = 0
    process: _Process = field(default_factory=_Process)
    started: list[list[str]] = field(default_factory=list[list[str]])
    ran: list[list[str]] = field(default_factory=list[list[str]])
    options: dict[str, object] = field(default_factory=dict[str, object])

    def start(self, command: list[str], **given: object) -> _Process:
        self.started.append(command)
        self.options.update(given)
        if command[0] in self.missing:
            raise OSError("no such program")
        return self.process

    def run(self, command: list[str], **given: object) -> subprocess.CompletedProcess[bytes]:
        self.ran.append(command)
        self.options.update(given)
        return subprocess.CompletedProcess(command, self.status)

    def open(self, environ: dict[str, str], address: str = _ADDRESS) -> bool:
        return open_in_browser(
            address, environ=environ, platform="linux", start=self.start, run=self.run
        )


def test_the_program_of_the_variable_is_started_itself() -> None:
    system = _System()
    system.open(_PICKED)
    assert system.started == [["/invented/browser", _ADDRESS]]


def test_a_started_program_took_the_address() -> None:
    assert _System().open(_PICKED) is True


def test_no_second_way_is_tried_after_a_started_program() -> None:
    system = _System()
    system.open(_PICKED | _DISPLAY)
    assert (len(system.started), system.ran) == (1, [])


def test_the_program_is_not_waited_for_by_the_caller() -> None:
    system = _System()
    system.open(_PICKED)
    ended = system.process.ended.is_set()
    system.process.end.set()
    assert not ended


def test_the_program_is_waited_for_beside_the_caller_so_none_is_left_behind() -> None:
    system = _System()
    system.process.end.set()
    system.open(_PICKED)
    assert system.process.waited.wait(10)


@pytest.mark.parametrize("stream", ["stdin", "stdout", "stderr"])
def test_the_program_has_no_stream_of_the_view(stream: str) -> None:
    system = _System()
    system.open(_PICKED)
    assert system.options[stream] == subprocess.DEVNULL


def test_the_program_has_a_session_of_its_own() -> None:
    system = _System()
    system.open(_PICKED)
    assert system.options["start_new_session"] is True


def test_the_next_program_is_tried_when_one_cannot_be_started() -> None:
    system = _System(missing=("/invented/browser",))
    system.open(_PICKED | _DISPLAY)
    assert system.started[1:] == [["xdg-open", _ADDRESS]]


def test_the_standard_module_is_the_last_way() -> None:
    system = _System(missing=("/invented/browser",))
    system.open(_PICKED)
    assert system.ran == [_STANDARD]


@pytest.mark.parametrize("stream", ["stdin", "stdout", "stderr"])
def test_the_standard_module_has_no_stream_of_the_view(stream: str) -> None:
    system = _System()
    system.open({})
    assert system.options[stream] == subprocess.DEVNULL


@pytest.mark.parametrize(("status", "taken"), [(0, True), (1, False)])
def test_the_status_of_the_last_way_says_whether_it_was_taken(status: int, taken: bool) -> None:
    system = _System(missing=("/invented/browser", "xdg-open"), status=status)
    assert system.open(_PICKED | _DISPLAY) is taken


def test_a_last_way_that_cannot_be_started_took_nothing() -> None:
    def run(command: list[str], **given: object) -> subprocess.CompletedProcess[bytes]:
        raise OSError("no such program")

    assert open_in_browser(_ADDRESS, environ={}, start=_System().start, run=run) is False


@pytest.mark.parametrize("address", _NOT_WEB)
def test_anything_but_a_web_address_starts_nothing(address: str) -> None:
    system = _System()
    system.open(_PICKED | _DISPLAY, address)
    assert system.started + system.ran == []


@pytest.mark.parametrize("address", _NOT_WEB)
def test_anything_but_a_web_address_is_not_taken(address: str) -> None:
    assert _System().open(_PICKED, address) is False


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


@pytest.mark.parametrize("flags", [[], ["--standard"]])
def test_the_program_of_the_module_refuses_a_file_address(flags: list[str]) -> None:
    done = subprocess.run(
        [sys.executable, "-P", "-m", "punchlist.browser", *flags, "file:///invented"],
        env={"PATH": ""},
        capture_output=True,
        check=False,
    )
    assert done.returncode == 1
