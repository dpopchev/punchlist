"""The measure of the time the view takes to answer a key: its store, its keys, its numbers, the
folders of the view and one short run of the real view in a pseudo terminal.

No test here holds a time of the view."""

from pathlib import Path

import pytest

import key_times
from punchlist.task import TaskStatus

# The helper is an adapter against local resources: a pseudo terminal, a process and a folder.
pytestmark = pytest.mark.edge


class TestThePercentile:
    def test_the_median_of_a_hundred_is_the_fiftieth(self) -> None:
        assert key_times.percentile(range(100, 0, -1), 50) == 50

    def test_the_99th_of_two_hundred_has_two_above_it(self) -> None:
        assert key_times.percentile(range(1, 201), 99) == 198


def test_the_line_gives_the_times_in_milliseconds() -> None:
    assert key_times.summary_line([0.001, 0.002, 0.003]) == (
        "3 keys: median 2 ms, 95th 3 ms, 99th 3 ms"
    )


class TestTheKeysPressed:
    def test_there_are_as_many_as_asked_for(self) -> None:
        assert len(key_times.pressed_keys(200)) == 200

    def test_no_turn_goes_past_the_first_row(self) -> None:
        assert key_times.pressed_keys(200) == ("j" * 50 + "k" * 50) * 2


class TestTheInventedStore:
    def test_it_holds_the_tasks_asked_for(self) -> None:
        assert key_times.invented_store(20, 100).task_count == 2000

    def test_a_third_of_the_tasks_are_completed(self) -> None:
        tasks = key_times.invented_store(1, 99).lists[0].tasks
        assert sum(task.status is TaskStatus.COMPLETED for task in tasks) == 33


class TestTheEnvironmentOfTheView:
    @pytest.mark.parametrize(
        "name",
        [
            "HOME",
            "XDG_CACHE_HOME",
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "XDG_STATE_HOME",
            "PUNCHLIST_CLIENT_PATH",
            "PUNCHLIST_STORE_PATH",
            "PUNCHLIST_TOKEN_PATH",
        ],
    )
    def test_each_folder_and_file_is_inside_the_folder_of_the_run(
        self, name: str, tmp_path: Path
    ) -> None:
        assert Path(key_times.view_environment(tmp_path)[name]).is_relative_to(tmp_path)

    def test_nothing_of_the_caller_is_passed_on(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_CONFIG_FILE", "/nowhere/config.toml")
        assert "PUNCHLIST_CONFIG_FILE" not in key_times.view_environment(tmp_path)


class TestOneShortRunOfTheView:
    @pytest.fixture
    def times(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[float]:
        """The run, started from a folder whose local/config.toml the view would refuse."""
        caller = tmp_path / "caller"
        (caller / "local").mkdir(parents=True)
        (caller / "local" / "config.toml").write_text("this is no TOML", encoding="utf-8")
        monkeypatch.chdir(caller)
        folder = tmp_path / "run"
        folder.mkdir()
        store = key_times.invented_store(2, 60)
        return key_times.answer_times(folder, store, "jjk", columns=110, rows=40)

    def test_each_key_is_timed(self, times: list[float]) -> None:
        assert len(times) == 3
