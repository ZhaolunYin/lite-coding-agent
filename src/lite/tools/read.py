import subprocess
from ..config import TOOL_TIMEOUT, MAX_OUTPUT
from .base import Tool

def _read(args):
    out = None
    file = args.get("file")
    if not isinstance(file, str):
        return "error: tool arguments missing 'file'"   # errors are data for the model
    try:
        with open(file, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return "Error: file not found."
    except PermissionError:
        return "Error: You don't have permission to read this file."
    except UnicodeDecodeError:
        return "Error: The file isn't valid UTF-8 text."
    except OSError as e:
        return f"Error opening file: {e}"
    # render with line numbers, e.g. "    1 | line one"
    width = max(4, len(str(len(lines))))
    out = "\n".join(f"{i:>{width}} | {line}" for i, line in enumerate(lines, 1))
    if out and len(out) > MAX_OUTPUT: # keep head and tail of huge output
        half = MAX_OUTPUT // 2
        out = out[:half] + "\n[truncated]\n" + out[-half:]
    return out or "(no output)"

read_tool = Tool(
    name="read",
    description="Read a file. Output includes line numbers.",
    parameters={"file": {"type": "string"}},
    fn=_read,
)
