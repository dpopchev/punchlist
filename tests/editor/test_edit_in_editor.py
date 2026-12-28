"""The editor of the notes against real programs of the test's own, on files under tmp_path.

Each editor is a small shell script the test writes: one that saves fixed text, one that keeps
what it was given, one that ends with the status 1; no editor of the machine is ever started.
"""

import re
import stat
from pathlib import Path

import pytest

from punchlist.editor import NO_EDITOR_LINE, EditorError, edit_in_editor, no_editor

pytestmark = pytest.mark.edge


def _script(tmp_path: Path, name: str, body: str) -> Path:
    """An executable shell script in tmp_path holding the body."""
    path = tmp_path / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _given(tmp_path: Path) -> str | None:
    """The text the saving editor was given, None when no editor ran."""
    given = tmp_path / "given"
    return given.read_text(encoding="utf-8") if given.exists() else None


def _folder(tmp_path: Path) -> Path:
    """The folder the notes go through, made empty."""
    folder = tmp_path / "staged"
    folder.mkdir()
    return folder


def _saving(tmp_path: Path) -> Path:
    """An editor that copies the file it is given aside, then saves fixed text into it."""
    return _script(
        tmp_path, "saving", f'cp "$1" "{tmp_path}/given"\nprintf "Saved notes\\nline two\\n" > "$1"'
    )


class TestAnEditorThatSaves:
    def test_what_it_saves_is_given_back(self, tmp_path: Path) -> None:
        saved = edit_in_editor(str(_saving(tmp_path)), "Old", folder=_folder(tmp_path))
        assert saved == "Saved notes\nline two"

    def test_it_is_given_the_notes_ending_in_a_newline(self, tmp_path: Path) -> None:
        edit_in_editor(str(_saving(tmp_path)), "Old\nnotes", folder=_folder(tmp_path))
        assert _given(tmp_path) == "Old\nnotes\n"

    def test_empty_notes_are_given_as_an_empty_file(self, tmp_path: Path) -> None:
        edit_in_editor(str(_saving(tmp_path)), "", folder=_folder(tmp_path))
        assert _given(tmp_path) == ""

    def test_the_file_is_removed_after(self, tmp_path: Path) -> None:
        folder = _folder(tmp_path)
        edit_in_editor(str(_saving(tmp_path)), "Old", folder=folder)
        assert list(folder.iterdir()) == []

    def test_the_file_is_private(self, tmp_path: Path) -> None:
        editor = _script(tmp_path, "mode", f'stat -c %a "$1" > "{tmp_path}/mode"')
        edit_in_editor(str(editor), "Old", folder=_folder(tmp_path))
        mode = tmp_path / "mode"
        assert (mode.read_text(encoding="utf-8").strip() if mode.exists() else None) == "600"


class TestNotesSavedAsTheyWere:
    @pytest.mark.parametrize("notes", ["Old", "Old\nnotes", "", "ends in a newline\n"])
    def test_an_editor_that_saves_the_file_as_it_is_gives_the_notes_back(
        self, tmp_path: Path, notes: str
    ) -> None:
        keeping = _script(tmp_path, "keeping", 'test -f "$1"')
        assert edit_in_editor(str(keeping), notes, folder=_folder(tmp_path)) == notes


class TestAnEditorWithArguments:
    def test_its_arguments_come_before_the_file(self, tmp_path: Path) -> None:
        editor = _script(tmp_path, "arguments", 'printf "%s|%s" "$1" "$2" > "$3"')
        command = f"{editor} --wait 'two words'"
        assert edit_in_editor(command, "Old", folder=_folder(tmp_path)) == "--wait|two words"


class TestNoEditorSet:
    @pytest.mark.parametrize("command", ["", "   "])
    def test_it_is_said_in_one_line(self, tmp_path: Path, command: str) -> None:
        with pytest.raises(EditorError, match=f"^{re.escape(NO_EDITOR_LINE)}$"):
            edit_in_editor(command, "Old", folder=_folder(tmp_path))

    def test_no_file_is_made(self, tmp_path: Path) -> None:
        folder = _folder(tmp_path)
        with pytest.raises(EditorError):
            edit_in_editor("", "Old", folder=folder)
        assert list(folder.iterdir()) == []


class TestAnEditorThatCannotBeStarted:
    def test_it_is_said_naming_the_editor_by_its_file_name(self, tmp_path: Path) -> None:
        missing = tmp_path / "no-such-editor"
        with pytest.raises(EditorError, match=r"^The editor no-such-editor could not be started: "):
            edit_in_editor(str(missing), "Old", folder=_folder(tmp_path))

    def test_the_line_fits_under_the_columns_of_80_whatever_the_folder(
        self, tmp_path: Path
    ) -> None:
        missing = tmp_path / ("folder-" * 20) / "no-such-editor"
        with pytest.raises(EditorError) as raised:
            edit_in_editor(str(missing), "Old", folder=_folder(tmp_path))
        assert len(str(raised.value)) <= 78

    def test_the_line_of_a_long_name_fits_under_the_columns_of_80(self, tmp_path: Path) -> None:
        with pytest.raises(EditorError) as raised:
            edit_in_editor(
                str(tmp_path / "nonexistent-editor-s0027"), "Old", folder=_folder(tmp_path)
            )
        assert len(str(raised.value)) <= 78

    def test_a_file_that_may_not_be_run_is_said(self, tmp_path: Path) -> None:
        plain = tmp_path / "plain"
        plain.write_text("not a program\n", encoding="utf-8")
        with pytest.raises(EditorError, match="could not be started"):
            edit_in_editor(str(plain), "Old", folder=_folder(tmp_path))

    def test_the_file_is_removed_after(self, tmp_path: Path) -> None:
        folder = _folder(tmp_path)
        with pytest.raises(EditorError):
            edit_in_editor(str(tmp_path / "no-such-editor"), "Old", folder=folder)
        assert list(folder.iterdir()) == []

    def test_an_unclosed_quote_is_said(self, tmp_path: Path) -> None:
        with pytest.raises(EditorError, match=r"^The variable EDITOR cannot be split"):
            edit_in_editor("vi 'unclosed", "Old", folder=_folder(tmp_path))

    def test_the_line_of_an_unclosed_quote_fits_under_the_columns_of_80(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(EditorError) as raised:
            edit_in_editor(f"{'x' * 100} 'unclosed", "Old", folder=_folder(tmp_path))
        assert len(str(raised.value)) <= 78


class TestAnEditorThatEndsWithAnError:
    def test_it_is_said_with_its_status(self, tmp_path: Path) -> None:
        failing = _script(tmp_path, "failing", 'printf "half" > "$1"\nexit 1')
        with pytest.raises(EditorError, match=r"^The editor ended with the status 1: "):
            edit_in_editor(str(failing), "Old", folder=_folder(tmp_path))

    def test_the_file_is_removed_after(self, tmp_path: Path) -> None:
        failing = _script(tmp_path, "failing", "exit 3")
        folder = _folder(tmp_path)
        with pytest.raises(EditorError):
            edit_in_editor(str(failing), "Old", folder=folder)
        assert list(folder.iterdir()) == []

    def test_an_editor_that_removes_the_file_is_said(self, tmp_path: Path) -> None:
        removing = _script(tmp_path, "removing", 'rm "$1"')
        with pytest.raises(EditorError, match="cannot be read"):
            edit_in_editor(str(removing), "Old", folder=_folder(tmp_path))

    def test_notes_saved_in_no_utf_8_are_said_in_a_line_under_the_columns_of_80(
        self, tmp_path: Path
    ) -> None:
        latin = _script(tmp_path, "latin", "printf '\\377\\376' > \"$1\"")
        with pytest.raises(EditorError) as raised:
            edit_in_editor(str(latin), "Old", folder=_folder(tmp_path))
        assert len(str(raised.value)) <= 78

    def test_the_line_of_a_file_removed_fits_under_the_columns_of_80(self, tmp_path: Path) -> None:
        removing = _script(tmp_path, "removing", 'rm "$1"')
        folder = tmp_path / ("folder-" * 20)
        folder.mkdir()
        with pytest.raises(EditorError) as raised:
            edit_in_editor(str(removing), "Old", folder=folder)
        assert len(str(raised.value)) <= 78


class TestTheNotesAreNeverLogged:
    def test_no_record_is_written(self, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
        caplog.set_level("DEBUG")
        edit_in_editor(str(_saving(tmp_path)), "Secret notes", folder=_folder(tmp_path))
        assert caplog.records == []


class TestNoEditorGiven:
    def test_it_says_that_no_editor_is_set(self) -> None:
        with pytest.raises(EditorError, match=f"^{re.escape(NO_EDITOR_LINE)}$"):
            no_editor("Old")
