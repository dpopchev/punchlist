"""The browser of the system -- an address is handed to a program with no stream of the terminal,
so what a browser writes or reads never reaches the view, and the program is not waited for.

The programs are those the variable BROWSER names, then xdg-open where there is a display and the
system is not macOS. They are started with no search for other browsers. Where none of them can be
started, the standard module `webbrowser` is asked, in a process of its own that is waited for.

The module is also a program: `python -m punchlist.browser ADDRESS`."""

import os
import shlex
import subprocess
import sys
import threading
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from punchlist.links import opens_in_browser

# The argument of the program that has the standard module open the address.
_STANDARD = "--standard"


class Started(Protocol):
    """A program that was started."""

    def wait(self) -> int: ...


# Starts a program and does not wait for it, as `subprocess.Popen` does; OSError where it cannot.
StartProgram = Callable[..., Started]
# Runs a program to its end, as `subprocess.run` does; OSError where it cannot be started.
RunProgram = Callable[..., "subprocess.CompletedProcess[bytes]"]


def _command(entry: str, address: str) -> list[str]:
    """The command of one entry of BROWSER, empty where it names no program.

    As the standard module reads it: an entry with `%s` is a command line, the address put in the
    place of each `%s` of its arguments, and any other entry is the name or path of one program.
    """
    if "%s" not in entry:
        return [entry, address] if entry else []
    try:
        words = shlex.split(entry)
    except ValueError:
        return []
    if words[-1:] == ["&"]:
        words = words[:-1]
    return [*words[:1], *(word.replace("%s", address) for word in words[1:])]


def browser_commands(address: str, environ: Mapping[str, str], platform: str) -> list[list[str]]:
    """The commands that may take the address, in the order they are tried."""
    entries = environ.get("BROWSER", "").split(os.pathsep)
    commands = [command for entry in entries if (command := _command(entry, address))]
    has_display = bool(environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY"))
    if platform != "darwin" and has_display:
        commands.append(["xdg-open", address])
    return commands


def _starts(command: list[str], start: StartProgram) -> bool:
    """Start the program apart from the terminal; whether it could be started.

    It has a session of its own, so it outlives the view. A thread waits for its end while this
    process runs, so it is not left behind as a finished process nobody asked about.
    """
    try:
        program = start(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    threading.Thread(target=program.wait, daemon=True).start()
    return True


def _standard_module_takes(address: str, run: RunProgram) -> bool:
    """Ask the standard module to open the address; whether it says a browser took it.

    A browser inherits the standard streams of the process that starts it, so it is asked from a
    process whose streams are all closed off.
    """
    try:
        done = run(
            [sys.executable, "-P", "-m", "punchlist.browser", _STANDARD, address],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return done.returncode == 0


def open_in_browser(
    address: str,
    *,
    environ: Mapping[str, str] = os.environ,
    platform: str = sys.platform,
    start: StartProgram = subprocess.Popen,
    run: RunProgram = subprocess.run,
) -> bool:
    """Hand the address to the browser of the system; whether it was handed over.

    Anything but an http or https address is handed to nothing. A program that starts took the
    address: how it ends is not asked, so a failure of its own is not seen.
    """
    if not opens_in_browser(address):
        return False
    if any(_starts(command, start) for command in browser_commands(address, environ, platform)):
        return True
    return _standard_module_takes(address, run)


def opened_status(arguments: Sequence[str], open_url: Callable[[str], bool]) -> int:
    """The exit status of the program: 0 when `open_url` took the one address given, else 1.

    Anything but one http or https address is not handed to `open_url`.
    """
    if len(arguments) != 1 or not opens_in_browser(arguments[0]):
        return 1
    return 0 if open_url(arguments[0]) else 1


if __name__ == "__main__":
    if sys.argv[1:2] == [_STANDARD]:
        sys.exit(opened_status(sys.argv[2:], webbrowser.open))
    sys.exit(opened_status(sys.argv[1:], open_in_browser))
