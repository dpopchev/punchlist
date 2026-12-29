"""A test run stops at its start, with one line that names the part and the version, when textual
no longer holds a part the short wait for each key leans on.

The upgrade is a fake: the part is taken away in the test alone, never in the files of textual.
"""

import importlib.util
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from types import ModuleType

import pytest
from textual import _wait

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.edge  # reads the installed textual and starts a test run


def _step() -> ModuleType:
    """The file of the step as a module of its own."""
    spec = importlib.util.spec_from_file_location("key_wait_step", ROOT / "tests" / "conftest.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _press(self: object) -> None:
    self._press_keys()  # type: ignore[attr-defined]


def _press_keys() -> None:
    wait_for_idle()  # type: ignore[name-defined]  # noqa: F821


def _other() -> None:
    """A function that uses neither name."""


def _fakes(
    *, wait: bool = True, waits: bool = True, presses: bool = True
) -> tuple[ModuleType, ModuleType]:
    """A fake textual.app and textual.pilot, holding the parts that are asked for."""
    fake_app, fake_pilot = ModuleType("app"), ModuleType("pilot")
    if wait:
        vars(fake_app)["wait_for_idle"] = _wait.wait_for_idle
    vars(fake_app)["App"] = type("App", (), {"_press_keys": _press_keys if waits else _other})
    vars(fake_pilot)["Pilot"] = type("Pilot", (), {"press": _press if presses else _other})
    return fake_app, fake_pilot


def _refusal(part: str, release: str) -> str:
    return (
        f"textual {release} no longer holds {part}, which tests/conftest.py leans on"
        " to shorten the wait for each pressed key"
    )


@pytest.mark.parametrize(
    ("taken", "part"),
    [
        ({"wait": False}, "textual.app.wait_for_idle"),
        ({"waits": False}, "the call of wait_for_idle in textual.app.App._press_keys"),
        ({"presses": False}, "the call of _press_keys in textual.pilot.Pilot.press"),
    ],
)
def test_the_line_names_the_part_and_the_version(taken: dict[str, bool], part: str) -> None:
    fake_app, fake_pilot = _fakes(**taken)
    with pytest.raises(pytest.UsageError) as raised:
        _step().shorten_key_wait(fake_app, fake_pilot, "99.0")
    assert str(raised.value) == _refusal(part, "99.0")


def test_a_library_with_every_part_takes_the_short_wait() -> None:
    fake_app, fake_pilot = _fakes()
    step = _step()
    step.shorten_key_wait(fake_app, fake_pilot, "99.0")
    assert vars(fake_app)["wait_for_idle"] is step.key_wait


def test_a_test_run_stops_at_its_start_with_that_line(tmp_path: Path) -> None:
    (tmp_path / "upgraded.py").write_text(
        "import textual.app\n\ndel textual.app.wait_for_idle\n", encoding="utf-8"
    )
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "upgraded", "--collect-only", "-q", __file__],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    line = _refusal("textual.app.wait_for_idle", version("textual"))
    assert (run.returncode, run.stderr.strip()) == (4, f"ERROR: {line}")
