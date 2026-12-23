"""The login of gtasks -- for now a stub that warns that it is not implemented yet."""

import base64
import hashlib
import logging
import secrets
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urlencode

from gtasks.client import Client
from gtasks.config import get_settings

SCOPE = "https://www.googleapis.com/auth/tasks"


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


def run(warn: Callable[[str], object]) -> None:
    """Warn that the login is not implemented yet, through the injected `warn`."""
    warn("not implemented yet: login")


def main() -> None:
    """Console entry point: configure logging from the settings and run the stub."""
    logging.addLevelName(logging.WARNING, "WARN")
    logging.basicConfig(level=get_settings().log_level, format="[%(levelname)s] %(message)s")
    run(logging.getLogger("gtasks").warning)
