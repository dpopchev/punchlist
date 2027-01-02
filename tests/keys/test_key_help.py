"""The list of the keys of the view as plain data, and the lines the panel shows."""

import pytest
from textual.binding import Binding
from textual.keys import key_to_character

from punchlist.keys import KeyGroup, key_help, key_help_lines
from punchlist.view_app import ConflictsScreen, ViewApp

pytestmark = pytest.mark.model

_KEY_COLUMN = 10
_WIDTH = 72
_AFTER_G = frozenset({"gx", "gy", "gl", "gp"})


def _named_key(key: str) -> str:
    """A key of a binding as a user names it: a character, Enter, or a letter after Ctrl+."""
    if key == "enter":
        return "Enter"
    if key.startswith("ctrl+"):
        return "Ctrl+" + key.removeprefix("ctrl+")
    return key_to_character(key) or key


def _bound(of: type[ViewApp | ConflictsScreen] = ViewApp) -> set[str]:
    """The keys of the bindings of the app, or of the panel given, as a user names them."""
    return {_named_key(binding.key) for binding in of.BINDINGS if isinstance(binding, Binding)}


def _named(group: KeyGroup | None = None) -> set[str]:
    """The keys the rows name, a sequence of letters such as dd or those of `_AFTER_G` standing for
    its first letter too."""
    names = {key for row in key_help() if group is None or row.group is group for key in row.keys}
    return names | {name[0] for name in names if len(set(name)) == 1 or name in _AFTER_G}


class TestEveryKeyHasARow:
    def test_every_binding_of_the_app_has_a_row(self) -> None:
        assert sorted(_bound() - _named()) == []

    def test_no_row_of_the_view_names_a_key_the_app_and_the_panel_of_the_conflicts_lack(
        self,
    ) -> None:
        shown = _named() - _named(KeyGroup.PANEL) - {"dd"} - _AFTER_G
        assert sorted(shown - _bound() - _bound(ConflictsScreen)) == []

    def test_every_key_that_settles_a_conflict_has_a_row_of_the_conflicts(self) -> None:
        settling = {"m", "t", "u"}
        assert settling & _named(KeyGroup.CONFLICTS) & _bound(ConflictsScreen) == settling


class TestTheRows:
    def test_each_row_says_what_its_keys_do(self) -> None:
        assert [row for row in key_help() if not row.does.strip()] == []

    def test_each_row_names_a_key(self) -> None:
        assert [row for row in key_help() if not row.keys] == []

    def test_dd_is_one_key_of_the_tasks(self) -> None:
        keys = [row.keys for row in key_help() if row.group is KeyGroup.TASKS]
        assert ("dd",) in keys

    @pytest.mark.parametrize("group", [KeyGroup.TASKS, KeyGroup.DETAIL])
    def test_gy_is_one_key_of_the_tasks_and_of_the_detail(self, group: KeyGroup) -> None:
        assert ("gy",) in [row.keys for row in key_help() if row.group is group]

    def test_gl_and_gp_are_the_keys_of_google(self) -> None:
        keys = [row.keys for row in key_help() if row.group is KeyGroup.GOOGLE]
        assert keys == [("gl",), ("gp",)]

    def test_dd_is_one_key_of_the_task_lists(self) -> None:
        keys = [row.keys for row in key_help() if row.group is KeyGroup.TASK_LISTS]
        assert ("dd",) in keys

    def test_the_keys_that_close_the_panel_are_one_row(self) -> None:
        keys = [row.keys for row in key_help() if row.group is KeyGroup.PANEL]
        assert ("?", "Esc", "q") in keys

    def test_the_keys_that_scroll_the_panel_are_one_row(self) -> None:
        keys = [row.keys for row in key_help() if row.group is KeyGroup.PANEL]
        assert ("j", "k") in keys


class TestTheLines:
    def test_the_groups_stand_in_order_each_under_its_name(self) -> None:
        names = [line for line in key_help_lines() if line and not line.startswith(" ")]
        assert names == [group.value for group in KeyGroup]

    def test_a_row_is_its_keys_in_ten_cells_then_what_it_does(self) -> None:
        wanted = ["  " + " ".join(row.keys).ljust(_KEY_COLUMN) + row.does for row in key_help()[:1]]
        assert key_help_lines()[1:2] == wanted

    def test_a_blank_line_stands_between_groups(self) -> None:
        assert key_help_lines().count("") == len(KeyGroup) - 1

    def test_no_line_is_longer_than_the_width_a_panel_in_eighty_columns_holds(self) -> None:
        assert [line for line in key_help_lines() if len(line) > _WIDTH] == []

    def test_every_row_has_its_line(self) -> None:
        rows = [line for line in key_help_lines() if line.startswith("  ")]
        assert len(rows) == len(key_help())
