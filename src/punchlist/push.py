"""The push of punchlist -- the changes made on this machine since the last pull, held against
what Google lists now, shown as `punch status` shows them.

A push is refused, with nothing sent, while Google holds a change the last pull did not bring, as
git refuses a push that is no fast-forward. This version sends nothing yet: it reads Google, says
whether a push would be refused and prints the lines of the changes it would send.
"""

from pathlib import Path

from punchlist.client import ClientError, parse_client
from punchlist.console import Out
from punchlist.http_json import GetJson, HttpError, PostForm
from punchlist.overview import unread_store_line
from punchlist.pull import PageError, read_account
from punchlist.status import NO_CHANGE, status_lines
from punchlist.store import (
    Store,
    StoreError,
    load_store,
    local_changes,
    never_pulled,
    unpulled_change_count,
)
from punchlist.task import TaskError
from punchlist.task_list import TaskListError
from punchlist.text_file import ReadText
from punchlist.token import (
    REFUSAL_CAUSES,
    Now,
    RemoveToken,
    RenewalError,
    RenewalRefusedError,
    TokenError,
    WriteToken,
    token_from_text,
    valid_token,
)

NO_LOGIN = "No login is stored. Run punch login first."
NEVER_PULLED = (
    "Nothing pushed: no pull is recorded in this store to compare with. Run punch pull first."
)
NOT_SENT = "Nothing pushed: sending to Google is not built yet."


def push_refusal(store: Store, read: Store) -> str | None:
    """The one line that refuses the push, None when it may go on.

    The push is refused while Google, as `read` gives it, holds a change the last pull did not
    bring (`unpulled_change_count`); the line says how many and to pull first.
    """
    count = unpulled_change_count(store, read)
    if count == 0:
        return None
    changes = "1 change" if count == 1 else f"{count} changes"
    return f"Nothing pushed: Google holds {changes} not yet pulled. Run punch pull first."


def run(
    *,
    client_path: Path,
    token_path: Path,
    store_path: Path,
    api_url: str,
    read_text: ReadText,
    post_form: PostForm,
    get_json: GetJson,
    write_token: WriteToken,
    remove_token: RemoveToken,
    now: Now,
    out: Out,
    dry_run: bool = False,
) -> int:
    """Show what a push would send: return the exit status, 0 for a dry run that may go on.

    It reads the login, the client file and the store, in that order, and stops at the first that
    is missing or cannot be read with its one line and the status 1. A store that holds no pull
    gives the line `NEVER_PULLED` and the status 1, and one with no change the line of
    `punch status` and the status 0; neither reaches an address. Else the token is renewed when
    it has expired, as the pull renews it, and the task lists and tasks of Google are read; a
    read that fails gives one line and the status 1, and so does a Google that holds a change
    not yet pulled, the line of `push_refusal`. Else it prints the lines of `punch status`: the
    status is 0 for a dry run, and 1 after the line `NOT_SENT` for a push, since this version
    sends nothing. It is given no way to save the store and none to write to Google, so the
    store file and the account stay as they were; nothing of the token, the client secret or a
    task but the lines of the changes is given to `out`.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        out(NO_LOGIN)
        return 1
    try:
        client = parse_client(read_text(client_path))
    except FileNotFoundError, ClientError:
        out(
            f"The client file is missing or unusable: {client_path}. "
            "Run punch login to see how to make one."
        )
        return 1
    try:
        store = load_store(store_path, read_text=read_text)
    except StoreError as error:
        out(unread_store_line(error))
        return 1
    if never_pulled(store):
        out(NEVER_PULLED)
        return 1
    if not local_changes(store):
        out(NO_CHANGE)
        return 0
    try:
        token = valid_token(
            client,
            stored,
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
        return 1
    except RenewalError as error:
        out(f"The renewal of the login failed: {error}")
        return 1
    try:
        read = read_account(api_url=api_url, access_token=token.access_token, get_json=get_json)
    except HttpError as error:
        out(f"Nothing pushed: the task lists and tasks of Google could not be read: {error}.")
        return 1
    except (TaskListError, TaskError, PageError) as error:
        out(f"Nothing pushed: the answer of Google could not be read: {error}.")
        return 1
    refusal = push_refusal(store, read)
    if refusal is not None:
        out(refusal)
        return 1
    for line in status_lines(store):
        out(line)
    if dry_run:
        return 0
    out(NOT_SENT)
    return 1
