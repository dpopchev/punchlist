"""The criterion of S-0002: the first run of gtasks connects an account through the browser.

Every effect of `run` is a fake: no test reaches Google, opens a browser or binds a port.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from gtasks.login import run

pytestmark = pytest.mark.functional

_CLIENT_PATH = Path("/fake/config/client.json")
_TOKEN_PATH = Path("/fake/state/token.json")


@dataclass
class _Effects:
    """The fakes of one run and what they recorded."""

    client_text: str | None = None
    lines: list[str] = field(default_factory=list)
    opened_urls: list[str] = field(default_factory=list)
    loopbacks_opened: list[bool] = field(default_factory=list)
    posts: list[tuple[str, Mapping[str, str]]] = field(default_factory=list)
    written: list[tuple[Path, str]] = field(default_factory=list)

    def read_text(self, path: Path) -> str:
        if self.client_text is None:
            raise FileNotFoundError(path)
        return self.client_text

    def open_loopback(self) -> tuple[int, Callable[[float], dict[str, str]]]:
        self.loopbacks_opened.append(True)
        return 5000, lambda timeout: {}

    def post_form(self, url: str, data: Mapping[str, str]) -> dict[str, object]:
        self.posts.append((url, data))
        return {}

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        return {}

    def write_token(self, path: Path, text: str) -> None:
        self.written.append((path, text))

    def run(self) -> int:
        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            read_text=self.read_text,
            open_loopback=self.open_loopback,
            open_browser=lambda url: self.opened_urls.append(url),
            post_form=self.post_form,
            get_json=self.get_json,
            write_token=self.write_token,
            now=lambda: 1000.0,
            rand=lambda size: "x" * 43,
            out=self.lines.append,
        )


class TestWithNoClientFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(client_text=None)

    def test_the_steps_to_make_one_are_given(self, effects: _Effects) -> None:
        effects.run()
        assert any("console.cloud.google.com" in line for line in effects.lines)

    def test_the_steps_name_where_to_put_the_file(self, effects: _Effects) -> None:
        effects.run()
        assert any(str(_CLIENT_PATH) in line for line in effects.lines)

    def test_no_loopback_is_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.loopbacks_opened == []

    def test_the_browser_is_not_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.opened_urls == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.run() == 1


class TestWithABrokenClientFile:
    @pytest.fixture
    def effects(self) -> _Effects:
        return _Effects(client_text="{not json")

    def test_the_browser_is_not_opened(self, effects: _Effects) -> None:
        effects.run()
        assert effects.opened_urls == []

    def test_the_status_is_1(self, effects: _Effects) -> None:
        assert effects.run() == 1
