"""A test run shortens the wait of the test driver for each pressed key and leaves a pause as the
library has it.

The tests read what the run set and time nothing, so the load of the machine cannot fail them.
"""

import asyncio
from pathlib import Path
from types import ModuleType

import pytest
from textual import _wait, app, pilot

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.edge  # reads what this run set on the installed textual


@pytest.fixture
def step(pytestconfig: pytest.Config) -> ModuleType:
    """The file of the step as this run loaded it."""
    loaded = pytestconfig.pluginmanager.get_plugin(str(ROOT / "tests" / "conftest.py"))
    assert loaded is not None
    return loaded


def test_the_wait_for_a_key_is_the_one_the_run_set(step: ModuleType) -> None:
    assert vars(app)["wait_for_idle"] is step.key_wait


def test_the_step_of_that_wait_is_5_ms(step: ModuleType) -> None:
    assert step.STEP_S == 0.005


def test_that_wait_sleeps_in_that_step(step: ModuleType) -> None:
    asked: list[float] = []

    async def record(delay: float) -> None:
        asked.append(delay)

    asyncio.run(step.key_wait(0, sleep=record))
    assert set(asked) == {step.STEP_S}


def test_a_pause_keeps_the_wait_of_the_library() -> None:
    assert vars(pilot)["wait_for_idle"] is _wait.wait_for_idle
