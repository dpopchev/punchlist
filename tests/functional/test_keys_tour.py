"""The criterion of S-0042: the demo holds a step that names ? and the panel of the keys it opens.

The first run of punch is run with no store file, through the overview with a fake per effect, and
ViewApp is driven by the test driver of Textual in a terminal of 80 by 24: the keys are pressed and
the tasks the view draws are read; never main(). The data is the demo the run writes, and the fake
save keeps what it is given.
"""

import pytest
from tour_first_run import first_run_tasks

pytestmark = pytest.mark.functional


def test_start_here_draws_the_step_that_names_the_keys_panel() -> None:
    # Start here, then the focus to the tasks with l, then the step that names ?, the sixth row of
    # Start here, selected with j five times.
    tasks = first_run_tasks(["l", *["j"] * 5]).splitlines()
    assert "> [ ] Press ?: the keys" in tasks
