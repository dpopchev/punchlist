"""The README says which program gx starts, that it is not waited for, and what is then not seen.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


@pytest.mark.parametrize(
    "words",
    [
        "starts the program the variable `BROWSER` names, with no search for other browsers",
        "`xdg-open` where there is a display, except on macOS",
        "an entry with `%s` is a command line, the address put in place of `%s`",
        "does not wait for it",
        "a program that starts and then fails is not seen",
        "The line says `No browser could open` and the address when no program could be started",
        "`punch login --browser` asks `webbrowser` alone",
    ],
)
def test_the_readme_says_it(words: str) -> None:
    assert words in _README
