"""The token of gtasks -- the credential Google issues, its text form and its private write."""

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class TokenError(ValueError):
    """An answer of the token endpoint, or a stored text, does not hold a token."""


@dataclass(frozen=True)
class Token:
    """The access part, the refresh part and the time the access part expires (epoch seconds)."""

    access_token: str
    refresh_token: str
    expires_at: float


def token_from_response(body: Mapping[str, object], now: float) -> Token:
    """Build the token from the answer of the token endpoint, expiring at `now` + `expires_in`.

    Raises TokenError when the answer holds no access part, no refresh part or no lifetime.
    """
    access = body.get("access_token")
    refresh = body.get("refresh_token")
    lifetime = body.get("expires_in")
    if not isinstance(access, str) or not access:
        raise TokenError("the answer holds no access token")
    if not isinstance(refresh, str) or not refresh:
        raise TokenError("the answer holds no refresh token")
    if isinstance(lifetime, bool) or not isinstance(lifetime, int | float):
        raise TokenError("the answer holds no lifetime for the access token")
    return Token(access, refresh, now + lifetime)


def token_is_expired(token: Token, now: float) -> bool:
    """True once `now` reaches the expiry of the access part, with no margin."""
    return now >= token.expires_at


def refreshed_token(token: Token, body: Mapping[str, object], now: float) -> Token:
    """The token with the new access part and expiry of a refresh answer.

    Keeps the stored refresh part unless the answer carries one. Raises TokenError when the
    answer holds no access part or no lifetime.
    """
    access = body.get("access_token")
    lifetime = body.get("expires_in")
    refresh = body.get("refresh_token")
    if not isinstance(access, str) or not access:
        raise TokenError("the answer holds no access token")
    if isinstance(lifetime, bool) or not isinstance(lifetime, int | float):
        raise TokenError("the answer holds no lifetime for the access token")
    new_refresh = refresh if isinstance(refresh, str) and refresh else token.refresh_token
    return Token(access, new_refresh, now + lifetime)


def remove_token(path: Path) -> None:
    """Remove the file at `path`; a missing file is accepted."""
    path.unlink(missing_ok=True)


def token_to_text(token: Token) -> str:
    """The JSON text of the token."""
    return json.dumps(
        {
            "access_token": token.access_token,
            "refresh_token": token.refresh_token,
            "expires_at": token.expires_at,
        }
    )


def token_from_text(text: str) -> Token:
    """Read a token from its JSON text; raises TokenError on text that holds no token."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise TokenError("the stored token is not JSON") from error
    if not isinstance(raw, dict):
        raise TokenError("the stored token is not an object")
    access = raw.get("access_token")
    refresh = raw.get("refresh_token")
    expires = raw.get("expires_at")
    if not isinstance(access, str) or not isinstance(refresh, str):
        raise TokenError("the stored token lacks its access or refresh part")
    if isinstance(expires, bool) or not isinstance(expires, int | float):
        raise TokenError("the stored token lacks its expiry")
    return Token(access, refresh, float(expires))


def write_token(path: Path, text: str) -> None:
    """Write the text at `path` with the mode 0600 from its creation, replacing any file there.

    The text goes to a sibling file created private, then replaces `path`, so the token is
    never readable by others, not even for an instant.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_name(path.name + ".tmp")
    staged.unlink(missing_ok=True)
    fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(text)
    staged.replace(path)
