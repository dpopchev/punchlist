"""A stand-in for Google Tasks on the loopback, and a machine whose `punch` points at it, shared by
the functional tests of the push.

The stand-in holds the task lists and tasks of an invented account, answers a read with what it
holds, and records the method, the path, the query and the body of every request. A PATCH changes
the task it names, a null taking the key away, and answers it whole; a task marked completed with
no completed time gets the time `SET_AT_GOOGLE`, a task set open loses its hidden flag, and the
updated time becomes `SET_AT_GOOGLE`. A POST to the tasks of a task list makes a task of the id
`made-N`, N counted from 1 over the life of the stand-in, under the parent its query names and
right after the sibling its query names, with a position between that sibling's and the next one's,
and answers it whole. A DELETE deletes the task and its subtasks and answers no body, and a task it
holds none of is answered 404. The first task list it holds is the default one, answered to a read
of `@default`. A POST to the task lists makes an empty task list of the id `list-made-N`, N counted
from 1, with the title of its body, a PATCH of a task list gives it the title of its body, and a
DELETE of a task list deletes it with its tasks; each is answered with the task list, the DELETE
with no body, a task list it holds none of with 404 and the default task list with 400, which is
an assumption, since the reference does not say what Google answers. The write numbered
`failing_write`, counted from 1, is answered 500 and changes nothing. The read numbered
`failing_read`, counted from 1 over the reads, is answered 500 too. A POST to `/token` is the
renewal of the token: it is answered the access part `RENEWED_ACCESS`, or, while `refusing_renewal`
is set, 400 with the answer `refusal_answer`, which is invalid_grant unless a test gives another;
it is not counted as a write. No test reaches Google or opens a browser.
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from punchlist.store import Store, store_to_text
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.token import Token, token_to_text

SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"
TASKS = "/tasks/v1/lists"
LISTS = "/tasks/v1/users/@me/lists"
TOKEN = "/token"
RENEWED_ACCESS = "access-2"


@dataclass
class Google:
    """The stand-in's state: the task lists by id, the tasks of each, and every request as its
    method, its path and its body, None for a request with none, with its query beside it."""

    lists: dict[str, str]
    tasks: dict[str, list[dict[str, object]]]
    failing_write: int | None = None
    renumbering: bool = False
    failing_answer: str | None = "Backend Error"
    requests: list[tuple[str, str, object]] = field(default_factory=list)
    queries: list[dict[str, list[str]]] = field(default_factory=list)
    writes: int = 0
    made: int = 0
    made_lists: int = 0
    port: int = 0
    failing_read: int | None = None
    reads: int = 0
    refusing_renewal: bool = False
    refusal_answer: dict[str, object] = field(default_factory=lambda: {"error": "invalid_grant"})

    def patches(self, since: int = 0) -> list[str]:
        """The paths of the PATCH requests from the request numbered `since`."""
        return [path for each, path, _ in self.requests[since:] if each == "PATCH"]

    def body_of(self, path: str, method: str = "PATCH") -> object:
        """The body of the last request of that method to that path, None when none was sent."""
        bodies = [body for each, at, body in self.requests if each == method and at == path]
        return bodies[-1] if bodies else None

    def query_of(self, index: int) -> dict[str, list[str]]:
        """The query of the request numbered `index`, counted from 0."""
        return self.queries[index]

    def writes_made(self) -> list[tuple[str, str, object]]:
        """The requests that write, in order."""
        return [request for request in self.requests if request[0] != "GET"]

    def titles_under(self, list_id: str, parent: str | None) -> list[str]:
        """The titles of the tasks of a task list under a parent, by position, as Google draws;
        none for a task list the stand-in does not hold."""
        under = [task for task in self.tasks.get(list_id, []) if task.get("parent") == parent]
        return [
            str(task["title"]) for task in sorted(under, key=lambda task: str(task["position"]))
        ]


def task_path(list_id: str, task_id: str) -> str:
    """The path of one task at the stand-in."""
    return f"{TASKS}/{list_id}/tasks/{task_id}"


def tasks_path(list_id: str) -> str:
    """The path of the tasks of one task list at the stand-in."""
    return f"{TASKS}/{list_id}/tasks"


def list_path(list_id: str) -> str:
    """The path of one task list of the user at the stand-in."""
    return f"{LISTS}/{list_id}"


def _page(google: Google, path: str) -> dict[str, object] | None:
    """The answer to a read of that path, None for a path the stand-in holds nothing at."""
    if path == LISTS:
        return {"items": [{"id": key, "title": title} for key, title in google.lists.items()]}
    if path == list_path("@default"):
        first = next(iter(google.lists), None)
        return None if first is None else {"id": first, "title": google.lists[first]}
    parts = path.split("/")
    if len(parts) == 6 and path.startswith(TASKS) and parts[5] == "tasks":
        return {"items": google.tasks.get(parts[4], [])}
    return None


def _patched(google: Google, path: str, body: dict[str, object]) -> dict[str, object] | None:
    """The task at that path changed by the body as the stand-in changes it, None for none."""
    parts = path.split("/")
    if len(parts) != 7 or not path.startswith(TASKS):
        return None
    task = next((t for t in google.tasks.get(parts[4], []) if t["id"] == parts[6]), None)
    if task is None:
        return None
    for key, value in body.items():
        if value is None:
            task.pop(key, None)
        else:
            task[key] = value
    if task.get("status") == "completed" and task.get("completed") is None:
        task["completed"] = SET_AT_GOOGLE
    if body.get("status") == "needsAction":
        task["hidden"] = False
    task["updated"] = SET_AT_GOOGLE
    return task


def _position_after(siblings: list[dict[str, object]], previous: str | None) -> str:
    """The position of a task made right after the sibling `previous`, None for the first place:
    the middle of the numbers of that sibling's position and the next one's, as wide as they, and
    one digit wider for as long as no number lies between them."""
    ordered = sorted(siblings, key=lambda task: str(task["position"]))
    ids = [task["id"] for task in ordered]
    width = len(str(ordered[0]["position"])) if ordered else 8
    low = "0" * width if previous is None else str(ordered[ids.index(previous)]["position"])
    place = 0 if previous is None else ids.index(previous) + 1
    high = str(ordered[place]["position"]) if place < len(ordered) else str(int(low) + 1000)
    for wider in range(width, width + 12):
        lower, upper = int(low.ljust(wider, "0")), int(high.ljust(wider, "0"))
        if upper - lower > 1:
            return str((lower + upper) // 2).zfill(wider)
    return low + "5"


def _moved(
    google: Google, path: str, query: dict[str, list[str]]
) -> tuple[int, dict[str, object] | None]:
    """The task at that path moved as its move method moves it, with the status of the answer:
    under the parent the query names, None for the top level, right after the sibling it names,
    None for the first place, and answered whole.

    Google answers 404 for a task or a parent or a sibling it holds none of, and 400 for a task
    that has a subtask, or a parent that has a parent, made a subtask, for a sibling under another
    parent, and for a task both completed and hidden that is nested or put after a sibling.
    """
    parts = path.split("/")
    if len(parts) != 8 or not path.startswith(TASKS) or parts[7] != "move":
        return 404, None
    held = google.tasks.get(parts[4], [])
    task = next((each for each in held if each["id"] == parts[6]), None)
    parent = query.get("parent", [None])[0]
    previous = query.get("previous", [None])[0]
    if task is None or any(
        name is not None and not any(each["id"] == name for each in held)
        for name in (parent, previous)
    ):
        return 404, None
    siblings = [each for each in held if each.get("parent") == parent and each is not task]
    above = next((each for each in held if each["id"] == parent), None)
    nesting = parent is not None and (
        any(each.get("parent") == task["id"] for each in held)
        or (above is not None and above.get("parent") is not None)
    )
    frozen = task.get("status") == "completed" and task.get("hidden") is True
    stray = previous is not None and not any(each["id"] == previous for each in siblings)
    if nesting or stray or (frozen and (parent is not None or previous is not None)):
        return 400, None
    task["position"] = _position_after(siblings, previous)
    task["parent"] = parent
    task["updated"] = SET_AT_GOOGLE
    return 200, task


def _inserted(
    google: Google, path: str, query: dict[str, list[str]], body: dict[str, object]
) -> dict[str, object] | None:
    """The task made by a POST to the tasks of a task list, None for a task list not held."""
    parts = path.split("/")
    if len(parts) != 6 or not path.startswith(TASKS) or parts[4] not in google.tasks:
        return None
    google.made += 1
    parent = query.get("parent", [None])[0]
    previous = query.get("previous", [None])[0]
    held = google.tasks[parts[4]]
    siblings = [task for task in held if task.get("parent") == parent]
    made = Task(
        f"made-{google.made}",
        str(body.get("title", "")),
        str(body.get("notes", "")),
        TaskStatus(str(body.get("status", "needsAction"))),
        None if body.get("due") is None else str(body["due"]),
        SET_AT_GOOGLE if body.get("status") == "completed" else None,
        SET_AT_GOOGLE,
        parent,
        _position_after(siblings, previous),
        False,
        (),
    )
    held.append(task_to_json(made))
    return task_to_json(made)


def _deleted(google: Google, path: str) -> bool:
    """Delete the task at that path with its subtasks; whether the stand-in held it."""
    parts = path.split("/")
    if len(parts) != 7 or not path.startswith(TASKS):
        return False
    held = google.tasks.get(parts[4], [])
    if not any(task["id"] == parts[6] for task in held):
        return False
    held[:] = [task for task in held if parts[6] not in (task["id"], task.get("parent"))]
    return True


def _list_of(path: str) -> str | None:
    """The id of the task list a path of one task list names, None for any other path."""
    head, _, list_id = path.rpartition("/")
    return list_id if head == LISTS and list_id else None


def _list_answer(google: Google, list_id: str) -> dict[str, object]:
    """The task list of that id as the stand-in answers it."""
    return {"id": list_id, "title": google.lists[list_id], "updated": SET_AT_GOOGLE}


def _list_made(google: Google, body: dict[str, object]) -> dict[str, object]:
    """The empty task list made by a POST to the task lists, with the title of the body."""
    google.made_lists += 1
    list_id = f"list-made-{google.made_lists}"
    google.lists[list_id] = str(body.get("title", ""))
    google.tasks[list_id] = []
    return _list_answer(google, list_id)


def _list_patched(
    google: Google, list_id: str, body: dict[str, object]
) -> dict[str, object] | None:
    """The task list of that id given the title of the body, None for one the stand-in holds
    none of."""
    if list_id not in google.lists:
        return None
    google.lists[list_id] = str(body.get("title", google.lists[list_id]))
    return _list_answer(google, list_id)


def _list_deleted(google: Google, list_id: str) -> int:
    """Delete the task list with its tasks; the status of the answer: 204, 404 for a task list
    not held and 400 for the default task list, which the stand-in keeps."""
    if list_id not in google.lists:
        return 404
    if list_id == next(iter(google.lists)):
        return 400
    del google.lists[list_id]
    google.tasks.pop(list_id, None)
    return 204


def _renumbered(google: Google, list_id: str, parent: object) -> None:
    """Give the tasks of a task list under a parent evenly spaced positions in their order, as
    Google may after a write, which the reference does not say; the answer of the task already
    built is changed in place, since it is the dict the stand-in holds."""
    under = [task for task in google.tasks[list_id] if task.get("parent") == parent]
    width = len(str(under[0]["position"])) if under else 8
    for number, task in enumerate(sorted(under, key=lambda task: str(task["position"])), 1):
        task["position"] = str(number * 1000).zfill(width)


def _handler(google: Google) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, answer: object) -> None:
            body = (
                b""
                if answer is None
                else answer.encode()
                if isinstance(answer, str)
                else json.dumps(answer).encode()
            )
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self) -> object:
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length)) if length else None

        def _record(self, body: object) -> tuple[str, dict[str, list[str]]]:
            url = urlparse(self.path)
            google.requests.append((self.command, url.path, body))
            google.queries.append(parse_qs(url.query))
            return url.path, parse_qs(url.query)

        def _writes(self) -> bool:
            """Count the write; whether it is the one that fails, answered 500."""
            google.writes += 1
            if google.writes == google.failing_write:
                self._send(500, google.failing_answer)
                return True
            return False

        def do_GET(self) -> None:
            path, _ = self._record(None)
            google.reads += 1
            if google.reads == google.failing_read:
                self._send(500, google.failing_answer)
                return
            page = _page(google, path)
            self._send(200, page) if page is not None else self._send(404, "Not Found")

        def do_PATCH(self) -> None:
            body = self._body()
            path, _ = self._record(body)
            if self._writes() or not isinstance(body, dict):
                return
            list_id = _list_of(path)
            if list_id is not None:
                answer = _list_patched(google, list_id, body)
                self._send(200, answer) if answer is not None else self._send(404, "Not Found")
                return
            task = _patched(google, path, body)
            self._send(200, task) if task is not None else self._send(404, "Not Found")

        def _renew(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            form = parse_qs(self.rfile.read(length).decode())
            self._record({key: values[0] for key, values in form.items()})
            if google.refusing_renewal:
                self._send(400, google.refusal_answer)
                return
            self._send(200, {"access_token": RENEWED_ACCESS, "expires_in": 3600})

        def do_POST(self) -> None:
            if urlparse(self.path).path == TOKEN:
                self._renew()
                return
            body = self._body()
            path, query = self._record(body)
            if self._writes() or not isinstance(body, dict):
                return
            if path == LISTS:
                self._send(200, _list_made(google, body))
                return
            if path.endswith("/move"):
                status, moved = _moved(google, path, query)
                if moved is not None and google.renumbering:
                    _renumbered(google, path.split("/")[4], moved.get("parent"))
                self._send(status, moved if moved is not None else "Not Moved")
                return
            made = _inserted(google, path, query, body)
            if made is not None and google.renumbering:
                _renumbered(google, path.split("/")[4], made.get("parent"))
            self._send(200, made) if made is not None else self._send(404, "Not Found")

        def do_DELETE(self) -> None:
            path, _ = self._record(self._body())
            if self._writes():
                return
            list_id = _list_of(path)
            if list_id is not None:
                status = _list_deleted(google, list_id)
                self._send(status, None if status == 204 else "Not Deleted")
                return
            self._send(204, None) if _deleted(google, path) else self._send(404, "Not Found")

        def do_PUT(self) -> None:
            self._record(self._body())
            google.writes += 1
            self._send(500, "Backend Error")

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler


def serving(
    lists: dict[str, str],
    tasks: dict[str, tuple[Task, ...]],
    failing_write: int | None = None,
    renumbering: bool = False,
    failing_answer: str | None = "Backend Error",
    failing_read: int | None = None,
) -> Iterator[Google]:
    """The stand-in holding the account given, served on the loopback until the iterator ends.

    It holds a copy of the task lists given, so a task list it makes, renames or deletes leaves the
    account of the next stand-in as it was given. The write that fails, and the read that fails, are
    answered with the text `failing_answer`, and with an empty body for None.
    """
    google = Google(
        dict(lists),
        {key: [task_to_json(task) for task in held] for key, held in tasks.items()},
        failing_write,
        renumbering,
        failing_answer,
        failing_read=failing_read,
    )
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _handler(google))
    google.port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield google
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


Punch = Callable[..., subprocess.CompletedProcess[str]]


def machine(google: Google, folder: Path, store: Store) -> Punch:
    """A machine with a login, a client file and the store, the addresses of the tasks and of the
    renewal pointed at the stand-in; it gives the way to run `punch` there with arguments."""
    client = folder / "config" / "client.json"
    token = folder / "state" / "token.json"
    path = folder / "state" / "store.json"
    client.parent.mkdir()
    path.parent.mkdir()
    base = f"http://127.0.0.1:{google.port}"
    client.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "id-1",
                    "client_secret": "secret-1",
                    "auth_uri": f"{base}/auth",
                    "token_uri": f"{base}/token",
                }
            }
        ),
        encoding="utf-8",
    )
    token.write_text(token_to_text(Token("access-1", "refresh-1", time.time() + 3600)))
    path.write_text(store_to_text(store), encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(path),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }

    def punch(*arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", f"from punchlist.cli import main; main({list(arguments)!r})"],
            cwd=folder,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    return punch
