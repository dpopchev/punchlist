"""The fixtures of the functional tests that run make over a throwaway machine."""

import os

import pytest
from throwaway_machine import Machine, machine_in, uv_downloads


@pytest.fixture(scope="session")
def downloads() -> dict[str, str]:
    """The cache and the python folder of uv as the real environment gives them.

    Session scope: it is set up before any fixture or test that changes the environment.
    """
    return uv_downloads()


@pytest.fixture(scope="session")
def real_path() -> str:
    """The PATH of the real environment, read before any test changes it."""
    return os.environ["PATH"]


@pytest.fixture(scope="class")
def machine(
    tmp_path_factory: pytest.TempPathFactory, real_path: str, downloads: dict[str, str]
) -> Machine:
    """A machine with its own folders and a one-commit git copy of the working tree, no tag."""
    return machine_in(tmp_path_factory.mktemp("machine"), real_path, downloads)
