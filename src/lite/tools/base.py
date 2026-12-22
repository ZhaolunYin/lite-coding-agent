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
    """Render tool arguments as a single display line, e.g. `file=a.txt`.

    Strings are shown bare; every other JSON value is shown as JSON so the
    shapes stay readable. JSON rendering lives here rather than in the
    display layer, which only ever sees plain strings.
    """
    if not arguments:
        return ""
    parts = []
    for key, value in arguments.items():
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        parts.append(f"{shown}")
    return "  ".join(parts)
