"""The docstring of the tests of the subtasks of a parent not shown names the parents p and q.

The module is read as text and its words joined by single spaces, so a line break does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the test module of the checkout

_ROOT = Path(__file__).resolve().parents[2]
_TESTS = " ".join(
    (_ROOT / "tests/task/test_orphan_subtasks.py").read_text(encoding="utf-8").split()
)


def test_the_docstring_of_the_orphan_tests_names_the_parents_p_and_q() -> None:
    assert "The subtasks of a parent p or q are positions among the subtasks" in _TESTS


def test_the_docstring_of_the_orphan_tests_no_longer_names_the_parents_a_b_and_c() -> None:
    assert "The subtasks of a parent a, b or c are positions" not in _TESTS
