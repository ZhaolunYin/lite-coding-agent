from .base import Command
import sys

def _exit():
    sys.exit()

exit_command = Command(
    name = "/exit",
    description="Exit.",
    fn=_exit,
)
