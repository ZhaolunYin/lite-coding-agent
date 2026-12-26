from ..config import FORMAT_TOOL
from ..color import red, green
from .base import Tool, default_print
import json

def _edit(args):
    file = args.get("file")
    edits = args.get("edits")
    if not isinstance(file, str):
        return "error: tool arguments missing 'file'"   # errors are data for the model
    if isinstance(edits, str):
        try:
            edits = json.loads(edits)
        except json.JSONDecodeError:
            return "Error: edits must be a JSON array"
    if not isinstance(edits, list):
        return "Error: edits must be a non-empty array"
    spans = []
    try:
        with open(file, "r", encoding="utf-8") as f:
            text = f.read()
        for i, e in enumerate(edits):
            if not isinstance(e, dict):
                return f"Error: edits[{i}] must be an object"
            old, new = e.get("oldText"), e.get("newText")
            if not isinstance(old, str) or not old or not isinstance(new, str):
                return f"Error: edits[{i}] must have a non-empty oldText and a newText"
            start = text.find(old)
            if start == -1:
                return f"Error: edits[{i}] oldText was not found."
            if text.find(old, start + 1) != -1:
                return f"Error: edits[{i}] multiple occurences of oldText were found."
            spans.append((start, start + len(old), new))
    except FileNotFoundError:
        return "Error: file not found."
    except PermissionError:
        return "Error: You don't have permission to read this file."
    except UnicodeDecodeError:
        return "Error: The file isn't valid UTF-8 text."
    except OSError as e:
        return f"Error opening file: {e}"
    spans.sort()
    for (s1, e1, _), (s2, e2, _) in zip(spans, spans[1:]):
        if s2 < e1:                       # next span starts inside this one
            return "Error: edits overlap. Merge them into one."
    for start, end , new in reversed(spans):
        text = text[:start] + new + text[end:]
    with open(file, "w", encoding="utf-8") as f:
        f.write(text)
    return f"Made {len(spans)} changes."

def _print_edit(call):
    """Diff-style rendering of the edit shape: the file path on the first
    line, then one `-` line per removed line and one `+` line per added line.
    """
    edits = call.arguments.get("edits")
    if not isinstance(edits, list) or not edits:
        default_print(call)
        return
    lines = [str(call.arguments.get("file", ""))]
    for e in edits:
        if not isinstance(e, dict):
            continue
        lines += [f"- {line}" for line in str(e.get("oldText", "")).splitlines()]
        lines += [f"+ {line}" for line in str(e.get("newText", "")).splitlines()]
    lines = "\n".join(lines)
    print(FORMAT_TOOL(f"[{call.name}] "), end="")
    for line in lines.split("\n"):
        fmt = red if line.startswith("-") else green if line.startswith("+") else FORMAT_TOOL
        print(fmt(line))

edit_tool = Tool(
    name="edit",
    description="Edit a file.",
    parameters={
        "file": {"type": "string"}, 
        "edits": {
            "type": "array", 
            "items": {
                "type": "object",
                "properties": {
                    "oldText": {"type": "string"},
                    "newText": {"type": "string"},
                },
            },
        },
    },
    fn=_edit,
    display=_print_edit,
)
