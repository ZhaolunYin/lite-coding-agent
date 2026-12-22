import subprocess
from pathlib import Path
from ..config import TOOL_TIMEOUT, MAX_OUTPUT
from .base import Tool

def _write(args):
    file = args.get("file")
    content = args.get("content")
    if not isinstance(file, str):
        return "error: tool arguments missing 'file'"
    if not isinstance(content, str):
        return "error: tool arguments missing 'content'"
    try:
        p = Path(file)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    except PermissionError:
        return "Error: You don't have permission to read this file."
    except UnicodeDecodeError:
        return "Error: The file isn't valid UTF-8 text."
    except OSError as e:
        return f"Error opening file: {e}"
    return f"Wrote {len(content)} characters."

write_tool = Tool(
    name="write",
    description="Write to a file.",
    parameters={"file": {"type": "string"}, "content": {"type": "string"}},
    fn=_write,
)
