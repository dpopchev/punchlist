"""The client of punchlist -- the Google Desktop app client file, parsed, and its setup steps."""

import json
import textwrap
from dataclasses import dataclass
from pathlib import Path


class ClientError(ValueError):
    """The text of a client file is no JSON, or lacks a key of a Desktop app client."""


@dataclass(frozen=True)
class Client:
    """What identifies punchlist to Google; built only by `parse_client`."""

    client_id: str
    client_secret: str
    auth_uri: str
    token_uri: str


def parse_client(text: str) -> Client:
    """Read the JSON of a Google Desktop app client, whose top key is `installed`.

    Raises ClientError on text that is no JSON, no `installed` object or a missing key.
    """
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise ClientError("the client file is not JSON") from error
    installed = raw.get("installed") if isinstance(raw, dict) else None
    if not isinstance(installed, dict):
        raise ClientError("the client file has no 'installed' object (a Desktop app client)")
    values: dict[str, str] = {}
    for key in ("client_id", "client_secret", "auth_uri", "token_uri"):
        value = installed.get(key)
        if not isinstance(value, str) or not value:
            raise ClientError(f"the client file lacks '{key}'")
        values[key] = value
    return Client(**values)


# The setup steps of punch login, as the developer wrote them; `{path}` is the client file.
SETUP_STEPS: tuple[str, ...] = (
    "1. Open https://console.cloud.google.com and create a project (or pick one). "
    "Example Project name: punchlist-tasks (No organization for personal Gmail).",
    "2. Enable the Google Tasks API for that project.",
    "3. Open Google Auth Platform -> Overview -> Get started: set App name to punchlist, "
    "User support email to your address, Audience to External, Contact Information to your "
    "address, then click Create (leave Publishing status as Testing so only approved accounts "
    "can sign in).",
    "4. Open Google Auth Platform -> Audience -> Test users -> + Add users, add your address, "
    "and click Save.",
    "5. Open Google Auth Platform -> Clients -> Create client, pick Application type: Desktop "
    "app, set Name to punchlist-desktop, and click Create.",
    "6. Download the JSON immediately (the full secret is only shown at creation) and save it "
    "at the path of the client file, {path}.",
)

# The two lines after the steps: what the Testing status means for the sign-in.
SETUP_CLOSING: tuple[str, ...] = (
    "While the publishing status is Testing, only the listed test users can sign in; Google "
    'answers any other account with "access denied".',
    "Google asks for the login again after seven days.",
)


def setup_steps(path: Path) -> list[str]:
    """The lines punch login prints to make the client file: the steps, a blank, the closing lines.

    Each text is wrapped to 100 characters, its continued lines indented by three spaces; a path
    is never broken.
    """
    steps = [line for text in SETUP_STEPS for line in _wrap(text.format(path=path), "   ")]
    closing = [line for text in SETUP_CLOSING for line in _wrap(text, "")]
    return [*steps, "", *closing]


def _wrap(text: str, indent: str) -> list[str]:
    """The lines of `text`, at most 100 characters wide; the continued ones start with `indent`."""
    return textwrap.wrap(
        text,
        width=100,
        subsequent_indent=indent,
        break_long_words=False,
        break_on_hyphens=False,
    )
