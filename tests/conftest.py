"""A shorter wait for each key a test presses with the test driver of Textual.

For each key, `App._press_keys` of textual awaits `wait_for_idle(0)` twice, and each wait sleeps
in steps of 20 ms until the process is idle. Every test run replaces the name `wait_for_idle` that
`textual.app` imported with the same wait in steps of 5 ms. Nothing else changes: a pause a test
asks for goes through the name `textual.pilot` imported, and the waits for a screen and for the
animator stay as they are.
"""

import asyncio
import time
from types import ModuleType

from textual import app

_STEP_S = 0.005


async def key_wait(min_sleep: float = 0, max_sleep: float = 1) -> None:
    """Sleep in steps of 5 ms until the process is idle, as `wait_for_idle` does in steps of 20."""
    start = time.monotonic()
    while True:
        busy_from = time.process_time()
        await asyncio.sleep(_STEP_S)
        busy = time.process_time() - busy_from
        elapsed = time.monotonic() - start
        if elapsed >= max_sleep or (elapsed > min_sleep and busy < _STEP_S / 20):
            return


def shorten_key_wait(app_module: ModuleType) -> None:
    """Set the short wait in the place of the idle wait the module imported."""
    vars(app_module)["wait_for_idle"] = key_wait


def pytest_configure() -> None:
    shorten_key_wait(app)
