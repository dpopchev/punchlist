"""The criterion of B-0020: a push whose write Google answers 500 with the JSON of a Google error
says the message of that error as its cause, in the one line of the command, and exits 1.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, whose write numbered 1 is answered 500
with the JSON of an error. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator

import pytest
from google_standin import machine, serving

from punchlist.store import Store, StoredList, pulled_store, with_retitled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_ERROR_JSON = '{"error": {"code": 500, "message": "Backend Error"}}'
_STOPPED = (
    "~ Alpha now (Errands)\n"
    "Push stopped: 0 changes sent, 1 not sent, the first of them ~ Alpha now (Errands): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)


def _changed_store() -> Store:
    """The pulled store of one task list, its one task retitled as the view retitles it."""
    pulled = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_ALPHA,)),)))
    return with_retitled_task(pulled, 0, 0, "Alpha now")


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[subprocess.CompletedProcess[str]]:
    """A push of the retitled task against a stand-in whose one write is answered 500 with the
    JSON of a Google error."""
    for google in serving(
        {"l1": "Errands"}, {"l1": (_ALPHA,)}, failing_write=1, failing_answer=_ERROR_JSON
    ):
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        yield punch("push")


def test_it_says_the_message_of_the_error_as_the_cause_in_one_line(
    pushed: subprocess.CompletedProcess[str],
) -> None:
    assert pushed.stdout == _STOPPED


def test_the_exit_status_is_one(pushed: subprocess.CompletedProcess[str]) -> None:
    assert pushed.returncode == 1
