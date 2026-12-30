"""The criterion of U-0034: a punch pull whose stored token has expired and whose renewal the token
endpoint refuses. An answer that refuses with invalid_grant is told as a refused refresh, with the
token removed; an answer that names another error, and holds the word invalid_grant only in its
description, is told as a failed renewal with its cause, and the stored token is kept.

The real command runs in a subprocess with HOME and every path inside tmp_path over an invented
token and client file; the address of the tasks and the address of the renewal point at the
stand-in of `google_standin` on the loopback. No test reaches Google or opens a browser.
"""

import json
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import TOKEN, Google, machine, serving

from punchlist.store import Store
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

_PULL = ("pull",)
_REFUSED = (
    "The login is needed again: Google refused to renew it. Run punch login.\n"
    "Google refuses a renewal when:\n"
    "- the account revoked the access;\n"
    "- the token went unused for six months;\n"
    "- the consent screen is in the publishing status Testing, which ends a login after 7 days.\n"
)
_OTHER_ANSWER: dict[str, object] = {
    "error": "invalid_client",
    "error_description": "The client is not known; invalid_grant is named in this text only.",
}
_FAILED = f"The renewal of the login failed: HTTP 400: {json.dumps(_OTHER_ANSWER)}\n"


@dataclass
class _Run:
    """One run of punch pull: its result, the stand-in it reached and the folder of the machine."""

    result: subprocess.CompletedProcess[str]
    google: Google
    folder: Path

    def shown(self) -> tuple[str, int]:
        return self.result.stdout, self.result.returncode

    def paths(self) -> list[str]:
        return [path for _, path, _ in self.google.requests]

    def token_is_kept(self) -> bool:
        return (self.folder / "state" / "token.json").exists()


def _pull(google: Google, folder: Path) -> _Run:
    """Run the pull on a machine whose stored token has expired."""
    punch = machine(google, folder, Store())
    expired = token_to_text(Token("access-1", "refresh-1", 0.0))
    (folder / "state" / "token.json").write_text(expired)
    return _Run(punch(*_PULL), google, folder)


class TestARenewalRefusedWithInvalidGrant:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving({}, {}):
            google.refusing_renewal = True
            yield _pull(google, tmp_path)

    def test_it_says_the_login_is_needed_again_with_the_causes(self, ran: _Run) -> None:
        assert ran.shown() == (_REFUSED, 1)

    def test_nothing_is_read_after_the_renewal(self, ran: _Run) -> None:
        assert ran.paths() == [TOKEN]

    def test_the_stored_token_is_removed(self, ran: _Run) -> None:
        assert not ran.token_is_kept()


class TestARenewalFailedWithAnotherErrorNamedInItsDescription:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving({}, {}):
            google.refusing_renewal = True
            google.refusal_answer = _OTHER_ANSWER
            yield _pull(google, tmp_path)

    @pytest.mark.xfail(
        strict=True,
        raises=AssertionError,
        reason="the renewal reads the word invalid_grant in the text and tells a refused refresh",
    )
    def test_it_says_the_renewal_failed_with_its_cause(self, ran: _Run) -> None:
        assert ran.shown() == (_FAILED, 1)

    @pytest.mark.xfail(
        strict=True,
        raises=AssertionError,
        reason="the renewal reads the word invalid_grant in the text and removes the token",
    )
    def test_the_stored_token_is_kept(self, ran: _Run) -> None:
        assert ran.token_is_kept()

    def test_nothing_is_read_after_the_renewal(self, ran: _Run) -> None:
        assert ran.paths() == [TOKEN]
