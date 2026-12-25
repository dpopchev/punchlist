"""Tests for the reader of a path as text, the effect the store reads its file through."""

from pathlib import Path

import pytest

from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge


def test_the_reader_reads_the_text_of_the_file(tmp_path: Path) -> None:
    (tmp_path / "store.json").write_text("text", encoding="utf-8")
    assert read_text_file(tmp_path / "store.json") == "text"
