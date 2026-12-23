"""The criterion of S-0001: running gtasks warns that the login is not implemented yet."""

import pytest

from gtasks.login import run

pytestmark = pytest.mark.functional


def test_run_warns_that_login_is_not_implemented_yet() -> None:
    warnings: list[str] = []
    run(warnings.append)
    assert warnings == ["not implemented yet: login"]
