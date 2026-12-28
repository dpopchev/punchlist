"""Each effect alias is defined in one module of the package; one function reads a path as text."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "punchlist"


def _trees() -> dict[str, ast.Module]:
    """The syntax tree of each module of the package, by its file name."""
    return {
        path.name: ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(PACKAGE.glob("*.py"))
    }


def _defining_modules(name: str) -> list[str]:
    """The modules whose top level assigns the alias of that name."""
    return [
        module
        for module, tree in _trees().items()
        if any(
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
            for node in tree.body
        )
    ]


def _readers_of_text() -> list[str]:
    """The functions of the package that call read_text on a path."""
    return [
        f"{module}:{node.name}"
        for module, tree in _trees().items()
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == "read_text"
            for call in ast.walk(node)
        )
    ]


@pytest.mark.edge
@pytest.mark.parametrize(
    "name",
    ["ReadText", "Out", "PostForm", "GetJson", "SendJson", "WriteToken", "RemoveToken", "Now"],
)
def test_alias_is_defined_in_one_module(name: str) -> None:
    assert len(_defining_modules(name)) == 1


@pytest.mark.edge
def test_one_function_reads_a_path_as_text() -> None:
    assert len(_readers_of_text()) == 1
