"""The editor of the notes is read from the variable EDITOR, and from nothing else."""

import pytest

from punchlist.config import editor_command

pytestmark = pytest.mark.edge


def test_the_variable_editor_is_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDITOR", "vi -n")
    assert editor_command() == "vi -n"


def test_no_variable_gives_no_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EDITOR", raising=False)
    assert editor_command() == ""


def test_the_variable_visual_is_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setenv("VISUAL", "vi")
    assert editor_command() == ""


def test_it_is_read_at_each_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDITOR", "first")
    editor_command()
    monkeypatch.setenv("EDITOR", "second")
    assert editor_command() == "second"


def test_the_docstring_does_not_say_it_is_read_at_each_call() -> None:
    assert "read at each call" not in (editor_command.__doc__ or "")
