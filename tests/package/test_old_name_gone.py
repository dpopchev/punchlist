"""No file of the package, the project file, the Makefile layers or the docs names gtasks."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.edge  # reads the tracked files of the project


def _files() -> list[Path]:
    """The package files, the project files, the Makefile and its layers, the docs."""
    package = ROOT / "src" / "punchlist"
    return [
        *sorted(package.glob("*.py")),
        package / "config.toml",
        *sorted((ROOT / "mk").glob("*.mk")),
        ROOT / "Makefile",
        ROOT / "pyproject.toml",
        ROOT / "README.md",
        ROOT / ".env.example",
    ]


def test_no_file_names_the_old_name() -> None:
    named = [
        str(path.relative_to(ROOT))
        for path in _files()
        if "gtasks" in path.read_text(encoding="utf-8").lower()
    ]
    assert named == []
