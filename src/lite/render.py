"""Printing for a streamed assistant turn.

The renderer owns everything that reaches the terminal while a turn streams:
reasoning tokens dimmed under a single "[Reasoning]" header, and the answer
pushed through MarkdownRenderer as its lines arrive. Callers only hand it the
events; they never print the turn themselves.
"""
from .config import SHOW_REASONING, FORMAT_THINK
from .markdown import MarkdownRenderer

class TurnRenderer:
    """Feed a turn in with reasoning()/content() as tokens arrive; close it with done()."""

    def __init__(self):
        self._markdown = MarkdownRenderer()   # line-buffered markdown rendering of the answer
        self._was_reasoning = False

    def reasoning(self, text):
        """Print one thinking token, headed by [Reasoning] once per reasoning run."""
        if not SHOW_REASONING:
            return
        if not self._was_reasoning:
            print(FORMAT_THINK("\n[Reasoning]"))
        print(FORMAT_THINK(text), end="", flush=True)
        self._was_reasoning = True

    def content(self, text):
        """Print part of the answer, separating it from reasoning that came before."""
        if self._was_reasoning:
            print("\n")
        self._markdown.feed(text)
        self._was_reasoning = False

    def done(self):
        """Close the turn: print the trailing partial line, if any."""
        self._markdown.flush()
        if not self._was_reasoning:
            print()                 # ensure the next output starts on a fresh line