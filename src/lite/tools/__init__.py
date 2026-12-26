from lite.config import FORMAT_TOOL

from .shell import shell_tool
from .read import read_tool
from .write import write_tool
from .edit import edit_tool
from ..config import SHOW_TOOL_OUTPUT

TOOLS = [
    shell_tool,
    read_tool,
    write_tool,
    edit_tool,
]

TOOLS_JSON = [t.to_schema() for t in TOOLS]

_REGISTRY = {t.name: t for t in TOOLS}

def register(tool):
    """Add a tool at runtime, keeping the list, schema, and dispatch map in sync.

    The three structures are updated in place rather than rebound: chatapi takes
    its own reference to TOOLS_JSON at import time, so rebinding the name here
    would leave the request body pointing at the original list.
    """
    if tool.name in _REGISTRY:
        raise ValueError(f"tool already registered: {tool.name}")
    TOOLS.append(tool)
    TOOLS_JSON.append(tool.to_schema())
    _REGISTRY[tool.name] = tool

def run_tool(call) -> str:
    tool = _REGISTRY.get(call.name)
    if tool is None:
        return "error: unknown tool"
    elif call.error:
        return f"error: bad tool arguments: {call.error}"
    else:
        tool.print_args(call)
        try:
            result = tool.execute(call.arguments)
        except Exception as e:      # a tool that raises must not stop the loop:
            result = f"error: {e}"  # errors are strings the model can react to
        if SHOW_TOOL_OUTPUT:
            print(FORMAT_TOOL(result))
        return result

