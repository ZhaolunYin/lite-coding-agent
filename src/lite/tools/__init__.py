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

def run_tool(call) -> str:
    tool = _REGISTRY.get(call.name)
    if tool is None:
        return "error: unknown tool"
    elif call.error:
        return f"error: bad tool arguments: {call.error}"
    else:
        tool.print_args(call)
        result = tool.execute(call.arguments)
        if SHOW_TOOL_OUTPUT:
            print(FORMAT_TOOL(result))
        return result

