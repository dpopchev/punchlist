"""The task lists of an account -- a view over the answer of the lists endpoint."""

from collections.abc import Callable, Mapping

# Returns one page of the lists answer for a page token, None for the first page.
GetPage = Callable[[str | None], Mapping[str, object]]


def list_titles(get_page: GetPage) -> list[str]:
    """The title of every task list, in order, following `nextPageToken` to the last page."""
    titles: list[str] = []
    token: str | None = None
    while True:
        page = get_page(token)
        items = page.get("items")
        if isinstance(items, list):
            titles.extend(
                str(item["title"]) for item in items if isinstance(item, dict) and "title" in item
            )
        following = page.get("nextPageToken")
        if not isinstance(following, str) or not following:
            return titles
        token = following
