from .base import Command
from .exit import exit_command
from .resume import resume_command

def _help():
    width = max(len(cmd.name) for cmd in COMMANDS) + 4
    for cmd in COMMANDS:
        print(f"{cmd.name:<{width}}{cmd.description}")

help_command = Command(
    name="/help",
    description="Show this help message.",
    fn=_help,
)

COMMANDS = [
    resume_command,
    exit_command,
    help_command,
]

_REGISTRY = {c.name: c for c in COMMANDS}

def register(command):
    """Add a command at runtime, keeping the list and dispatch map in sync.

    Both are updated in place: _help() reads COMMANDS as a module global, so
    rebinding the name here would leave it rendering the original list.
    """
    if command.name in _REGISTRY:
        raise ValueError(f"command already registered: {command.name}")
    COMMANDS.append(command)
    _REGISTRY[command.name] = command

def run_command(args: list[str]):
    cmd = _REGISTRY.get(args[0])
    if cmd is None:
        print(f"Invalid command.")
        return
    cmd.run(args[1:])

