"""The browser of the system -- an address is handed to it from a process of its own, so what a
browser writes or reads never reaches the terminal of the view.

The module is also the program of that process: `python -m punchlist.browser ADDRESS`."""

import subprocess
import sys
import webbrowser
from collections.abc import Callable, Sequence

from punchlist.links import opens_in_browser

# Runs a program to its end with no terminal, as `subprocess.run` does.
RunProgram = Callable[..., "subprocess.CompletedProcess[bytes]"]


def opened_status(arguments: Sequence[str], open_url: Callable[[str], bool]) -> int:
    """The exit status of the program: 0 when `open_url` took the one address given, else 1.

    Anything but one http or https address is not handed to `open_url`.
    """
    if len(arguments) != 1 or not opens_in_browser(arguments[0]):
        return 1
    return 0 if open_url(arguments[0]) else 1


def open_in_browser(address: str, run: RunProgram = subprocess.run) -> bool:
    """Hand the address to the browser of the system; whether it was taken.

    The standard library chooses the browser, the variable BROWSER first. A browser inherits the
    standard streams of the process that starts it, so it is started from a process whose streams
    are all closed off: it writes nothing over the view and takes no key from it. A process that
    cannot be started is an address not taken.
    """
    try:
        done = run(
            [sys.executable, "-P", "-m", "punchlist.browser", address],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return done.returncode == 0


if __name__ == "__main__":
    sys.exit(opened_status(sys.argv[1:], webbrowser.open))
