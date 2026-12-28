"""The criterion of S-0036: the demo holds a step that presses dd, and dd on it deletes the task.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given.
"""

import pytest
from tour_first_run import first_run_tasks

pytestmark = pytest.mark.functional


def test_full_task_draws_the_step_that_presses_dd() -> None:
    # Start here, then Arrange and Full task with j, the focus to the tasks with l, then the step
    # that presses dd, the sixth row of Full task, selected with j five times.
    tasks = first_run_tasks(["j", "j", "l", "j", "j", "j", "j", "j"]).splitlines()
    assert "> [ ] Press dd: delete" in tasks
