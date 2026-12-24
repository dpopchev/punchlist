"""The client of punchlist -- the Google Desktop app client file, parsed, and its setup steps."""

import json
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


def setup_steps(path: Path) -> list[str]:
    """The numbered steps to make the client file, ending with where to put it."""
    return [
        "1. Open https://console.cloud.google.com and create a project (or pick one).",
        "2. Enable the Google Tasks API for that project.",
        "3. Set up the OAuth consent screen and add your Google account as a test user.",
        "4. Create an OAuth client ID of the type Desktop app.",
        "5. Download its JSON.",
        f"6. Save the file at {path}",
    ]
