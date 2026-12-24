"""The console of punchlist -- the one line a command gives to the user, its only output."""

from collections.abc import Callable

# Gives one line to the console.
Out = Callable[[str], object]
