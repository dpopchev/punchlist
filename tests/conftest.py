"""A shorter wait for each key a test presses with the test driver of Textual.

For each key, `App._press_keys` of textual awaits `wait_for_idle(0)` twice, and each wait sleeps
in steps of 20 ms until the process is idle. Every test run replaces the name `wait_for_idle` that
`textual.app` imported with the same wait in steps of 5 ms. Nothing else changes: a pause a test
asks for goes through the name `textual.pilot` imported, and the waits for a screen and for the
animator stay as they are.

These are private parts of textual, so the run stops at its start, with one line that names the
part and the version, when an upgrade takes one of them away.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from importlib.metadata import version
from types import ModuleType

import pytest
from textual import app, pilot

STEP_S = 0.005

# Waits that many seconds without blocking the event loop.
Sleep = Callable[[float], Awaitable[None]]


async def key_wait(
    min_sleep: float = 0, max_sleep: float = 1, sleep: Sleep = asyncio.sleep
) -> None:
    """Sleep in steps of 5 ms until the process is idle, as `wait_for_idle` does in steps of 20."""
    start = time.monotonic()
    while True:
        busy_from = time.process_time()
        await sleep(STEP_S)
        busy = time.process_time() - busy_from
        elapsed = time.monotonic() - start
        if elapsed >= max_sleep or (elapsed > min_sleep and busy < STEP_S / 20):
            return


def _names(owner: object, function: str, name: str) -> bool:
    """Whether the function of the owner is there and its code uses the name."""
    code = getattr(getattr(owner, function, None), "__code__", None)
    return code is not None and name in code.co_names


def shorten_key_wait(app_module: ModuleType, pilot_module: ModuleType, release: str) -> None:
    """Set the short wait for each key, or raise a usage error naming the part that is gone."""
    parts = {
        "textual.app.wait_for_idle": hasattr(app_module, "wait_for_idle"),
        "the call of wait_for_idle in textual.app.App._press_keys": _names(
            getattr(app_module, "App", None), "_press_keys", "wait_for_idle"
        ),
        "the call of _press_keys in textual.pilot.Pilot.press": _names(
            getattr(pilot_module, "Pilot", None), "press", "_press_keys"
        ),
    }
    for part, there in parts.items():
        if not there:
            raise pytest.UsageError(
                f"textual {release} no longer holds {part}, which tests/conftest.py leans on"
                " to shorten the wait for each pressed key"
            )
    vars(app_module)["wait_for_idle"] = key_wait


def pytest_configure() -> None:
    shorten_key_wait(app, pilot, version("textual"))
