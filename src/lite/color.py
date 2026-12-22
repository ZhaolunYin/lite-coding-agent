import sys
import os

def _supports_color():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ

COLOR = _supports_color()

def _wrap(code, text):
    # Wrap `text` in an ANSI escape sequence when color is enabled.
    return f"\033[{code}m{text}\033[0m" if COLOR else text

def dim(text):      return _wrap("2", text)    # faint gray, used for reasoning
def yellow(text):   return _wrap("33", text)   # yellow for tool calls
def magenta(text):  return _wrap("35", text)   # cyan, used for prompts
def cyan(text):     return _wrap("36", text)   # cyan, used for prompts
def red(text):      return _wrap("31", text)   # red, used for errors
def green(text):    return _wrap("32", text)   # green, used for added lines

def style_stream_prefix(text):
    # Reasoning tokens stream with a dim "[thinking]" style prefix.
    return dim(text)
