"""The README holds the setup steps of punch login and their closing lines, word for word.

The steps are read from the data of punchlist.client; the README is compared with its words
joined by single spaces, so a line break of the Markdown does not count.
"""

from pathlib import Path

import pytest

from punchlist.client import SETUP_CLOSING, SETUP_STEPS

pytestmark = pytest.mark.edge  # an adapter over a local file: the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def _flat(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.parametrize("step", [step.replace(", {path}", "") for step in SETUP_STEPS])
def test_the_readme_holds_the_step(step: str) -> None:
    assert _flat(step) in _README


@pytest.mark.parametrize("line", SETUP_CLOSING)
def test_the_readme_holds_the_closing_line(line: str) -> None:
    assert _flat(line) in _README
