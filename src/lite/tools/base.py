import json
from typing import Callable
from dataclasses import dataclass

from ..config import FORMAT_TOOL

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable[[dict], str]
    def to_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.parameters,
                    "required": list(self.parameters),
                },
            },
        }
    def execute(self, args) -> str:
        return self.fn(args)
    def print_result(self, result: str) -> None:
        """Print this tool's result to the terminal, in the harness style.

        `result` is the string handed back to the model; it is echoed verbatim
        so what the user sees matches what the model was told.
        """
        print(FORMAT_TOOL(f"\n[{self.name}] {result}"))


def format_arguments(arguments: dict) -> str:
    """Render tool arguments for display, e.g. `file=a.txt`.

    Strings are shown bare; every other JSON value is shown as JSON so the
    shapes stay readable. JSON rendering lives here rather than in the
    display layer, which only ever sees plain strings.

    The edit shape (`file` plus a list of `{oldText, newText}`) gets a
    multi-line diff rendering instead: the file path on the first line, then
    one `-` line per removed line and one `+` line per added line.
    """
    if not arguments:
        return ""
    edits = arguments.get("edits")
    if isinstance(edits, list) and edits and all(
            isinstance(e, dict) and "oldText" in e and "newText" in e for e in edits):
        lines = [str(arguments.get("file", ""))]
        for e in edits:
            lines += [f"- {line}" for line in str(e["oldText"]).splitlines()]
            lines += [f"+ {line}" for line in str(e["newText"]).splitlines()]
        return "\n".join(lines)

    parts = []
    for key, value in arguments.items():
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        parts.append(f"{shown}")
    return "  ".join(parts)
