"""The command line of punchlist -- the one entry point: parse, wire the real effects, dispatch."""

import argparse
import logging
import secrets
import sys
import time
import uuid
import webbrowser
from collections.abc import Callable, Sequence
from functools import partial
from importlib import metadata

from punchlist.account import disconnect_account
from punchlist.browser import open_in_browser
from punchlist.config import ConfigError, Settings, editor_command, get_settings
from punchlist.console import Out
from punchlist.editor import edit_in_editor, editor_refusal
from punchlist.http_json import get_json, post_form, send_json
from punchlist.login import run
from punchlist.loopback import open_loopback
from punchlist.overview import run as run_overview
from punchlist.pull import PullEffects, pull_in_view
from punchlist.pull import run as run_pull
from punchlist.push import PushEffects, push_in_view, push_question
from punchlist.push import run as run_push
from punchlist.reading import load_reading, reading_path, remove_reading_file, save_reading
from punchlist.side import Side
from punchlist.status import run as run_status
from punchlist.store import load_store, save_store, store_file_exists, write_store_text
from punchlist.text_file import read_text_file
from punchlist.token import remove_token, token_is_stored, write_token
from punchlist.view_app import show_view

# Gives the settings of the process; raises ConfigError for a setting that cannot be read.
LoadSettings = Callable[[], Settings]


def load_settings_or_exit(load: LoadSettings, out: Out) -> Settings:
    """Load the settings; for a setting that cannot be read, give its line to out and exit 1."""
    try:
        return load()
    except ConfigError as error:
        out(str(error))
        sys.exit(1)


def installed_version(read_version: Callable[[str], str]) -> str:
    """The line `punch --version` prints: the command and the version of the installed package.

    read_version gives the version of an installed distribution by its name; main() wires the
    reader of importlib.metadata, a test a fake.
    """
    return f"punch {read_version('punchlist')}"


def new_task_id() -> str:
    """The id of a task or a task list added on this machine: `local-` and a random uuid in hex.

    Google has no part in it, so the id is one it never gives, and the pull that follows replaces
    the task or task list by those it gives. It is the effect the view is given to name a new one.
    """
    return f"local-{uuid.uuid4().hex}"


def build_parser(open_browser: bool, version: str = "punch") -> argparse.ArgumentParser:
    """The parser of the command; --browser defaults to the setting, overriding it for one run.

    --version prints the line given and exits 0.
    """
    parser = argparse.ArgumentParser(prog="punch")
    parser.add_argument("--version", action="version", version=version)
    commands = parser.add_subparsers(dest="command")
    login = commands.add_parser("login", help="connect the account of Google to this machine")
    login.add_argument(
        "--browser",
        action="store_true",
        default=open_browser,
        help="open the consent link in the browser for this run",
    )
    commands.add_parser("logout", help="revoke the token at Google and remove it from this machine")
    pull = commands.add_parser(
        "pull", help="store the task lists and tasks of the account on this machine"
    )
    way = pull.add_mutually_exclusive_group()
    way.add_argument(
        "--force",
        action="store_true",
        help="replace the store by the account, dropping the changes made on this machine",
    )
    way.add_argument(
        "--mine",
        dest="side",
        action="store_const",
        const=Side.HERE,
        help="keep the version of this machine of every task and task list changed on both sides",
    )
    way.add_argument(
        "--theirs",
        dest="side",
        action="store_const",
        const=Side.GOOGLE,
        help="take the version of Google of every task and task list changed on both sides",
    )
    commands.add_parser(
        "status",
        help="list the changes made on this machine since the last pull, one line each",
    )
    push = commands.add_parser(
        "push", help="send the changes made on this machine since the last pull to Google"
    )
    push.add_argument(
        "--dry-run",
        action="store_true",
        help="read Google and print the changes a push would send, and send nothing",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Console entry point: configure logging, wire the real effects, exit with the status.

    `punch` opens the view of the store and saves it when the user moves a task list or a task,
    marks a task done or open again, the selection staying on its row or going with the task as
    the setting after_done says, adds a task, naming it by `new_task_id`, gives a task or a task
    list another title, gives a task its notes, in the editor the variable EDITOR names, or a due
    date, makes a task a subtask or a top-level task again with > and <, deletes a task with its
    subtasks, adds a task list, naming it by `new_task_id` too, or deletes one with its tasks, and
    takes the last change of the run back with u; with no store file it first writes the demo, a
    tour of the view, and opens the view on it. With g then l the view pulls as `punch pull` does
    with no option, its end said in one line and nothing printed. With g then p it lists what `punch
    status` prints and asks, and after y it pushes as `punch push` does, its end said the same way.
    While what a pull kept of Google beside the store holds a conflict, it says how many wait and
    shows them with c, one at a time, each settled with m, which keeps the version of this machine,
    or t, which takes that of Google; with the last one settled the other changes of Google are
    stored from there too.
    `punch login` runs the login; `punch logout`
    disconnects the account; `punch pull` stores the task lists and tasks of the account, the task
    lists in the order the store holds, and replaces the demo by them; it keeps each change made on
    this machine since the last pull, a task added, a task list added or deleted included, and takes
    the changes of Google for the rest, says in one line that Google holds nothing new where it
    stores nothing, and stores nothing, with the status 1, where a task or a task list was changed
    both here and at Google, each shown with the version of this machine and that of Google before
    the line that counts them; what Google lists is then kept in a file beside the store, for the
    view, until a pull that leaves no conflict or a push that sends drops it.
    `--mine` keeps the version of this machine of each of them and
    `--theirs` takes that of Google, the other changes merged and the status 0, and `--force`
    replaces the store by the account; no two of the three go together. A store never pulled that
    holds a task list added, or the demo with a task or a task list added, changed or deleted, is
    refused before any request, unless `--force` is given. `punch
    status` prints one line for each of those changes, marked + for an added task or task list, ~
    for a changed one and - for a deleted one, or one line that says there is none or no pull to
    compare with, and exits 0; it reads the store alone, writes nothing and sends nothing. `punch
    push --dry-run` reads the task lists and tasks of Google and, while Google holds what the last
    pull stored, prints the lines of `punch status` and exits 0, writing no file but a renewed
    token and sending no change; while Google holds a change not yet pulled, with no login stored
    and for a store that holds no pull it prints one line and exits 1. `punch push` does the same
    and then sends each change made here, of a task or of a task list, saving the store after
    each, and says how many it sent, with the status 0; a move Google refuses and the deletion of
    the default task list are refused in one line before anything is sent, and a push that stops
    midway says in one line what was sent and what was not, each with the status 1. `punch
    --version` prints the version of the installed package. Any other argument is a usage error
    (exit 2).
    """
    out = partial(print, flush=True)
    settings = load_settings_or_exit(get_settings, out)
    version = installed_version(metadata.version)
    args = build_parser(settings.open_browser, version).parse_args(argv)
    command = args.command
    logging.addLevelName(logging.WARNING, "WARN")
    logging.basicConfig(level=settings.log_level, format="[%(levelname)s] %(message)s")
    keep_reading = partial(
        save_reading,
        reading_path(settings.store_path),
        write_text=write_store_text,
        remove_file=remove_reading_file,
    )
    pull_effects: PullEffects = {
        "client_path": settings.client_path,
        "token_path": settings.token_path,
        "store_path": settings.store_path,
        "api_url": settings.tasks_api_url,
        "read_text": read_text_file,
        "post_form": post_form,
        "get_json": get_json,
        "write_token": write_token,
        "remove_token": remove_token,
        "write_text": write_store_text,
        "now": time.time,
        "keep_reading": keep_reading,
    }
    save = partial(save_store, settings.store_path, write_text=write_store_text)
    push_effects: PushEffects = {
        "client_path": settings.client_path,
        "token_path": settings.token_path,
        "store_path": settings.store_path,
        "api_url": settings.tasks_api_url,
        "read_text": read_text_file,
        "post_form": post_form,
        "get_json": get_json,
        "send_json": send_json,
        "write_token": write_token,
        "remove_token": remove_token,
        "save": save,
        "now": time.time,
        "keep_reading": keep_reading,
    }
    if command == "pull":
        sys.exit(run_pull(out=out, force=args.force, side=args.side, **pull_effects))
    if command == "push":
        sys.exit(run_push(out=out, dry_run=args.dry_run, **push_effects))
    if command == "status":
        sys.exit(
            run_status(
                lambda: load_store(settings.store_path, read_text=read_text_file),
                out=out,
            )
        )
    if command == "logout":
        sys.exit(
            disconnect_account(
                token_path=settings.token_path,
                read_text=read_text_file,
                post_form=post_form,
                remove_token=remove_token,
                out=out,
            )
        )
    if command is None:
        sys.exit(
            run_overview(
                lambda: load_store(settings.store_path, read_text=read_text_file),
                store_exists=partial(store_file_exists, settings.store_path),
                save=save,
                token_is_stored=partial(token_is_stored, settings.token_path),
                show=partial(
                    show_view,
                    save=save,
                    new_id=new_task_id,
                    edit_notes=partial(edit_in_editor, editor_command()),
                    refusal_of_editor=partial(editor_refusal, editor_command()),
                    after_done=settings.after_done,
                    show_completed=settings.show_completed,
                    open_link=open_in_browser,
                    pull=partial(pull_in_view, **pull_effects),
                    ask_push=partial(
                        push_question,
                        client_path=settings.client_path,
                        token_path=settings.token_path,
                        read_text=read_text_file,
                    ),
                    push=partial(push_in_view, **push_effects),
                    load_reading=partial(
                        load_reading,
                        reading_path(settings.store_path),
                        read_text=read_text_file,
                    ),
                ),
                out=out,
            )
        )
    status = run(
        client_path=settings.client_path,
        token_path=settings.token_path,
        read_text=read_text_file,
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
        out=out,
    )
    sys.exit(status)
