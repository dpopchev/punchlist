"""The criterion of S-0031: make install puts the punch command of the built wheel on a machine.

Each scenario copies the repository into a temporary machine whose every folder is temporary,
tags or commits in the copy, runs make there and runs the installed command from a folder outside
the copy. Nothing reaches the folders of the user: the environment of a run is built from nothing
(throwaway_machine.py), whatever the environment of the gate is. Each scenario builds a wheel and
installs it, some seconds each, so the tests are slow.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from throwaway_machine import Machine, machine_in

pytestmark = [pytest.mark.functional, pytest.mark.slow]

_NOT_YET = pytest.mark.xfail(strict=True, reason="make install and make uninstall are not there")


@dataclass(frozen=True)
class _Installed:
    """What one make install left on the machine."""

    status: int
    version: str
    tools: str


@dataclass(frozen=True)
class _Twice:
    """What two installs left, with a commit between them."""

    first: _Installed
    second: _Installed


@dataclass(frozen=True)
class _Removed:
    """What two uninstalls left."""

    first_status: int
    second_status: int
    second_said: str
    command_left: bool


def _install(machine: Machine) -> _Installed:
    """Run make install, then the installed command from a folder outside the copy."""
    done = machine.make("install")
    ran = (
        machine.run([str(machine.punch), "--version"], cwd=machine.elsewhere)
        if machine.punch.exists()
        else None
    )
    tools = sorted(path.name for path in (machine.root / "tools").glob("*"))
    return _Installed(done.returncode, ran.stdout.strip() if ran else "", " ".join(tools))


class TestInstallOnACommitWithATag:
    @pytest.fixture(scope="class")
    def installed(self, machine: Machine) -> _Installed:
        machine.tag("v0.2.0")
        return _install(machine)

    @_NOT_YET
    def test_make_ends_with_status_0(self, installed: _Installed) -> None:
        assert installed.status == 0

    @_NOT_YET
    def test_the_tool_folder_of_the_machine_holds_the_tool(self, installed: _Installed) -> None:
        assert installed.tools == "punchlist"

    @_NOT_YET
    def test_the_version_is_the_tag(self, installed: _Installed) -> None:
        assert installed.version == "punch 0.2.0"


class TestInstallOnACommitWithNoTag:
    @pytest.fixture(scope="class")
    def installed(self, machine: Machine) -> _Installed:
        return _install(machine)

    @_NOT_YET
    def test_the_version_tells_itself_apart_by_a_dev_number_and_the_commit(
        self, installed: _Installed
    ) -> None:
        assert re.fullmatch(r"punch 0\.1\.dev\d+\+g[0-9a-f]+", installed.version)


class TestInstallAgainOnACommitAfterTheTag:
    @pytest.fixture(scope="class")
    def twice(self, machine: Machine) -> _Twice:
        machine.tag("v0.2.0")
        first = _install(machine)
        machine.commit("after the tag")
        return _Twice(first, _install(machine))

    @_NOT_YET
    def test_the_first_install_is_the_tag(self, twice: _Twice) -> None:
        assert twice.first.version == "punch 0.2.0"

    @_NOT_YET
    def test_the_second_ends_with_status_0(self, twice: _Twice) -> None:
        assert twice.second.status == 0

    @_NOT_YET
    def test_the_second_replaces_the_command_by_the_wheel_of_the_checkout(
        self, twice: _Twice
    ) -> None:
        assert re.fullmatch(r"punch 0\.2\.1\.dev1\+g[0-9a-f]+", twice.second.version)

    @_NOT_YET
    def test_the_tool_is_installed_once(self, twice: _Twice) -> None:
        assert twice.second.tools == "punchlist"


class TestUninstall:
    @pytest.fixture(scope="class")
    def removed(self, machine: Machine) -> _Removed:
        machine.make("install")
        first = machine.make("uninstall")
        second = machine.make("uninstall")
        said = second.stdout + second.stderr
        return _Removed(first.returncode, second.returncode, said, machine.punch.exists())

    @_NOT_YET
    def test_it_ends_with_status_0(self, removed: _Removed) -> None:
        assert removed.first_status == 0

    def test_the_command_is_gone(self, removed: _Removed) -> None:
        assert removed.command_left is False

    @_NOT_YET
    def test_with_nothing_installed_it_ends_with_status_0(self, removed: _Removed) -> None:
        assert removed.second_status == 0

    @_NOT_YET
    def test_with_nothing_installed_it_says_so(self, removed: _Removed) -> None:
        assert "not installed" in removed.second_said


class TestAnInheritedEnvironmentNamingTheFoldersOfAUser:
    """The gate runs with the real home and tool folders in its environment: none is reached."""

    @pytest.fixture
    def decoys(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        real_path: str,
        downloads: dict[str, str],
    ) -> tuple[Path, Path]:
        """Make an install on a machine built while the environment names two decoy folders."""
        tools = tmp_path / "decoy-tools"
        bin_folder = tmp_path / "decoy-bin"
        tools.mkdir()
        bin_folder.mkdir()
        for name, value in {
            "HOME": str(tmp_path / "decoy-home"),
            "XDG_BIN_HOME": str(bin_folder),
            "UV_TOOL_DIR": str(tools),
            "UV_TOOL_BIN_DIR": str(bin_folder),
        }.items():
            monkeypatch.setenv(name, value)
        (tmp_path / "machine").mkdir()
        machine = machine_in(tmp_path / "machine", real_path, downloads)
        machine.make("install")
        return tools, bin_folder

    def test_the_decoy_tool_folder_stays_empty(self, decoys: tuple[Path, Path]) -> None:
        assert list(decoys[0].iterdir()) == []

    def test_the_decoy_bin_folder_stays_empty(self, decoys: tuple[Path, Path]) -> None:
        assert list(decoys[1].iterdir()) == []

    def test_the_decoy_home_is_never_made(self, decoys: tuple[Path, Path]) -> None:
        assert not (decoys[0].parent / "decoy-home").exists()
