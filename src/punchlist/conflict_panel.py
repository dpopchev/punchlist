"""The panel of the conflicts -- the conflicts that wait, shown one at a time over the view, each
with the version of this machine above the version of Google, the choice of one of the two for the
conflict shown, and the words that count them."""

from dataclasses import dataclass, replace

from punchlist.conflict import ConflictBlock, conflict_block
from punchlist.reading import waiting_conflicts
from punchlist.side import Side, chosen_store
from punchlist.store import SaveStore, Store
from punchlist.view import Arrangement, View, cut_row, followed_view

# The keys of the panel on its bottom edge, each with what it does.
PANEL_KEYS = "m keeps mine, t takes theirs, u undoes, j next, k previous, q closes"


@dataclass(frozen=True)
class ConflictPanel:
    """The blocks of the conflicts that wait, in order, the index of the one shown, and the panel
    as it stood before the last choice made in it, None with no choice to take back."""

    blocks: tuple[ConflictBlock, ...]
    selected: int = 0
    before: ConflictPanel | None = None


def conflict_panel_of(held: Store, reading: Store | None) -> ConflictPanel | None:
    """The panel of the conflicts between the store and the reading, the first one shown; None
    where none waits."""
    if reading is None:
        return None
    blocks = tuple(conflict_block(held, reading, each) for each in waiting_conflicts(held, reading))
    return ConflictPanel(blocks) if blocks else None


def moved_down_panel(panel: ConflictPanel) -> ConflictPanel:
    """The panel with the next conflict shown, kept on the last."""
    return replace(panel, selected=min(panel.selected + 1, len(panel.blocks) - 1))


def moved_up_panel(panel: ConflictPanel) -> ConflictPanel:
    """The panel with the conflict before shown, kept on the first."""
    return replace(panel, selected=max(panel.selected - 1, 0))


def chosen_version(
    view: View, store: Store, save: SaveStore, reading: Store | None, selected: int, side: Side
) -> Arrangement:
    """Choose the version of the side for the conflict at that index: change, save whole, follow.

    The store is the one `chosen_store` leaves, so the last conflict settled brings the other
    changes of Google in the same save. The view keeps what it had selected (`followed_view`).
    With no reading, past the last conflict that waits and where the choice leaves the store as it
    was nothing changes and nothing is saved. Raises what `save` raises, StoreError or OSError;
    the caller then goes on with the view and the store it had.
    """
    waiting = waiting_conflicts(store, reading)
    if reading is None or selected >= len(waiting):
        return Arrangement(view, store)
    chosen = chosen_store(store, reading, waiting[selected], side)
    if chosen == store:
        return Arrangement(view, store)
    save(chosen)
    return Arrangement(followed_view(view, store, chosen), chosen)


def panel_after_choice(panel: ConflictPanel, waiting: ConflictPanel | None) -> ConflictPanel | None:
    """The panel after a choice made in it, `waiting` the panel of the conflicts that wait then:
    the one that took the place of the conflict settled is shown, or the last one; None where none
    waits, so the panel closes. It keeps the panel given, which taking the choice back shows."""
    if waiting is None:
        return None
    selected = min(panel.selected, len(waiting.blocks) - 1)
    return replace(waiting, selected=selected, before=panel)


def panel_title(panel: ConflictPanel) -> str:
    """The title of the panel: which conflict is shown and how many wait."""
    return f"Conflict {panel.selected + 1} of {len(panel.blocks)}"


def _fitting(text: str, room: int) -> int:
    """How many characters from the start of the text fit `room` cells, a combining mark with its
    letter.

    The cells are those `cut_row` counts: with enough spaces added the text never fits one cell
    more than the room, so what it keeps before the mark of its cut is what fits the room.
    """
    start = text[: 4 * room]
    return min(len(cut_row(start + " " * (room + 2), room + 1)) - 1, len(start))


def _parts(value: str, room: int) -> list[str]:
    """The value in parts that fit `room` cells each, broken at its spaces, a word longer than the
    room broken where the row ends; no letter is cut and at least one character is in each."""
    parts: list[str] = []
    rest = value
    while (count := _fitting(rest, room)) < len(rest):
        space = rest.rfind(" ", 0, count + 1)
        end = space if rest[: max(space, 0)].strip() else max(count, 1)
        parts.append(rest[:end].rstrip(" "))
        rest = rest[end:].lstrip(" ")
    return [*parts, rest] if rest or not parts else parts


def _wrapped(head: str, value: str, width: int) -> list[str]:
    """The rows of a value after its head, each row after the first with the value below the value.
    A width with no room for a value, as before the first layout, gives one row."""
    room = width - len(head)
    if room <= 0:
        return [head + value]
    first, *others = _parts(value, room)
    return [head + first, *(" " * len(head) + part for part in others)]


def panel_rows(panel: ConflictPanel, width: int) -> list[str]:
    """The rows of the conflict shown at `width` columns: its name with the way of the conflict,
    then the versions, a long value wrapped under itself and never cut."""
    block = panel.blocks[panel.selected]
    return [
        *_wrapped("", f"{block.name}: {block.way}", width),
        *(line for row in block.rows for line in _wrapped(row.head, row.value, width)),
    ]


def waiting_line(count: int) -> str:
    """The words that say how many conflicts wait and the key that shows them, "" for none."""
    if count == 0:
        return ""
    if count == 1:
        return "1 conflict with Google waits: c shows it."
    return f"{count} conflicts with Google wait: c shows them."
