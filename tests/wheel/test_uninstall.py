"""make uninstall of the wheel layer, run over a fake uv that lists a long tool list.

The recipe asks the tool list of uv whether the package is installed. A fake uv, named by the
variable UV of the make command line, stands in for uv: the tool folders of the machine are never
read or written, and the fake records the uninstall it is asked for.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

REPOSITORY = Path(__file__).resolve().parents[2]
# About 140 KB of listing: more than a pipe holds, so a writer is still writing when grep ends.
LONG_LISTING_LINES = 20000
OTHER_TOOLS = "- other-tool\n" * LONG_LISTING_LINES


@dataclass(frozen=True)
class _Uninstall:
    """What one make uninstall printed and which uninstalls the fake uv was asked for."""

    status: int
    said: str
    uninstalls: str


def _uninstall_over(root: Path, listing: str) -> _Uninstall:
    """Run make uninstall with the fake uv of the folder root, over the tool list listing."""
    listed = root / "listed.txt"
    listed.write_text(listing)
    recorded = root / "uninstalls.txt"
    fake = root / "uv"
    fake.write_text(
        "#!/bin/bash\n"
        f'if [ "$1 $2" = "tool list" ]; then cat "{listed}"; exit 0; fi\n'
        f'if [ "$1 $2" = "tool uninstall" ]; then echo "$3" >> "{recorded}"; exit 0; fi\n'
        "exit 2\n"
    )
    fake.chmod(0o755)
    done = subprocess.run(
        ["make", "uninstall", f"UV={fake}"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=False,
    )
    uninstalls = recorded.read_text() if recorded.exists() else ""
    return _Uninstall(done.returncode, done.stdout + done.stderr, uninstalls)


@pytest.fixture(scope="module")
def nothing_listed(tmp_path_factory: pytest.TempPathFactory) -> _Uninstall:
    """make uninstall where the long tool list holds no punchlist tool."""
    return _uninstall_over(tmp_path_factory.mktemp("nothing"), "punchlist-not-here\n" + OTHER_TOOLS)


def test_a_long_list_without_punch_ends_with_status_0(nothing_listed: _Uninstall) -> None:
    assert nothing_listed.status == 0


def test_a_long_list_without_punch_says_it_is_not_installed(nothing_listed: _Uninstall) -> None:
    assert "not installed" in nothing_listed.said


@pytest.fixture(scope="module")
def punch_listed(tmp_path_factory: pytest.TempPathFactory) -> _Uninstall:
    """make uninstall where the long tool list holds the punchlist tool first."""
    return _uninstall_over(tmp_path_factory.mktemp("listed"), "punchlist v0.2.0\n" + OTHER_TOOLS)


def test_a_long_list_with_punch_removes_the_tool(punch_listed: _Uninstall) -> None:
    assert punch_listed.uninstalls == "punchlist\n"
