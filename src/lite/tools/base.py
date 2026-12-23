import json
from typing import Callable
from dataclasses import dataclass

from ..config import FORMAT_TOOL
from ..color import red, green

def default_print(call):
    """Default argument formatter: render tool arguments for display.

    Strings are shown bare; every other JSON value is shown as JSON so the
    shapes stay readable. JSON rendering lives here rather than in the
    display layer, which only ever sees plain strings.
    """
    if not call.arguments:
        return ""
    parts = []
    for key, value in call.arguments.items():
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        parts.append(f"{shown}")
    lines = " ".join(parts)
    print(FORMAT_TOOL(f"\n[{call.name}] "), end="")
    for line in lines.split("\n"):
        print(FORMAT_TOOL(f"    {line}"))

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable[[dict], str]
    display: Callable[[dict]] = default_print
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

    def print_args(self, call):
        self.display(call)

