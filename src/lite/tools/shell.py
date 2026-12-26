import subprocess
from ..config import TOOL_TIMEOUT, MAX_OUTPUT
from .base import Tool

def _shell(args):
    cmd = args.get("command")
    if not isinstance(cmd, str):
        return "error: tool arguments missing 'command'"   # errors are data for the model
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT,
            stdin=subprocess.DEVNULL
        )
        out = p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        out = f"error: timed out after {TOOL_TIMEOUT}s"
    except Exception as e:
        out = f"error: {e}"
    if len(out) > MAX_OUTPUT: # keep head and tail of huge output
        half = MAX_OUTPUT // 2
        out = out[:half] + "\n[truncated]\n" + out[-half:]
    return out or "(no output)"

shell_tool = Tool(
    name="shell",
    description="Run a shell command and return its output.",
    parameters={"command": {"type": "string"}},
    fn=_shell,
)
