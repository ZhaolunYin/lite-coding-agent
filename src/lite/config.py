import os
import sys
from .color import dim, yellow, cyan, red, magenta
from .setup import first_time_setup
import tomllib

config_path = os.path.expanduser("~/.config/lite/config.toml")
plugin_dir = os.path.expanduser("~/.config/lite/plugins")

def _load():
    with open(config_path, "rb") as f:
        return tomllib.load(f)

try:
    config = _load()
except FileNotFoundError:
    first_time_setup(config_path)      # writes the file, or exits if the user cancels
    config = _load()

server = config.get("server", {})
BASE = server.get("base")
MODEL = server.get("model")
KEY = server.get("key", "dummy")
MAX_CONTEXT = server.get("context", 32768)


missing = [name for name, value in (("base", BASE), ("model", MODEL)) if not value]
if missing:
    sys.exit(f"error: missing required config {', '.join(missing)} in [{config_path}] [server]")

display = config.get("display", {})
SHOW_REASONING = display.get("show_reasoning", False)   # display model reasoning tokens
SHOW_TOOL_OUTPUT = display.get("show_tool_output", False)   # display tool output

prompts = config.get("prompts", {})
SYSTEM_APPEND = prompts.get("system_append", "")      # text appended to the system prompt
COMPACT_APPEND = prompts.get("compact_append", "")    # text appended to the compaction prompt

tools = config.get("tools", {})

MAX_TOOL_ITERATIONS = tools.get("max_iterations", 250)
TOOL_TIMEOUT = tools.get("timeout", 240)
MAX_OUTPUT = tools.get("max_output", 524288)

plugins = config.get("plugins", {})
PLUGIN_FILES = plugins.get("files", [])   # .py filenames inside plugin_dir, e.g. "greet.py"
if not isinstance(PLUGIN_FILES, list) or not all(isinstance(f, str) for f in PLUGIN_FILES):
    sys.exit(f"error: [plugins] files must be a list of .py filenames in [{config_path}]")

FORMAT_THINK = dim
FORMAT_TOOL  = yellow
FORMAT_COMPACT = magenta
FORMAT_INPUT = cyan
FORMAT_ERROR = red
