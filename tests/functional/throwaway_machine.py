"""A throwaway machine and a copy of the repository for the tests that run make over it.

A target that installs writes into the tool and bin folders of uv, and a bare punch writes a demo
store; so every run here gets an environment built from nothing: every folder a run could write
is inside one temporary folder, and no variable of the real environment is inherited but the PATH
and the two folders of uv that hold downloads (its cache and its pythons), which are only read.
The gate runs with the real environment of the developer, so none of this may rely on it.
"""

import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Machine:
    """A temporary machine: its folders, the environment that points every tool into them, and the
    copy of the repository that make runs in."""

    root: Path
    project: Path
    elsewhere: Path
    env: dict[str, str]

    @property
    def punch(self) -> Path:
        """Where `uv tool install` puts the punch command on this machine."""
        return self.root / "bin" / "punch"

    def run(
        self, command: Sequence[str], cwd: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Run a command in the copy (or in cwd) with the environment of this machine."""
        return subprocess.run(
            list(command),
            cwd=cwd or self.project,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def make(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        """Run make in the copy of the repository."""
        return self.run(["make", *arguments])

    def git(self, *arguments: str) -> str:
        """Run git in the copy and give its output; a failure stops the test."""
        done = self.run(["git", *arguments])
        done.check_returncode()
        return done.stdout.strip()

    def commit(self, message: str) -> None:
        """An empty commit on the copy."""
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def tag(self, name: str) -> None:
        """An annotated tag on the head of the copy."""
        self.git("tag", "-a", name, "-m", name)


def _copy_of_the_working_tree(destination: Path) -> None:
    """Copy every file git tracks or would track, as it is on disk, with no history."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    for name in filter(None, listed.stdout.split("\0")):
        source = REPOSITORY / name
        if source.is_file():
            (destination / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination / name)


def uv_downloads() -> dict[str, str]:
    """The cache and the python folder of uv as the environment of the process gives them."""
    cache = subprocess.run(["uv", "cache", "dir"], capture_output=True, text=True, check=True)
    pythons = subprocess.run(["uv", "python", "dir"], capture_output=True, text=True, check=True)
    return {"UV_CACHE_DIR": cache.stdout.strip(), "UV_PYTHON_INSTALL_DIR": pythons.stdout.strip()}


def machine_in(root: Path, path: str, downloads: Mapping[str, str]) -> Machine:
    """A machine whose folders are all inside root, with a one-commit git copy of the working
    tree and no tag; the environment is built from nothing but the PATH and the downloads of uv."""
    project = root / "project"
    elsewhere = root / "elsewhere"
    project.mkdir()
    elsewhere.mkdir()
    env = {
        "PATH": path,
        **downloads,
        "HOME": str(root),
        "XDG_CONFIG_HOME": str(root / "xdg"),
        "XDG_STATE_HOME": str(root / "xdgstate"),
        "XDG_DATA_HOME": str(root / "xdgdata"),
        "XDG_BIN_HOME": str(root / "bin"),
        "UV_TOOL_DIR": str(root / "tools"),
        "UV_TOOL_BIN_DIR": str(root / "bin"),
        "PUNCHLIST_TOKEN_PATH": str(root / "token.json"),
        "PUNCHLIST_CLIENT_PATH": str(root / "client.json"),
        "PUNCHLIST_STORE_PATH": str(root / "store.json"),
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }
    made = Machine(root, project, elsewhere, env)
    _copy_of_the_working_tree(project)
    made.git("init", "-q")
    made.git("add", "-A")
    made.commit("the working tree")
    return made
