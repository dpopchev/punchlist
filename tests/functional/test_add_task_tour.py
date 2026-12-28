"""The criterion of S-0034: the demo holds a step that names o and O, and o adds a task there.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given.
"""

import pytest
from tour_first_run import first_run_tasks

pytestmark = pytest.mark.functional


def test_full_task_draws_the_step_that_names_the_keys_for_adding_a_task() -> None:
    # Start here, then Arrange and Full task with j, the focus to the tasks with l, then the step
    # that names o and O, the fourth row of Full task, selected with j three times.
    tasks = first_run_tasks(["j", "j", "l", "j", "j", "j"]).splitlines()
    assert "> [ ] o and O: add a task" in tasks
