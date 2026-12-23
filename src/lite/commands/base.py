from dataclasses import dataclass
from typing import Callable
import inspect

@dataclass
class Command:
    name: str
    description: str
    fn: Callable

    def run(self, args: list):
        # Only pass arguments to commands that accept them,
        # so zero-arg commands can be defined as plain `def fn():`
        if len(inspect.signature(self.fn).parameters) == 0:
            self.fn()
        else:
            self.fn(args)
