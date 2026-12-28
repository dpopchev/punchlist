"""The criterion of S-0032: the demo holds a step that names x, and pressing x on it marks it done.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given.
"""

import pytest
from tour_first_run import first_run_tasks

pytestmark = pytest.mark.functional


def test_pressing_x_on_the_step_that_names_x_marks_it_done() -> None:
    # Start here, then Arrange and Full task with j, the focus to the tasks with l, then the step
    # that names x, the third row of Full task, selected with j and j.
    tasks = first_run_tasks(["j", "j", "l", "j", "j", "x"]).splitlines()
    assert "  [x] Press x: mark done" in tasks
