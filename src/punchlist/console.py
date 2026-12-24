"""The console of gtasks -- the one line a command gives to the user, the program's only output."""

from collections.abc import Callable

# Gives one line to the console.
Out = Callable[[str], object]
