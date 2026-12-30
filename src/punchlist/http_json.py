"""The requests of the login, the pull and the push -- a form posted, a JSON got, a JSON sent with
a method -- on the standard library."""

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from enum import StrEnum
from urllib.parse import urlencode

_TIMEOUT_SECONDS = 30.0


class WriteMethod(StrEnum):
    """The methods of a request that writes, each the word of HTTP: the POST that makes a task,
    the PATCH that changes one and the DELETE that deletes one."""

    POST = "POST"
    PATCH = "PATCH"
    DELETE = "DELETE"


# Posts a form and returns the JSON of the answer; raises HttpError.
PostForm = Callable[[str, Mapping[str, str]], dict[str, object]]
# Gets a URL with a bearer and returns the JSON of the answer; raises HttpError.
GetJson = Callable[[str, str], Mapping[str, object]]
# Sends a JSON body to a URL with a method and a bearer and returns the JSON of the answer, an
# empty object for an empty one; raises HttpError, whose text holds no bearer.
SendJson = Callable[[WriteMethod, str, str, Mapping[str, object]], Mapping[str, object]]


class HttpError(RuntimeError):
    """An answer outside 2xx, or none, or a 2xx body that is not JSON; it holds the status and
    the error text, no secret. Its text starts with the status only where Google sent one, so a
    request that reaches no server, or a 2xx body that is not JSON, gives its cause alone.
    `error_name` is the word the `error` key of a refused answer gives (invalid_grant), empty
    where the answer gives none."""

    def __init__(
        self, status: int, text: str, *, with_status: bool = True, error_name: str = ""
    ) -> None:
        shown = f"HTTP {status}: {text}" if text.strip() else f"HTTP {status}"
        super().__init__(shown if with_status else text)
        self.status = status
        self.error_name = error_name


def _object_of(body: bytes, status: int) -> dict[str, object]:
    """Parse the body of a 2xx answer as a JSON object, or raise HttpError with the cause alone."""
    try:
        parsed = json.loads(body)
    except ValueError:
        raise HttpError(status, "the answer is not JSON", with_status=False) from None
    if not isinstance(parsed, dict):
        raise HttpError(0, "the answer is not a JSON object", with_status=False)
    return parsed


def _cause_of(body: bytes) -> str:
    """The text a refused answer gives as its cause: the message of the Google error that its JSON
    holds, empty when that error has no message, and the text of the body otherwise."""
    text = body.decode("utf-8", "replace")
    try:
        parsed = json.loads(text)
    except ValueError:
        return text
    error = parsed.get("error") if isinstance(parsed, dict) else None
    if not isinstance(error, dict):
        return text
    message = error.get("message")
    return message if isinstance(message, str) else ""


def _error_name_of(body: bytes) -> str:
    """The word the `error` key of a refused answer gives; empty when the body is no JSON object
    or its `error` is no text."""
    try:
        parsed = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return ""
    name = parsed.get("error") if isinstance(parsed, dict) else None
    return name if isinstance(name, str) else ""


def _json_of(request: urllib.request.Request) -> dict[str, object]:
    """Send the request; return the JSON object of the answer or raise HttpError."""
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as answer:
            status = answer.status
            body = answer.read()
    except urllib.error.HTTPError as error:
        refused = error.read()
        raise HttpError(
            error.code, _cause_of(refused), error_name=_error_name_of(refused)
        ) from None
    except urllib.error.URLError as error:
        raise HttpError(0, str(error.reason), with_status=False) from None
    if not body.strip():
        return {}
    return _object_of(body, status)


def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
    """Post the fields as a form; return the JSON of the answer. Raises HttpError outside 2xx."""
    request = urllib.request.Request(
        url,
        data=urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    return _json_of(request)


def get_json(url: str, bearer: str) -> dict[str, object]:
    """Get the URL with the bearer as its Authorization; return the JSON of the answer.

    Raises HttpError outside 2xx.
    """
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {bearer}"})
    return _json_of(request)


def send_json(
    method: WriteMethod, url: str, bearer: str, body: Mapping[str, object]
) -> dict[str, object]:
    """Send the body as JSON to the URL with the method and the bearer as its Authorization;
    return the JSON of the answer, an empty object for an empty one.

    A None in the body is sent as null. A DELETE sends no body, whatever the body given, and no
    word that it is JSON, and its empty answer is an empty object. Raises HttpError outside 2xx,
    its status in `status` and its text the status and the text of the answer, never the bearer.
    """
    sends_body = method is not WriteMethod.DELETE
    headers = {"Authorization": f"Bearer {bearer}"}
    if sends_body:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if sends_body else None,
        headers=headers,
        method=method.value,
    )
    return _json_of(request)
