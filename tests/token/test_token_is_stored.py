"""Whether a token is stored: a file at the path, read for nothing -- edge tests on tmp_path."""

import os
from pathlib import Path

import pytest

from punchlist.token import token_is_stored

pytestmark = pytest.mark.edge


def test_a_file_at_the_path_is_a_token_stored(tmp_path: Path) -> None:
    path = tmp_path / "token.json"
    path.write_text("invented text, not read", encoding="utf-8")
    assert token_is_stored(path)


def test_no_file_at_the_path_is_no_token_stored(tmp_path: Path) -> None:
    assert not token_is_stored(tmp_path / "token.json")


def test_a_folder_at_the_path_is_no_token_stored(tmp_path: Path) -> None:
    (tmp_path / "token.json").mkdir()
    assert not token_is_stored(tmp_path / "token.json")


@pytest.mark.skipif(os.geteuid() == 0, reason="root may search any folder")
def test_a_folder_above_the_path_that_may_not_be_searched_is_no_token_stored(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "closed"
    folder.mkdir()
    (folder / "token.json").write_text("invented", encoding="utf-8")
    folder.chmod(0o000)
    try:
        assert not token_is_stored(folder / "token.json")
    finally:
        folder.chmod(0o700)
