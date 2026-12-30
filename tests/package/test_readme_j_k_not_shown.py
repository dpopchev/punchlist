"""The README says that J and K pass a task not shown in the way, as the other keys do.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_j_and_k_pass_a_task_not_shown_in_the_way() -> None:
    assert "A task not shown, or a task of the other group, in the way is passed" in _README


def test_the_readme_no_longer_says_j_and_k_pass_a_hidden_task_in_the_way() -> None:
    assert "A hidden task, or a task of the other group, in the way" not in _README
