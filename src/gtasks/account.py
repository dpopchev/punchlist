"""The account of gtasks -- disconnecting it: the token revoked at Google, then removed here."""

from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.parse import urlencode

from gtasks.http_json import HttpError
from gtasks.token import TokenError, token_from_text

_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_ALREADY_INVALID = "invalid_token"  # the error text Google answers for a token it holds invalid

# Reads a path as text; raises FileNotFoundError when no file is there.
ReadText = Callable[[Path], str]
# Posts a form and returns the JSON of the answer; raises HttpError.
PostForm = Callable[[str, Mapping[str, str]], dict[str, object]]
# Removes the stored token at a path; a missing file is accepted.
RemoveToken = Callable[[Path], None]
# Gives one line to the console.
Out = Callable[[str], object]


def _is_already_invalid(error: HttpError) -> bool:
    """True for a 400 whose error text holds invalid_token: the token is already invalid."""
    return error.status == 400 and _ALREADY_INVALID in str(error)


def disconnect_account(
    *,
    token_path: Path,
    read_text: ReadText,
    post_form: PostForm,
    remove_token: RemoveToken,
    out: Out,
) -> int:
    """Disconnect the account: return the exit status, 0 when none is left connected.

    With no token file it posts nothing. With a file that holds no token it removes the file
    and posts nothing. With a token it asks Google to revoke it, then removes the file; a 400
    whose error text holds invalid_token (already invalid) counts as revoked, any other failure
    still removes the file and returns 1.
    Nothing of the token, nor a URL that carries it, is given to `out`.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError:
        out("No account is connected.")
        return 0
    except TokenError:
        remove_token(token_path)
        out("A broken token file was removed. No account is connected.")
        return 0
    url = f"{_REVOKE_URL}?{urlencode({'token': stored.refresh_token})}"
    try:
        post_form(url, {})
    except HttpError as error:
        remove_token(token_path)
        if _is_already_invalid(error):
            out("The account is disconnected.")
            return 0
        out("The access could not be revoked at Google.")
        out("Remove gtasks under the third-party access of the Google account to end it.")
        return 1
    remove_token(token_path)
    out("The account is disconnected.")
    return 0
