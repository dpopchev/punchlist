"""The task module holds no counter of the changes: the changes are counted from their list."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the source of the task module as text; no code is run

ROOT = Path(__file__).resolve().parents[2]


def test_the_task_module_holds_no_changed_task_count() -> None:
    source = (ROOT / "src" / "punchlist" / "task.py").read_text(encoding="utf-8")
    assert "changed_task_count" not in source
