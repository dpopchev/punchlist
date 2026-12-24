"""The reader of a path as text -- the one effect through which the commands read their files."""

from collections.abc import Callable
from pathlib import Path

# Reads a path as text; raises FileNotFoundError when no file is there.
ReadText = Callable[[Path], str]


def read_text_file(path: Path) -> str:
    """Read the file at a path as text; raises FileNotFoundError naming the path when absent."""
    return path.read_text(encoding="utf-8")
