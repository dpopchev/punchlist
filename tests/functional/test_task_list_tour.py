"""The criterion of S-0040: the demo holds a step that adds and deletes task lists with o, O, dd.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given.
"""

import pytest
from tour_first_run import first_run_tasks

pytestmark = pytest.mark.functional


def test_arrange_draws_the_step_that_adds_and_deletes_a_task_list() -> None:
    # Start here, then Arrange with j, the focus to the tasks with l, then the step that adds and
    # deletes a task list, the fourth row of Arrange, selected with j three times.
    tasks = first_run_tasks(["j", "l", *["j"] * 3]).splitlines()
    assert "> [ ] o, O and dd: a list" in tasks
