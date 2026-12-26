import sys
import os

def _supports_color():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ

COLOR = _supports_color()

def _wrap(code, text):
    # Wrap `text` in an ANSI escape sequence when color is enabled.
    return f"\033[{code}m{text}\033[0m" if COLOR else text

# RGB colors
def red(text):      return _wrap("31", text)
def green(text):    return _wrap("32", text)
def blue(text):     return _wrap("34", text)

def white(text):    return _wrap("37", text)
def black(text):    return _wrap("30", text)

# CMY colors
def yellow(text):   return _wrap("33", text)
def cyan(text):     return _wrap("36", text)
def magenta(text):  return _wrap("35", text)

def dim(text):      return _wrap("2", text)
def bold(text):     return _wrap("1", text)

def style_stream_prefix(text):
    # Reasoning tokens stream with a dim "[thinking]" style prefix.
    return dim(text)
