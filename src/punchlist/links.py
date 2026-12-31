"""The links of a task -- the web addresses in its notes, the links Google gave it, and which
address may be handed to a browser."""

import re

from punchlist.task import Link, Task

# A web address: the scheme http or https, a host, and no space or control character.
_WEB = re.compile(r"https?://[^/?#].*", re.IGNORECASE)

# A web address as it stands in a text, ended by a space, an angle bracket or a quote.
_IN_TEXT = re.compile(r"(?<![\w+.-])https?://[^\s<>\"`]+", re.IGNORECASE)

# The punctuation that ends a sentence and not the address before it.
_PUNCTUATION = ".,;:!?'"

# Each closing bracket with its opening one.
_BRACKETS = {")": "(", "]": "[", "}": "{"}


def opens_in_browser(address: str) -> bool:
    """Whether the address may be handed to a browser: http or https, with a host.

    The address comes from the data of the account and is handed to another program, so any other
    scheme, an address with no scheme and one that holds a space or a control character are
    refused.
    """
    return address.isprintable() and " " not in address and _WEB.fullmatch(address) is not None


def _without_end(found: str) -> str:
    """The address found without the punctuation after it, a closing bracket kept when the
    address opened it."""
    while found:
        last = found[-1]
        unopened = last in _BRACKETS and found.count(last) > found.count(_BRACKETS[last])
        if last not in _PUNCTUATION and not unopened:
            break
        found = found[:-1]
    return found


def addresses_in(text: str) -> list[str]:
    """The http and https addresses of the text, in the order they stand."""
    found = (_without_end(match.group()) for match in _IN_TEXT.finditer(text))
    return [address for address in found if opens_in_browser(address)]


def task_links(task: Task) -> tuple[Link, ...]:
    """The links of the task in the order the detail shows them: the web addresses of the notes,
    then the links Google gave it, whatever their scheme, each address once."""
    noted = [Link("", "", address) for address in addresses_in(task.notes)]
    found: dict[str, Link] = {}
    for link in (*noted, *task.links):
        if link.link:
            found.setdefault(link.link, link)
    return tuple(found.values())
