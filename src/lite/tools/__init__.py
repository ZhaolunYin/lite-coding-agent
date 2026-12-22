from .shell import shell_tool
from .read import read_tool
from .write import write_tool
from .edit import edit_tool
from .base import format_arguments

TOOLS = [
    shell_tool,
    read_tool,
    write_tool,
    edit_tool,
]

TOOLS_JSON = [t.to_schema() for t in TOOLS]

_REGISTRY = {t.name: t for t in TOOLS}

def run_tool(call):
    tool = _REGISTRY.get(call.name)
    return tool.execute(call.arguments) if tool else "error: unknown tool"
