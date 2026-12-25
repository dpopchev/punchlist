"""The criterion of S-0031: make release checks, builds the wheel and prints the release plan.

A temporary machine holds a copy of the repository under a tag and one commit. The record is
replaced by a fake command that prints a plan or refuses, and the checks by one fake check that
leaves a mark, so the run is quick and reaches nothing. The tag is the command of the developer: the
tests read the tags and the head of the copy before and after.
"""

from dataclasses import dataclass

import pytest
from throwaway_machine import Machine

pytestmark = [pytest.mark.functional, pytest.mark.slow]

_NOT_YET = pytest.mark.xfail(strict=True, reason="make release is not there")

_PLAN = "next v0.3.0 (minor: a story; tag with --yes, --minor, --patch)"
_ONE_FAKE_CHECK = "CHECKS := fake-check\n.PHONY: fake-check\nfake-check:\n\t@touch checked\n"


@dataclass(frozen=True)
class _Released:
    """What one make release left in the copy."""

    status: int
    said: str
    checked: bool
    wheels: str
    tags: str
    head_moved: bool


def _release(machine: Machine, fgraph_script: str) -> _Released:
    """Run make release over the copy, with the fake record command and the fake check."""
    fake = machine.root / "fgraph"
    fake.write_text(f"#!/usr/bin/env bash\n{fgraph_script}\n", encoding="utf-8")
    fake.chmod(0o755)
    (machine.project / "mk" / "zzfake.mk").write_text(_ONE_FAKE_CHECK, encoding="utf-8")
    machine.tag("v0.2.0")
    machine.commit("after the tag")
    head = machine.git("rev-parse", "HEAD")
    done = machine.make("release", f"FGRAPH={fake}")
    wheels = sorted(path.name for path in (machine.project / "build" / "dist").glob("*.whl"))
    return _Released(
        done.returncode,
        done.stdout + done.stderr,
        (machine.project / "checked").exists(),
        " ".join(wheels),
        machine.git("tag"),
        machine.git("rev-parse", "HEAD") != head,
    )


class TestReleaseWithAPlan:
    @pytest.fixture(scope="class")
    def released(self, machine: Machine) -> _Released:
        return _release(machine, f"echo '{_PLAN}'")

    @_NOT_YET
    def test_make_ends_with_status_0(self, released: _Released) -> None:
        assert released.status == 0

    @_NOT_YET
    def test_every_check_ran(self, released: _Released) -> None:
        assert released.checked is True

    @_NOT_YET
    def test_the_wheel_is_the_version_the_plan_names(self, released: _Released) -> None:
        assert released.wheels == "punchlist-0.3.0-py3-none-any.whl"

    @_NOT_YET
    def test_the_plan_is_printed(self, released: _Released) -> None:
        assert _PLAN in released.said

    @_NOT_YET
    def test_the_command_that_tags_is_printed(self, released: _Released) -> None:
        assert "release --yes --approved" in released.said

    def test_no_tag_is_made(self, released: _Released) -> None:
        assert released.tags == "v0.2.0"

    def test_no_commit_is_made(self, released: _Released) -> None:
        assert released.head_moved is False


class TestReleaseWithAPlanRefused:
    @pytest.fixture(scope="class")
    def released(self, machine: Machine) -> _Released:
        return _release(machine, "echo 'fgraph: error: nothing is completed' >&2; exit 2")

    def test_make_ends_with_a_failure(self, released: _Released) -> None:
        assert released.status != 0

    def test_no_wheel_is_built(self, released: _Released) -> None:
        assert released.wheels == ""

    @_NOT_YET
    def test_the_refusal_of_the_record_is_shown(self, released: _Released) -> None:
        assert "nothing is completed" in released.said
