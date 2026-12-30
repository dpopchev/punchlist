"""The criterion of U-0023: a push --dry-run and a pull with a stored token that has expired.

The real command runs in a subprocess with HOME and every path inside tmp_path over an invented
store, token and client file; the address of the tasks and the address of the renewal point at the
stand-in of `google_standin` on the loopback. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import (
    LISTS,
    RENEWED_ACCESS,
    TOKEN,
    Google,
    machine,
    serving,
    tasks_path,
)

from punchlist.store import Store, StoredList, with_retitled_task
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList
from punchlist.token import Token, token_from_text, token_to_text

pytestmark = pytest.mark.functional

_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_PULLED = Store(
    (StoredList(TaskList("l1", "Errands", ""), (_ALPHA,), based_tasks((_ALPHA,)), "Errands"),)
)
_CHANGED = with_retitled_task(_PULLED, 0, 0, "Alpha now")
_ACCOUNT = {"l1": "Errands"}
_TASKS = {"l1": (_ALPHA,)}
_DRY_RUN = ("push", "--dry-run")
_PULL = ("pull",)
_PRINTED = {
    _DRY_RUN: "~ Alpha now (Errands)\n",
    _PULL: "Nothing new at Google since the last pull; 1 change made on this machine is kept.\n",
}
_NO_LOGIN = "No login is stored. Run punch login first.\n"
_REFUSED = (
    "The login is needed again: Google refused to renew it. Run punch login.\n"
    "Google refuses a renewal when:\n"
    "- the account revoked the access;\n"
    "- the token went unused for six months;\n"
    "- the consent screen is in the publishing status Testing, which ends a login after 7 days.\n"
)


@dataclass
class _Run:
    """One run of punch: its result, the stand-in it reached and the folder of the machine."""

    result: subprocess.CompletedProcess[str]
    google: Google
    folder: Path

    def shown(self) -> tuple[str, int]:
        return self.result.stdout, self.result.returncode

    def paths(self) -> list[str]:
        return [path for _, path, _ in self.google.requests]


def _token_file(folder: Path) -> Path:
    return folder / "state" / "token.json"


def _punch(
    google: Google, folder: Path, command: tuple[str, ...], without: str | None = None
) -> _Run:
    """Run the command on a machine whose stored token has expired, one of its files removed."""
    punch = machine(google, folder, _CHANGED)
    _token_file(folder).write_text(token_to_text(Token("access-1", "refresh-1", 0.0)))
    if without is not None:
        (folder / without).unlink()
    return _Run(punch(*command), google, folder)


@pytest.fixture(params=[_DRY_RUN, _PULL], ids=["a dry run of the push", "a pull"])
def command(request: pytest.FixtureRequest) -> tuple[str, ...]:
    return request.param


class TestAnExpiredToken:
    @pytest.fixture
    def ran(self, command: tuple[str, ...], tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _punch(google, tmp_path, command)

    def test_it_prints_its_lines_and_exits_with_zero(
        self, ran: _Run, command: tuple[str, ...]
    ) -> None:
        assert ran.shown() == (_PRINTED[command], 0)

    def test_the_renewal_is_requested_once_and_before_the_reads(self, ran: _Run) -> None:
        assert ran.paths() == [TOKEN, LISTS, tasks_path("l1")]

    def test_the_renewed_token_is_stored(self, ran: _Run) -> None:
        text = _token_file(ran.folder).read_text()
        assert token_from_text(text).access_token == RENEWED_ACCESS


class TestARenewalGoogleRefuses:
    @pytest.fixture
    def ran(self, command: tuple[str, ...], tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            google.refusing_renewal = True
            yield _punch(google, tmp_path, command)

    def test_it_says_the_login_is_needed_again_with_the_causes(self, ran: _Run) -> None:
        assert ran.shown() == (_REFUSED, 1)

    def test_nothing_is_read_after_the_renewal(self, ran: _Run) -> None:
        assert ran.paths() == [TOKEN]

    def test_the_stored_token_is_removed(self, ran: _Run) -> None:
        assert not _token_file(ran.folder).exists()


class TestWithNoStoredToken:
    @pytest.fixture
    def ran(self, command: tuple[str, ...], tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _punch(google, tmp_path, command, without="state/token.json")

    def test_it_says_to_run_punch_login(self, ran: _Run) -> None:
        assert ran.shown() == (_NO_LOGIN, 1)

    def test_it_reaches_no_address(self, ran: _Run) -> None:
        assert ran.paths() == []


class TestWithNoClientFile:
    @pytest.fixture
    def ran(self, command: tuple[str, ...], tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _punch(google, tmp_path, command, without="config/client.json")

    def test_it_says_the_client_file_is_missing(self, ran: _Run) -> None:
        assert ran.shown() == (
            f"The client file is missing or unusable: {ran.folder}/config/client.json. "
            "Run punch login to see how to make one.\n",
            1,
        )

    def test_it_reaches_no_address(self, ran: _Run) -> None:
        assert ran.paths() == []
