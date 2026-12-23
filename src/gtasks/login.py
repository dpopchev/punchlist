"""The login of gtasks -- for now a stub that warns that it is not implemented yet."""

import logging
from collections.abc import Callable

from gtasks.config import get_settings


def run(warn: Callable[[str], object]) -> None:
    """Warn that the login is not implemented yet, through the injected `warn`."""
    warn("not implemented yet: login")


def main() -> None:
    """Console entry point: configure logging from the settings and run the stub."""
    logging.addLevelName(logging.WARNING, "WARN")
    logging.basicConfig(level=get_settings().log_level, format="[%(levelname)s] %(message)s")
    run(logging.getLogger("gtasks").warning)
