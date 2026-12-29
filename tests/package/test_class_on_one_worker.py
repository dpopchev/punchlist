"""make test keeps the tests of one class on one worker: the pytest line of the target groups
them by class, so a fixture a class shares runs once for it."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.edge  # reads the recipe make would run


def test_the_pytest_line_of_make_test_groups_the_tests_by_class() -> None:
    recipe = subprocess.run(
        ["make", "--dry-run", "test"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    assert re.search(r"\bpytest -n \S+ --dist loadscope\b", recipe) is not None
