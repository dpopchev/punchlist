"""The criterion of S-0051: punch pull settles every task and task list changed on both sides with
the version of one side, --mine for the version of this machine and --theirs for that of Google.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which records every request. The account
is that of the tests of the pull that shows the conflicts. A change here is made with the functions
of the store and a change at Google in what the stand-in holds before the command runs; in every
scenario Kilo, changed nowhere else, is retitled at Google too, so a pull that stores anything
stores it. After each pull `punch status`, `punch push` and `punch status` run. No test reaches
Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import (
    LISTS,
    Google,
    Punch,
    list_path,
    machine,
    serving,
    task_path,
    tasks_path,
)

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_from_text,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks, task_to_json
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(task_id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        task_id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_LISTS = {"l1": "Errands", "l2": "Later", "l3": "Old", "l4": "Spare", "l5": "Gone"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    ),
    "l2": (_task("d", "Delta", "00000010"), _task("e", "Echo", "00000020")),
    "l3": (_task("f", "Foxtrot", "00000010"),),
    "l4": (_task("k", "Kilo", "00000010"), _task("m", "Lima", "00000020")),
    "l5": (_task("n", "November", "00000010"),),
}
_NO_CHANGE = "No change since the last pull.\n"


def _pulled_store() -> Store:
    """The five task lists as a pull leaves them: each holds the base of its tasks."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


@dataclass
class _Settled:
    """A `punch pull` and what it left: the store file before and after it, the methods it sent,
    `punch status` after it, then a `punch push` with the requests that write and a status."""

    pull: subprocess.CompletedProcess[str]
    before: str
    after: str
    methods: list[str]
    status: str
    push: subprocess.CompletedProcess[str]
    writes: list[tuple[str, str, object]]
    status_after_push: str

    def titles(self) -> dict[str, list[str]]:
        """The tasks of each task list the store file holds after the pull, as the view draws
        them, a subtask with two spaces before its title, by the title of the task list."""
        return {
            stored.task_list.title: [
                "  " * depth + task.title for task, depth in arranged_tasks(stored.tasks)
            ]
            for stored in store_from_text(self.after).lists
        }


def _listed(punch: Punch) -> str:
    """What `punch status` prints; raises when it ends with another status than 0."""
    status = punch("status")
    if status.returncode != 0:
        raise AssertionError(f"punch status ended with the status {status.returncode}")
    return status.stdout


def _settled(
    factory: pytest.TempPathFactory,
    store: Store,
    at_google: Callable[[Google], None],
    *arguments: str,
) -> Iterator[_Settled]:
    """A pull of the store with the arguments, against the stand-in changed by `at_google` and
    holding Kilo retitled, then a status, a push and a status."""
    for google in serving(_LISTS, dict(_TASKS)):
        at_google(google)
        google.tasks["l4"][0]["title"] = "Kilo at Google"
        folder = factory.mktemp("pull")
        punch = machine(google, folder, store)
        path = folder / "state" / "store.json"
        before = path.read_text(encoding="utf-8")
        pull = punch("pull", *arguments)
        methods = [method for method, _, _ in google.requests]
        after = path.read_text(encoding="utf-8")
        status = _listed(punch)
        push = punch("push")
        yield _Settled(
            pull,
            before,
            after,
            methods,
            status,
            push,
            google.writes_made(),
            _listed(punch),
        )


def _given_store() -> Store:
    """The pulled store with Alpha and Charlie retitled, Later renamed, and Bravo, which Google
    did not change, marked done."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha here")
    store = with_retitled_task(store, 0, 2, "Charlie here")
    store = with_retitled_list(store, 1, "Later here")
    return with_toggled_task(store, 0, 1)


def _given_at_google(google: Google) -> None:
    """Google with Alpha retitled and given notes, Charlie deleted and Later renamed."""
    google.tasks["l1"][0]["title"] = "Alpha at Google"
    google.tasks["l1"][0]["notes"] = "Bring two bags"
    del google.tasks["l1"][2]
    google.lists["l2"] = "Later at Google"


_THREE_CONFLICTS = (
    "Alpha (Errands): changed on this machine and at Google\n"
    "  ~ title      this machine  Alpha here\n"
    "               Google        Alpha at Google\n"
    "  ~ notes      this machine  (none)\n"
    "               Google        Bring two bags\n"
    "Charlie (Errands): changed on this machine and deleted at Google\n"
    "  ~ title      this machine  Charlie here\n"
    "  - task       Google        deleted\n"
    "Later (task list): renamed on this machine and at Google\n"
    "  ~ title      this machine  Later here\n"
    "               Google        Later at Google\n"
)


@pytest.fixture(scope="class")
def mine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Settled]:
    """The pull of the Given with the option --mine."""
    yield from _settled(tmp_path_factory, _given_store(), _given_at_google, "--mine")


class TestAPullWithTheOptionMine:
    def test_it_shows_the_conflicts_and_says_which_version_it_kept_and_what_it_stored(
        self, mine: _Settled
    ) -> None:
        assert mine.pull.stdout == (
            f"{_THREE_CONFLICTS}"
            "Kept the version of this machine for 3 tasks or task lists changed on both sides.\n"
            "Stored 5 task lists and 9 tasks, keeping 4 changes made on this machine.\n"
        )

    def test_the_exit_status_is_zero(self, mine: _Settled) -> None:
        assert mine.pull.returncode == 0

    def test_it_reads_google_and_writes_nothing_there(self, mine: _Settled) -> None:
        assert mine.methods == ["GET"] * 6

    def test_the_store_holds_the_versions_of_this_machine_and_the_other_change_of_google(
        self, mine: _Settled
    ) -> None:
        assert mine.titles() == {
            "Errands": ["Alpha here", "Charlie here", "Bravo"],
            "Later here": ["Delta", "Echo"],
            "Old": ["Foxtrot"],
            "Spare": ["Kilo at Google", "Lima"],
            "Gone": ["November"],
        }

    def test_punch_status_lists_each_version_kept_and_the_other_change_made_here(
        self, mine: _Settled
    ) -> None:
        assert mine.status == (
            "+ Charlie here (Errands)\n"
            "~ Alpha here (Errands)\n"
            "~ Bravo (Errands)\n"
            "~ Later here (task list)\n"
        )

    def test_a_push_then_sends_them_the_task_deleted_at_google_made_again(
        self, mine: _Settled
    ) -> None:
        assert mine.writes == [
            ("POST", tasks_path("l1"), {"title": "Charlie here"}),
            ("PATCH", task_path("l1", "a"), {"title": "Alpha here", "notes": ""}),
            ("PATCH", task_path("l1", "b"), {"status": "completed"}),
            ("PATCH", list_path("l2"), {"title": "Later here"}),
        ]

    def test_punch_status_then_says_there_is_no_change(self, mine: _Settled) -> None:
        assert mine.status_after_push == _NO_CHANGE


@pytest.fixture(scope="class")
def theirs(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Settled]:
    """The pull of the Given with the option --theirs."""
    yield from _settled(tmp_path_factory, _given_store(), _given_at_google, "--theirs")


class TestAPullWithTheOptionTheirs:
    def test_it_shows_the_conflicts_and_says_which_version_it_took_and_what_it_stored(
        self, theirs: _Settled
    ) -> None:
        assert theirs.pull.stdout == (
            f"{_THREE_CONFLICTS}"
            "Took the version of Google for 3 tasks or task lists changed on both sides.\n"
            "Stored 5 task lists and 8 tasks, keeping 1 change made on this machine.\n"
        )

    def test_the_exit_status_is_zero(self, theirs: _Settled) -> None:
        assert theirs.pull.returncode == 0

    def test_it_reads_google_and_writes_nothing_there(self, theirs: _Settled) -> None:
        assert theirs.methods == ["GET"] * 6

    def test_the_store_holds_the_versions_of_google_and_its_other_change(
        self, theirs: _Settled
    ) -> None:
        assert theirs.titles() == {
            "Errands": ["Alpha at Google", "Bravo"],
            "Later at Google": ["Delta", "Echo"],
            "Old": ["Foxtrot"],
            "Spare": ["Kilo at Google", "Lima"],
            "Gone": ["November"],
        }

    def test_punch_status_lists_the_other_change_made_here_alone(self, theirs: _Settled) -> None:
        assert theirs.status == "~ Bravo (Errands)\n"

    def test_a_push_then_sends_that_change_alone(self, theirs: _Settled) -> None:
        assert theirs.writes == [("PATCH", task_path("l1", "b"), {"status": "completed"})]


def _retitle_at_google(list_id: str, index: int, title: str) -> Callable[[Google], None]:
    """The task at that index of the task list retitled at Google."""

    def changed(google: Google) -> None:
        google.tasks[list_id][index]["title"] = title

    return changed


def _delete_at_google(list_id: str, index: int) -> Callable[[Google], None]:
    """The task at that index of the task list deleted at Google."""

    def changed(google: Google) -> None:
        del google.tasks[list_id][index]

    return changed


def _delete_list_at_google(google: Google) -> None:
    """Later deleted at Google with its tasks."""
    del google.lists["l2"]
    del google.tasks["l2"]


def _rename_list_at_google(google: Google) -> None:
    """Later renamed at Google."""
    google.lists["l2"] = "Later at Google"


def _add_subtask_at_google(google: Google) -> None:
    """Alpha Sub added at Google under Alpha."""
    google.tasks["l1"].append(task_to_json(_task("s", "Alpha Sub", "00000010", "a")))


def _golf_under_alpha() -> Store:
    """The pulled store with Golf added below Alpha and made its subtask."""
    store = with_added_task(_pulled_store(), 0, 0, title="Golf", task_id="local-golf", below=True)
    return with_indented_task(store, 0, 1)


def _charlie_under_alpha_with_no_bravo() -> Store:
    """The pulled store with Bravo deleted and Charlie, then right below Alpha, made its subtask."""
    return with_indented_task(with_removed_task(_pulled_store(), 0, 1), 0, 1)


def _charlie_under_bravo_with_no_alpha(google: Google) -> None:
    """Google with Alpha deleted and Charlie made a subtask of Bravo."""
    google.tasks["l1"][2].update(parent="b", position="00000010")
    del google.tasks["l1"][0]


def _bravo_sub_with_no_alpha(google: Google) -> None:
    """Google with Alpha deleted and Bravo Sub added under Bravo."""
    google.tasks["l1"].append(task_to_json(_task("s", "Bravo Sub", "00000010", "b")))
    del google.tasks["l1"][0]


@dataclass(frozen=True)
class _Way:
    """One way of a conflict: the store changed here, the change at Google, what `punch status`
    lists after a pull with --mine and what a push then sends, and the tasks of the task list
    after a pull with --theirs, by its title, none for a task list that is gone."""

    here: Callable[[], Store]
    at_google: Callable[[Google], None]
    listed: str
    sent: list[tuple[str, str, object]]
    taken: dict[str, list[str]]


_WAYS = {
    "the same task retitled on both sides": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 0, "Alpha here"),
        _retitle_at_google("l1", 0, "Alpha at Google"),
        "~ Alpha here (Errands)\n",
        [("PATCH", task_path("l1", "a"), {"title": "Alpha here"})],
        {"Errands": ["Alpha at Google", "Bravo", "Charlie"]},
    ),
    "a task retitled here and deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 0, 2, "Charlie here"),
        _delete_at_google("l1", 2),
        "+ Charlie here (Errands)\n",
        [("POST", tasks_path("l1"), {"title": "Charlie here"})],
        {"Errands": ["Alpha", "Bravo"]},
    ),
    "a task deleted here and retitled at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 2),
        _retitle_at_google("l1", 2, "Charlie at Google"),
        "- Charlie at Google (Errands)\n",
        [("DELETE", task_path("l1", "c"), None)],
        {"Errands": ["Alpha", "Bravo", "Charlie at Google"]},
    ),
    "a task retitled here in a task list deleted at Google": _Way(
        lambda: with_retitled_task(_pulled_store(), 1, 0, "Delta here"),
        _delete_list_at_google,
        "+ Later (task list)\n+ Delta here (Later)\n+ Echo (Later)\n",
        [
            ("POST", LISTS, {"title": "Later"}),
            ("POST", tasks_path("list-made-1"), {"title": "Delta here"}),
            ("POST", tasks_path("list-made-1"), {"title": "Echo"}),
        ],
        {"Errands": ["Alpha", "Bravo", "Charlie"]},
    ),
    "a task added here under a parent deleted at Google": _Way(
        _golf_under_alpha,
        _delete_at_google("l1", 0),
        "+ Alpha (Errands)\n+ Golf (Errands)\n",
        [
            ("POST", tasks_path("l1"), {"title": "Alpha"}),
            ("POST", tasks_path("l1"), {"title": "Golf"}),
        ],
        {"Errands": ["Bravo", "Charlie"]},
    ),
    "a task deleted here and given a subtask at Google": _Way(
        lambda: with_removed_task(_pulled_store(), 0, 0),
        _add_subtask_at_google,
        "- Alpha (Errands)\n- Alpha Sub (Errands)\n",
        [
            ("DELETE", task_path("l1", "s"), None),
            ("DELETE", task_path("l1", "a"), None),
        ],
        {"Errands": ["Alpha", "  Alpha Sub", "Bravo", "Charlie"]},
    ),
    "a task list renamed on both sides": _Way(
        lambda: with_retitled_list(_pulled_store(), 1, "Later here"),
        _rename_list_at_google,
        "~ Later here (task list)\n",
        [("PATCH", list_path("l2"), {"title": "Later here"})],
        {"Errands": ["Alpha", "Bravo", "Charlie"], "Later at Google": ["Delta", "Echo"]},
    ),
    "a task list deleted here with a task retitled in it at Google": _Way(
        lambda: with_removed_list(_pulled_store(), 2),
        _retitle_at_google("l3", 0, "Foxtrot at Google"),
        "- Old (task list)\n- Foxtrot at Google (Old)\n",
        [("DELETE", list_path("l3"), None)],
        {"Errands": ["Alpha", "Bravo", "Charlie"], "Old": ["Foxtrot at Google"]},
    ),
    "a task each side made a subtask of a task the other side deleted": _Way(
        _charlie_under_alpha_with_no_bravo,
        _charlie_under_bravo_with_no_alpha,
        "+ Alpha (Errands)\n~ Charlie (Errands)\n- Bravo (Errands)\n",
        [
            ("POST", tasks_path("l1"), {"title": "Alpha"}),
            ("POST", f"{task_path('l1', 'c')}/move", {}),
            ("DELETE", task_path("l1", "b"), None),
        ],
        {"Errands": ["Bravo", "  Charlie"]},
    ),
    "a subtask added on each side under a task the other side deleted": _Way(
        lambda: with_removed_task(_golf_under_alpha(), 0, 2),
        _bravo_sub_with_no_alpha,
        "+ Alpha (Errands)\n+ Golf (Errands)\n- Bravo (Errands)\n- Bravo Sub (Errands)\n",
        [
            ("POST", tasks_path("l1"), {"title": "Alpha"}),
            ("POST", tasks_path("l1"), {"title": "Golf"}),
            ("DELETE", task_path("l1", "s"), None),
            ("DELETE", task_path("l1", "b"), None),
        ],
        {"Errands": ["Bravo", "  Bravo Sub", "Charlie"]},
    ),
}


@dataclass
class _EachWay:
    """One way with the pull that settled it."""

    way: _Way
    settled: _Settled


@pytest.fixture(scope="class", params=_WAYS.values(), ids=list(_WAYS))
def way_mine(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_EachWay]:
    """A pull with --mine of a store with one way of a conflict."""
    way = request.param
    for settled in _settled(tmp_path_factory, way.here(), way.at_google, "--mine"):
        yield _EachWay(way, settled)


class TestEachWayOfAConflictWithTheOptionMine:
    def test_it_ends_with_the_status_zero_and_the_version_of_this_machine_as_changes(
        self, way_mine: _EachWay
    ) -> None:
        settled = way_mine.settled
        assert (settled.pull.returncode, settled.status) == (0, way_mine.way.listed)

    def test_a_push_then_sends_it(self, way_mine: _EachWay) -> None:
        assert way_mine.settled.writes == way_mine.way.sent

    def test_punch_status_then_says_there_is_no_change(self, way_mine: _EachWay) -> None:
        assert way_mine.settled.status_after_push == _NO_CHANGE


@pytest.fixture(scope="class", params=_WAYS.values(), ids=list(_WAYS))
def way_theirs(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_EachWay]:
    """A pull with --theirs of a store with one way of a conflict."""
    way = request.param
    for settled in _settled(tmp_path_factory, way.here(), way.at_google, "--theirs"):
        yield _EachWay(way, settled)


class TestEachWayOfAConflictWithTheOptionTheirs:
    def test_the_exit_status_is_zero(self, way_theirs: _EachWay) -> None:
        assert way_theirs.settled.pull.returncode == 0

    def test_the_store_holds_the_version_of_google(self, way_theirs: _EachWay) -> None:
        untouched = {
            "Later": ["Delta", "Echo"],
            "Old": ["Foxtrot"],
            "Spare": ["Kilo at Google", "Lima"],
            "Gone": ["November"],
        }
        titles = way_theirs.settled.titles()
        changed = {key: held for key, held in titles.items() if held != untouched.get(key)}
        assert changed == way_theirs.way.taken

    def test_punch_status_says_there_is_no_change(self, way_theirs: _EachWay) -> None:
        assert way_theirs.settled.status == _NO_CHANGE


@pytest.fixture(scope="class")
def golf_lost(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Settled]:
    """A pull with --theirs of Alpha retitled here with Golf added under it, deleted at Google."""
    store = with_retitled_task(_golf_under_alpha(), 0, 0, "Alpha here")
    yield from _settled(tmp_path_factory, store, _delete_at_google("l1", 0), "--theirs")


class TestATaskAddedHereUnderATaskThatIsAConflictItself:
    def test_the_pull_that_drops_it_shows_it_too(self, golf_lost: _Settled) -> None:
        assert golf_lost.pull.stdout == (
            "Alpha (Errands): changed on this machine and deleted at Google\n"
            "  ~ title      this machine  Alpha here\n"
            "  - task       Google        deleted\n"
            "Golf (Errands): under a task deleted at Google\n"
            "  + task       this machine  Golf, under Alpha here\n"
            "  - parent     Google        deleted: Alpha here\n"
            "Took the version of Google for 2 tasks or task lists changed on both sides.\n"
            "Stored 5 task lists and 8 tasks.\n"
        )


def _unchanged(google: Google) -> None:
    """Google holds what the last pull stored, but for Kilo."""


class TestAPullWithAnOptionAndNoConflict:
    @pytest.mark.parametrize("option", ["--mine", "--theirs"])
    def test_it_merges_the_changes_as_with_no_option(
        self, option: str, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        (settled,) = _settled(tmp_path_factory, _given_store(), _unchanged, option)
        assert settled.pull.stdout == (
            "Stored 5 task lists and 9 tasks, keeping 4 changes made on this machine.\n"
        )


@pytest.fixture(scope="class")
def plain(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Settled]:
    """The pull of the Given with no option."""
    yield from _settled(tmp_path_factory, _given_store(), _given_at_google)


class TestAPullWithNoOption:
    def test_its_last_line_names_the_two_options(self, plain: _Settled) -> None:
        assert plain.pull.stdout.splitlines()[-1] == (
            "Nothing pulled: 3 tasks or task lists were changed both on this machine and at "
            "Google since the last pull. Run punch and press c to choose for each, punch pull "
            "--mine to keep the version of this machine for all, or punch pull --theirs to take "
            "the version of Google for all."
        )

    def test_the_exit_status_is_one(self, plain: _Settled) -> None:
        assert plain.pull.returncode == 1

    def test_the_store_is_as_it_was(self, plain: _Settled) -> None:
        assert plain.after == plain.before

    def test_a_push_is_refused_until_a_pull(self, plain: _Settled) -> None:
        assert (plain.push.stdout, plain.push.returncode) == (
            "Nothing pushed: Google holds 4 changes not yet pulled. Run punch pull first.\n",
            1,
        )


@pytest.fixture(scope="class")
def forced(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Settled]:
    """The pull of the Given with the option --force."""
    yield from _settled(tmp_path_factory, _given_store(), _given_at_google, "--force")


class TestAPullWithTheOptionForce:
    """It drops every change made here, not the conflicts alone."""

    def test_it_prints_the_one_line_of_what_it_stored(self, forced: _Settled) -> None:
        assert (forced.pull.stdout, forced.pull.returncode) == (
            "Stored 5 task lists and 8 tasks.\n",
            0,
        )

    def test_punch_status_then_says_there_is_no_change(self, forced: _Settled) -> None:
        assert forced.status == _NO_CHANGE


@pytest.fixture(
    scope="class",
    params=[("--mine", "--theirs"), ("--mine", "--force"), ("--force", "--theirs")],
    ids=" ".join,
)
def two_options(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Settled]:
    """The pull of the Given with two of the three options."""
    yield from _settled(tmp_path_factory, _given_store(), _given_at_google, *request.param)


class TestAPullWithTwoOptions:
    def test_the_error_says_that_the_two_do_not_go_together(self, two_options: _Settled) -> None:
        assert "not allowed with argument" in two_options.pull.stderr

    def test_it_is_a_usage_error(self, two_options: _Settled) -> None:
        assert two_options.pull.returncode == 2

    def test_it_sends_no_request(self, two_options: _Settled) -> None:
        assert two_options.methods == []

    def test_the_store_is_as_it_was(self, two_options: _Settled) -> None:
        assert two_options.after == two_options.before


class TestTheHelpOfThePull:
    def test_it_lists_the_three_options_of_which_one_is_given(
        self, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        (settled,) = _settled(tmp_path_factory, _pulled_store(), _unchanged, "--help")
        assert "[--force | --mine | --theirs]" in settled.pull.stdout


# The README as one line of words, so a phrase reads the same wherever its lines break.
_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysHowASideIsChosen:
    def test_what_the_two_options_do(self) -> None:
        assert (
            "`punch pull --mine` keeps the version of this machine for every conflict and `punch "
            "pull --theirs` takes the version of Google for every conflict"
        ) in _README

    def test_that_the_same_blocks_are_shown_and_the_other_changes_merged(self) -> None:
        assert (
            "Both show the same blocks, merge the other changes of both sides as a pull with no "
            "conflict does"
        ) in _README

    def test_the_two_lines_of_a_pull_with_the_option_mine_as_example_output(self) -> None:
        assert (
            "Kept the version of this machine for 3 tasks or task lists changed on both sides. "
            "Stored 5 task lists and 9 tasks, keeping 4 changes made on this machine."
        ) in _README

    def test_the_line_of_the_option_theirs(self) -> None:
        assert (
            "`Took the version of Google for 3 tasks or task lists changed on both sides.`"
        ) in _README

    def test_that_a_version_is_kept_or_taken_whole(self) -> None:
        assert "A version is kept or taken whole, never field by field" in _README

    def test_that_notes_google_added_are_lost_with_the_option_mine(self) -> None:
        assert "a task retitled here that Google gave notes loses those notes" in _README

    def test_that_a_push_sends_each_version_kept(self) -> None:
        assert (
            "each version kept is a change made here that `punch status` lists and `punch push` "
            "sends"
        ) in _README

    def test_that_a_task_deleted_at_google_is_made_again_there(self) -> None:
        assert "the push makes it again there under a new id" in _README

    def test_that_a_task_deleted_here_stays_deleted_with_the_option_mine(self) -> None:
        assert "stays deleted, listed by the title Google gave it" in _README

    def test_that_no_change_is_left_after_the_option_theirs(self) -> None:
        assert (
            "After `--theirs` no change made here is left for the tasks and task lists taken"
        ) in _README

    def test_that_a_task_deleted_here_comes_back_with_the_option_theirs(self) -> None:
        assert "one deleted here comes back with its subtasks" in _README

    def test_that_the_count_can_be_higher_than_that_of_the_pull_before(self) -> None:
        assert "the count can be higher than that of the pull before" in _README

    def test_that_two_of_the_options_are_a_usage_error(self) -> None:
        assert "two of them are a usage error, with the status 2" in _README
