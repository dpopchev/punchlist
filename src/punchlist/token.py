"""The token of punchlist -- the credential Google issues, its text form, its private write and the
step of the stored login that the pull and the push share: its reading and its renewal."""

import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from punchlist.client import Client, ClientError, parse_client
from punchlist.console import Out
from punchlist.http_json import HttpError, PostForm
from punchlist.text_file import ReadText

NO_LOGIN = "No login is stored. Run punch login first."

REFUSAL_CAUSES = (
    "Google refuses a renewal when:",
    "- the account revoked the access;",
    "- the token went unused for six months;",
    "- the consent screen is in the publishing status Testing, which ends a login after 7 days.",
)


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


class RenewalError(RuntimeError):
    """The renewal of the access part failed; its message holds no token part and no secret."""


class RenewalRefusedError(RenewalError):
    """Google refused the renewal: the stored token is no longer good and was removed."""


def refresh_form(client: Client, refresh_token: str) -> dict[str, str]:
    """The fields of the refresh_token grant at the token endpoint."""
    return {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client.client_id,
        "client_secret": client.client_secret,
    }


# Writes the text of the token, privately, at a path.
WriteToken = Callable[[Path, str], None]
# Removes the stored token at a path; a missing file is accepted.
RemoveToken = Callable[[Path], None]
# The time now, in epoch seconds.
Now = Callable[[], float]


def _is_refusal(error: HttpError) -> bool:
    """True for the answer of Google that refuses a refresh: status 400 and the error it names is
    invalid_grant; a word of its text does not count."""
    return error.status == 400 and error.error_name == "invalid_grant"


def valid_token(
    client: Client,
    stored: Token,
    *,
    token_path: Path,
    post_form: PostForm,
    write_token: WriteToken,
    remove_token: RemoveToken,
    now: Now,
) -> Token:
    """The token with an access part that is not expired, renewed and stored when it was.

    A refusal (400, invalid_grant) removes the stored token and raises RenewalRefusedError;
    any other HttpError or TokenError raises RenewalError and keeps the file.
    """
    if not token_is_expired(stored, now()):
        return stored
    try:
        answer = post_form(client.token_uri, refresh_form(client, stored.refresh_token))
        renewed = refreshed_token(stored, answer, now())
    except HttpError as error:
        if not _is_refusal(error):
            raise RenewalError(str(error)) from error
        remove_token(token_path)
        raise RenewalRefusedError(str(error)) from error
    except TokenError as error:
        raise RenewalError(str(error)) from error
    write_token(token_path, token_to_text(renewed))
    return renewed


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


def token_is_stored(path: Path) -> bool:
    """Whether a file is at `path`; it is not read, so a token that cannot be used counts.

    A folder at `path`, a missing file and a path that cannot be searched all give False.
    """
    return path.is_file()


@dataclass(frozen=True)
class StoredLogin:
    """The stored token and the client file, both read; built by `read_stored_login`."""

    token: Token
    client: Client


def read_stored_login(
    *, token_path: Path, client_path: Path, read_text: ReadText, out: Out
) -> StoredLogin | None:
    """Read the stored token and the client file; None after its one line when either is unusable.

    Nothing is renewed and nothing is sent.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        out(NO_LOGIN)
        return None
    try:
        client = parse_client(read_text(client_path))
    except FileNotFoundError, ClientError:
        out(
            f"The client file is missing or unusable: {client_path}. "
            "Run punch login to see how to make one."
        )
        return None
    return StoredLogin(stored, client)


def renewed_token(
    login: StoredLogin,
    *,
    token_path: Path,
    post_form: PostForm,
    write_token: WriteToken,
    remove_token: RemoveToken,
    now: Now,
    out: Out,
) -> Token | None:
    """The token of the stored login, renewed and stored when expired (`valid_token`); None after
    the lines of a renewal refused or failed."""
    try:
        return valid_token(
            login.client,
            login.token,
            token_path=token_path,
            post_form=post_form,
            write_token=write_token,
            remove_token=remove_token,
            now=now,
        )
    except RenewalRefusedError:
        out("The login is needed again: Google refused to renew it. Run punch login.")
        for cause in REFUSAL_CAUSES:
            out(cause)
        return None
    except RenewalError as error:
        out(f"The renewal of the login failed: {error}")
        return None
