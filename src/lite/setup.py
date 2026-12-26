"""First-run setup: asks the user for the config values and writes the file."""
import os
import sys
from .color import cyan, dim, green, yellow, bold

DEFAULT_BASE = "http://localhost:8000/v1"   # shown as the Enter-default for the base URL
DEFAULT_CONTEXT = 32768                     # shown as the Enter-default for the context limit

def _ask(label, hint=None):
    """One question; returns the stripped answer, empty when the user just presses Enter."""
    note = dim(f" [{hint}]") if hint is not None else ""
    try:
        return input(f"{cyan(label)}{note}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        sys.exit("error: setup cancelled -- create the config file by hand (see the README) and run lite again")

def _ask_required(label):
    """Ask until the answer is non-empty, for keys with no sensible default."""
    while True:
        answer = _ask(label)
        if answer:
            return answer
        print(yellow("  this one is required"))

def _ask_context(label):
    """Ask for a token count; a blank answer omits the key so the default applies."""
    while True:
        answer = _ask(label, DEFAULT_CONTEXT)
        if not answer:
            return None
        if answer.isdigit() and int(answer) > 0:
            return int(answer)
        print(yellow("  expected a whole number of tokens"))

def _toml_string(value):
    # Escape a value as a TOML basic string.
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

def write_config(path, base, model, key, context):
    """Write the config file, leaving out the keys the user did not set."""
    lines = ["[server]",
             f"base = {_toml_string(base)}",
             f"model = {_toml_string(model)}"]
    if key:
        lines.append(f"key = {_toml_string(key)}")
    if context is not None:
        lines.append(f"context = {context}")

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.chmod(path, 0o600)           # the file may hold the API key

def first_time_setup(path):
    print(f"\n{bold('First run:')} no config file at {dim(path)}")
    print(dim("Values in [brackets] are the defaults; press Enter to keep them.\n"))

    base = _ask("API base URL", DEFAULT_BASE) or DEFAULT_BASE
    model = _ask_required("Model name")
    key = _ask('API key (blank to use "dummy")')
    context = _ask_context("Context window in tokens")

    write_config(path, base, model, key, context)
    print(f"\n{green('Wrote')} {dim(path)}")
    print(dim("Edit it any time for the rest of the settings (tool limits, reasoning, prompt appends)."))