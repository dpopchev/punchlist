"""The login of gtasks -- connects an account to Google Tasks through the browser."""

import argparse
import base64
import hashlib
import logging
import secrets
import sys
import time
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from gtasks.account import disconnect_account
from gtasks.client import Client, ClientError, parse_client, setup_steps
from gtasks.config import get_settings
from gtasks.http_json import HttpError, get_json, post_form
from gtasks.loopback import LoopbackTimeout, Wait, open_loopback
from gtasks.task_list import list_titles
from gtasks.token import (
    Token,
    TokenError,
    refreshed_token,
    remove_token,
    token_from_response,
    token_from_text,
    token_is_expired,
    token_to_text,
    write_token,
)

SCOPE = "https://www.googleapis.com/auth/tasks"
_LISTS_URL = "https://tasks.googleapis.com/tasks/v1/users/@me/lists"
_REFUSAL_CAUSES = (
    "Google refuses a renewal when:",
    "- the account revoked the access;",
    "- the token went unused for six months;",
    "- the consent screen is in the publishing status Testing, which ends a login after 7 days.",
)


class LoginError(RuntimeError):
    """The login cannot go on; its message is safe to show, it holds no secret."""


@dataclass(frozen=True)
class Pkce:
    """A PKCE verifier and its S256 challenge."""

    verifier: str
    challenge: str


# Returns random URL-safe text from a count of bytes of randomness.
Rand = Callable[[int], str]


def pkce_pair(rand: Rand) -> Pkce:
    """The verifier from `rand` and its challenge: SHA-256 in base64url, no padding."""
    verifier = rand(32)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return Pkce(verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii"))


def consent_url(client: Client, redirect_uri: str, challenge: str, state: str) -> str:
    """The URL of the consent page: a code with PKCE, offline access, a consent at every login."""
    query = urlencode(
        {
            "client_id": client.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": SCOPE,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    return f"{client.auth_uri}?{query}"


def exchange_form(client: Client, code: str, verifier: str, redirect_uri: str) -> dict[str, str]:
    """The fields of the authorization_code exchange at the token endpoint."""
    return {
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
        "client_id": client.client_id,
        "client_secret": client.client_secret,
    }


def refresh_form(client: Client, refresh_token: str) -> dict[str, str]:
    """The fields of the refresh_token grant at the token endpoint."""
    return {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client.client_id,
        "client_secret": client.client_secret,
    }


def parse_callback(query: Mapping[str, str], state: str) -> str:
    """The code of the redirect, once its state matches the one sent.

    Raises LoginError when the state differs, when the query holds an error or no code. The
    state is checked first, so no code of a foreign redirect is ever used.
    """
    if not secrets.compare_digest(query.get("state", "").encode(), state.encode()):
        raise LoginError("the redirect carries another state than the login sent")
    if "error" in query:
        raise LoginError(f"the account refused the consent: {query['error']}")
    code = query.get("code")
    if not code:
        raise LoginError("the redirect carries no code")
    return code


# Each effect of the run, as the run takes it.
# Reads a path as text; raises FileNotFoundError when no file is there.
ReadText = Callable[[Path], str]
# Binds the loopback port; returns the port and the wait for the redirect (LoopbackTimeout).
OpenLoopback = Callable[[], tuple[int, Wait]]
# Opens a URL in the browser; its answer is not used.
OpenBrowser = Callable[[str], object]
# Posts a form and returns the JSON of the answer; raises HttpError.
PostForm = Callable[[str, Mapping[str, str]], dict[str, object]]
# Gets a URL with a bearer and returns the JSON of the answer; raises HttpError.
GetJson = Callable[[str, str], dict[str, object]]
# Writes the text of the token, privately, at a path.
WriteToken = Callable[[Path, str], None]
# Removes the stored token at a path; a missing file is accepted.
RemoveToken = Callable[[Path], None]
# The time now, in epoch seconds.
Now = Callable[[], float]
# Gives one line to the console.
Out = Callable[[str], object]


def run(
    *,
    client_path: Path,
    token_path: Path,
    read_text: ReadText,
    open_loopback: OpenLoopback,
    opens_browser: bool,
    wait_seconds: float,
    open_browser: OpenBrowser,
    post_form: PostForm,
    get_json: GetJson,
    write_token: WriteToken,
    remove_token: RemoveToken,
    now: Now,
    rand: Rand,
    out: Out,
) -> int:
    """Connect the account: return the exit status, 0 when connected, 1 otherwise.

    With no usable client file at `client_path` it gives the steps to make one to `out` and
    opens neither the loopback nor the browser. With a stored token it lists the task lists
    with it, renewing it first when expired, and starts no login; a refusal of the renewal
    removes the stored token. With no stored token it logs in, and opens the browser at the
    consent link only when `opens_browser` is true.
    """
    try:
        client = parse_client(read_text(client_path))
    except FileNotFoundError, ClientError:
        for line in setup_steps(client_path):
            out(line)
        return 1
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        stored = None
    if stored is not None:
        return _use_stored(
            client,
            stored,
            token_path=token_path,
            post_form=post_form,
            get_json=get_json,
            write_token=write_token,
            remove_token=remove_token,
            now=now,
            out=out,
        )
    try:
        token = _connect(
            client,
            token_path=token_path,
            open_loopback=open_loopback,
            opens_browser=opens_browser,
            wait_seconds=wait_seconds,
            open_browser=open_browser,
            post_form=post_form,
            write_token=write_token,
            now=now,
            rand=rand,
            out=out,
        )
    except (LoginError, LoopbackTimeout, HttpError, TokenError) as error:
        out(f"The login failed: {error}")
        return 1
    return _print_lists(token, get_json=get_json, out=out, connected=True)


def _is_refusal(error: HttpError) -> bool:
    """True for the answer of Google that refuses a refresh: status 400 with invalid_grant."""
    return error.status == 400 and "invalid_grant" in str(error)


def _use_stored(
    client: Client,
    stored: Token,
    *,
    token_path: Path,
    post_form: PostForm,
    get_json: GetJson,
    write_token: WriteToken,
    remove_token: RemoveToken,
    now: Now,
    out: Out,
) -> int:
    """List the task lists with the stored token, renewed first when expired; the status.

    A refusal removes the stored token; any other failure keeps it. Nothing of the token, the
    client secret or the form is given to `out`.
    """
    token = stored
    if token_is_expired(stored, now()):
        try:
            answer = post_form(client.token_uri, refresh_form(client, stored.refresh_token))
            token = refreshed_token(stored, answer, now())
        except HttpError as error:
            if not _is_refusal(error):
                out(f"The renewal of the login failed: {error}")
                return 1
            remove_token(token_path)
            out(
                "The login is needed again: Google refused to renew it. "
                "Run gtasks again to log in."
            )
            for cause in _REFUSAL_CAUSES:
                out(cause)
            return 1
        except TokenError as error:
            out(f"The renewal of the login failed: {error}")
            return 1
        write_token(token_path, token_to_text(token))

    return _print_lists(token, get_json=get_json, out=out, connected=False)


def _print_lists(token: Token, *, get_json: GetJson, out: Out, connected: bool) -> int:
    """Give the titles of the task lists to `out` with the token; the status.

    A failed read gives its reason and returns 1; after a login (`connected`) the account is
    named as connected and the token as stored before that reason.
    """

    def get_page(page_token: str | None) -> Mapping[str, object]:
        suffix = "" if page_token is None else "?" + urlencode({"pageToken": page_token})
        return get_json(_LISTS_URL + suffix, token.access_token)

    try:
        titles = list_titles(get_page)
    except HttpError as error:
        if connected:
            out("The account is connected and the token is stored.")
        out(f"The task lists could not be read: {error}")
        return 1
    for title in titles:
        out(title)
    return 0


def _connect(
    client: Client,
    *,
    token_path: Path,
    open_loopback: OpenLoopback,
    opens_browser: bool,
    wait_seconds: float,
    open_browser: OpenBrowser,
    post_form: PostForm,
    write_token: WriteToken,
    now: Now,
    rand: Rand,
    out: Out,
) -> Token:
    """Take the consent of the account, store the token and return it; no listing is read.

    Raises LoginError, LoopbackTimeout, HttpError or TokenError; no token is stored then. The
    code, the verifier and the token are never given to `out`.
    """
    state = rand(16)
    pkce = pkce_pair(rand)
    port, wait = open_loopback()
    redirect_uri = f"http://127.0.0.1:{port}"
    url = consent_url(client, redirect_uri, pkce.challenge, state)
    out("Open this URL in a browser to log in:")
    out(url)
    if opens_browser:
        open_browser(url)
    code = parse_callback(wait(wait_seconds), state)
    answer = post_form(client.token_uri, exchange_form(client, code, pkce.verifier, redirect_uri))
    token = token_from_response(answer, now())
    write_token(token_path, token_to_text(token))
    return token


def read_client_text(path: Path) -> str:
    """Read the client file as text; raises FileNotFoundError naming the path when it is absent."""
    return path.read_text(encoding="utf-8")


def read_token_text(path: Path) -> str:
    """Read the token file as text; raises FileNotFoundError naming the path when it is absent."""
    return path.read_text(encoding="utf-8")


def build_parser(open_browser: bool) -> argparse.ArgumentParser:
    """The parser of the command; --browser defaults to the setting, overriding it for one run."""
    parser = argparse.ArgumentParser(prog="gtasks")
    parser.add_argument(
        "--browser",
        action="store_true",
        default=open_browser,
        help="open the consent link in the browser for this run",
    )
    parser.add_subparsers(dest="command").add_parser(
        "logout", help="revoke the token at Google and remove it from this machine"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Console entry point: configure logging, wire the real effects, exit with the status.

    `gtasks` runs the login; `gtasks logout` disconnects the account. Any other argument is a
    usage error (exit 2).
    """
    settings = get_settings()
    args = build_parser(settings.open_browser).parse_args(argv)
    command = args.command
    logging.addLevelName(logging.WARNING, "WARN")
    logging.basicConfig(level=settings.log_level, format="[%(levelname)s] %(message)s")
    if command == "logout":
        sys.exit(
            disconnect_account(
                token_path=settings.token_path,
                read_text=read_token_text,
                post_form=post_form,
                remove_token=remove_token,
                out=print,
            )
        )
    status = run(
        client_path=settings.client_path,
        token_path=settings.token_path,
        read_text=read_client_text,
        open_loopback=open_loopback,
        opens_browser=args.browser,
        wait_seconds=settings.login_wait_seconds,
        open_browser=webbrowser.open,
        post_form=post_form,
        get_json=get_json,
        write_token=write_token,
        remove_token=remove_token,
        now=time.time,
        rand=secrets.token_urlsafe,
        out=print,
    )
    sys.exit(status)
