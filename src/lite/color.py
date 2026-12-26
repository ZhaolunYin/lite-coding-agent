import sys
import os

def _supports_color():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ

COLOR = _supports_color()

def _wrap(code, text):
    # Wrap `text` in an ANSI escape sequence when color is enabled.
    return f"\033[{code}m{text}\033[0m" if COLOR else text

# RGB colors
def red(text):      return _wrap("31", text)   # errors, interrupts and other FORMAT_ERROR lines
                                               # `-` lines of an edit diff (tools/edit.py)
def green(text):    return _wrap("32", text)   # `+` lines of an edit diff
                                               # assistant role label in session history
def blue(text):     return _wrap("34", text)   # inline code spans and bare URLs in markdown

def white(text):    return _wrap("37", text)   # role label for a role with no color of its own
def black(text):    return _wrap("30", text)   # unused: black text is invisible on a dark terminal

# CMY colors
def yellow(text):   return _wrap("33", text)   # tool calls and results (FORMAT_TOOL)
                                               # ordered-list markers, tool role label
def cyan(text):     return _wrap("36", text)   # the `|> ` prompt (FORMAT_INPUT)
                                               # markdown headings/bullets, setup question labels
def magenta(text):  return _wrap("35", text)   # the [Compacted] marker (FORMAT_COMPACT)

def dim(text):      return _wrap("2", text)    # reasoning tokens (FORMAT_THINK)
                                               # markdown code blocks, italics, rules, hints
def bold(text):     return _wrap("1", text)    # markdown bold, headings, table headers, link labels

def style_stream_prefix(text):
    # Reasoning tokens stream with a dim "[thinking]" style prefix.
    return dim(text)
