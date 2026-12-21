#!/usr/bin/env python3
"""
Minimal agent harness.

The assistant's answer is rendered as Markdown (headings, lists, tables,
code fences, inline emphasis, links) using ANSI escapes -- no third-party
libraries are used.

Env vars (all optional):
  HARNESS_URL    - OpenAI-compatible base URL   (default: http://192.168.1.11:2001/v1)
  HARNESS_MODEL  - model name                   (default: Qwen4-35B-A3B)
  HARNESS_KEY    - API key                      (default: dummy)
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE = os.environ.get("HARNESS_URL", "http://192.168.1.11:2001/v1")   # API base URL
MODEL = os.environ.get("HARNESS_MODEL", "Qwen4-35B-A3B")              # model to talk to
KEY = os.environ.get("HARNESS_KEY", "dummy")                          # bearer token

MAX_TOOL_ITERATIONS = 250   # safety cap on tool-call rounds per user turn
TOOL_TIMEOUT = 240          # seconds a single shell command may run
MAX_OUTPUT = 524288         # max tool output chars kept (head + tail)

# ---------------------------------------------------------------------------
# ANSI formatting helpers (disabled when not a TTY or NO_COLOR is set)
# ---------------------------------------------------------------------------

def _supports_color():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ

COLOR = _supports_color()

def _wrap(code, text):
    # Wrap `text` in an ANSI escape sequence when color is enabled.
    return f"\033[{code}m{text}\033[0m" if COLOR else text

def dim(text):      return _wrap("2", text)    # faint gray, used for reasoning
def bold(text):     return _wrap("1", text)    # bold, used for labels
def yellow(text):   return _wrap("33", text)   # yellow for tool calls
def cyan(text):     return _wrap("36", text)   # cyan, used for prompts
def red(text):      return _wrap("31", text)   # red, used for errors

def style_stream_prefix(text):
    # Reasoning tokens stream with a dim "[thinking]" style prefix.
    return dim(text)

# ---------------------------------------------------------------------------
# Minimal Markdown -> ANSI renderer (standard library only)
#
# Works incrementally: complete lines are rendered as they stream in; only
# the trailing incomplete line and table blocks are held back briefly.
# ---------------------------------------------------------------------------

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")

def _vislen(s):
    # Length of `s` ignoring ANSI escape sequences (for table alignment).
    return len(_ANSI_RE.sub("", s))

# Inline token patterns, tried in priority order at the current position.
_INLINE_PATTERNS = [
    ("code",       re.compile(r"`+[^`]+`+")),
    ("link",       re.compile(r"\[([^\]]*)\]\(([^)\s]*)(?:\s+[^)]*)?\)")),
    ("bolditalic", re.compile(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*")),
    ("bold",       re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")),
    ("boldu",      re.compile(r"__(?=\S)(.+?)(?<=\S)__")),
    ("italic",     re.compile(r"\*(?=\S)(.+?)(?<=\S)\*")),
    ("italicu",    re.compile(r"(?<![\w])_(?=\S)(.+?)(?<=\S)_(?![\w])")),
    ("strike",     re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")),
    ("url",        re.compile(r"https?://[^\s<>\"')\]]+")),
]

def render_inline(text):
    """Convert inline markdown (code, emphasis, strike, links, URLs) to ANSI."""
    out = []
    i, n = 0, len(text)
    while i < n:
        best = None
        for name, rx in _INLINE_PATTERNS:          # earliest match wins; ties -> priority order
            m = rx.match(text, i)
            if m and (best is None or m.start() < best[0].start()):
                best = (m, name)
        if best is None:
            out.append(text[i])
            i += 1
            continue
        m, name = best
        if name == "code":
            out.append(_wrap("35", m.group(0)))                     # magenta, verbatim inside
        elif name == "bold":
            out.append(_wrap("1", render_inline(m.group(1))))
        elif name == "boldu":
            out.append(_wrap("1", render_inline(m.group(1))))
        elif name == "italic":
            out.append(_wrap("3", render_inline(m.group(1))))
        elif name == "italicu":
            out.append(_wrap("3", render_inline(m.group(1))))
        elif name == "bolditalic":
            out.append(_wrap("1;3", render_inline(m.group(1))))
        elif name == "strike":
            out.append(_wrap("9", render_inline(m.group(1))))
        elif name == "link":
            label, url = m.group(1), m.group(2)
            if COLOR:
                out.append(f"\033[4;36m{render_inline(label)}\033[0m \033[2m({url})\033[0m")
            else:
                out.append(render_inline(label))
        else:  # bare URL
            out.append(_wrap("4;36", m.group(0)))
        i = m.end()
    return "".join(out)

class MarkdownRenderer:
    """Line-oriented Markdown renderer fed with streamed text chunks."""

    _FENCE     = re.compile(r"^(\s{0,3})(`{3,}|~{3,})(.*)$")
    _HEADING   = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
    _HRULE     = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
    _QUOTE     = re.compile(r"^((?:[ \t]*>)+)(.*)$")
    _ULIST     = re.compile(r"^([ \t]*)([-*+])[ \t]+(.*)$")
    _OLIST     = re.compile(r"^([ \t]*)(\d{1,9})[.)][ \t]+(.*)$")
    _TSEP_CELL = re.compile(r"^:?-+:?$")
    _HEADING_CODES = {1: "1;36", 2: "1;34", 3: "1", 4: "1", 5: "2;1", 6: "2"}

    def __init__(self, out=None):
        self._out = out or sys.stdout
        self._buf = ""            # trailing (incomplete) line
        self._in_fence = False    # inside a ``` / ~~~ block?
        self._fence_char = ""
        self._fence_len = 0
        self._table = []          # buffered pipe-table candidate lines

    # -- public API -------------------------------------------------------

    def feed(self, text):
        """Feed a chunk of streamed markdown text."""
        self._buf += text
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self._line(line.rstrip("\r"))

    def end(self):
        """Flush anything still buffered once the stream is complete."""
        if self._buf:
            self._line(self._buf.rstrip("\r"))
            self._buf = ""
        self._flush_table()
        self._in_fence = False   # unclosed fence: just stop treating as verbatim
        self._out.flush()

    # -- block level --------------------------------------------------------

    def _line(self, line):
        # --- fenced code blocks: verbatim, no inline parsing ---
        if self._in_fence:
            m = self._FENCE.match(line)
            if (m and m.group(2)[0] == self._fence_char
                    and len(m.group(2)) >= self._fence_len and not m.group(3).strip()):
                self._in_fence = False
            self._print(dim(line))
            return

        # opening fence?
        m = self._FENCE.match(line)
        if m:
            marker, info = m.group(2), m.group(3).strip()
            if marker[0] == "~" or (marker[0] == "`" and "`" not in info):
                self._flush_table()
                self._in_fence = True
                self._fence_char = marker[0]
                self._fence_len = len(marker)
                self._print(dim(line))
                return

        # pipe-table candidates are buffered until the block ends
        if "|" in line:
            self._table.append(line)
            return
        self._flush_table()

        # --- everything else, line by line ---
        if not line.strip():
            self._print("")
            return

        m = self._HEADING.match(line)
        if m:
            self._print(_wrap(self._HEADING_CODES[len(m.group(1))], render_inline(m.group(2))))
            return

        if self._HRULE.match(line):
            self._print(dim("─" * 48))
            return

        m = self._QUOTE.match(line)
        if m:
            depth = m.group(1).count(">")
            self._print(dim("│ " * depth) + render_inline(m.group(2)))
            return

        m = self._ULIST.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4))
            self._print(" " * indent + _wrap("36", "•") + " " + render_inline(m.group(3)))
            return

        m = self._OLIST.match(line)
        if m:
            self._print(" " * len(m.group(1).expandtabs(4)) + m.group(2) + ". " + render_inline(m.group(3)))
            return

        self._print(render_inline(line))

    # -- tables -------------------------------------------------------------

    def _flush_table(self):
        rows, self._table = self._table, []
        if not rows:
            return
        if (len(rows) >= 2 and "|" in rows[1]
                and all(self._TSEP_CELL.match(c) for c in self._split_row(rows[1]))):
            self._print_table(rows)
        else:
            for r in rows:                        # not a real table: plain text
                self._print(render_inline(r))

    @staticmethod
    def _split_row(line):
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|") and not s.endswith("\\|"):
            s = s[:-1]
        return [c.strip() for c in s.split("|")]

    def _print_table(self, rows):
        ncols = len(self._split_row(rows[1]))
        def norm(cells):
            return [cells[i] if i < len(cells) else "" for i in range(ncols)]
        header = norm(self._split_row(rows[0]))
        seps = self._split_row(rows[1])
        body = [norm(self._split_row(r)) for r in rows[2:]]
        align = []
        for s in seps:
            l, r = s.startswith(":"), s.endswith(":")
            align.append("c" if l and r else "r" if r else "l")
        cells = [[render_inline(c) for c in row] for row in [header] + body]
        widths = [max(_vislen(row[i]) for row in cells) for i in range(ncols)]

        def fmt(row, strong=False):
            parts = []
            for i, cell in enumerate(row):
                pad = widths[i] - _vislen(cell)
                if align[i] == "l":
                    parts.append(cell + " " * pad)
                elif align[i] == "r":
                    parts.append(" " * pad + cell)
                else:
                    parts.append(" " * (pad // 2) + cell + " " * (pad - pad // 2))
            line = "│ " + " │ ".join(parts) + " │"
            self._print(bold(line) if strong else line)

        fmt(header, strong=True)
        self._print(dim("├" + "┼".join("─" * (w + 2) for w in widths) + "┤"))
        for row in body:
            fmt(row)

    def _print(self, text):
        print(text, file=self._out)

# ---------------------------------------------------------------------------
# Tool definitions sent to the model
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Run a shell command and return its output.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"}
                },
                "required": ["command"]
            }
        }
    }
]

# ---------------------------------------------------------------------------
# Streaming chat request
# ---------------------------------------------------------------------------

def stream_chat(messages):
    """
    Call the chat completion endpoint with stream=true.

    Returns the fully assembled message dict (to append to history).
    Yields events internally as ("reasoning"|"content"|"done", ...) tuples.

    Reasoning is echoed live in dim style while streaming; visible answer
    tokens are fed to a Markdown renderer so the answer prints formatted.
    """
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "stream": True,          # ask the server for SSE token streaming
    }).encode()

    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if KEY:
        headers["Authorization"] = f"Bearer {KEY}"

    req = urllib.request.Request(f"{BASE}/chat/completions", data=body, headers=headers)

    # Accumulators for the final assembled message.
    content_parts = []      # visible answer text chunks
    reasoning_parts = []    # thinking tokens (field varies by server)
    tool_calls = {}         # index -> partially assembled tool call
    md = MarkdownRenderer() # incremental markdown renderer for the answer

    with urllib.request.urlopen(req, timeout=600) as r:
        was_reasoning = False
        for raw in r:                          # iterate SSE lines as they arrive
            line = raw.decode("utf-8").strip()
            if not line or not line.startswith("data:"):
                continue                       # skip blank lines and SSE comments
            payload = line[len("data:"):].strip()
            if payload == "[DONE]":
                break                          # end of the event stream
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue                       # ignore malformed keep-alive frames
            choices = chunk.get("choices") or [{}]   # some servers send empty choices (e.g. usage-only frames)
            choice = choices[0]
            delta = choice.get("delta") or {}

            # --- thinking / reasoning tokens -------------------------------
            # Different servers name this field differently; try them all.
            reasoning = (delta.get("reasoning_content")
                         or delta.get("reasoning")
                         or delta.get("thinking"))
            if reasoning:
                if not was_reasoning:
                    print(style_stream_prefix("\n[Reasoning]"))
                reasoning_parts.append(reasoning)
                print(style_stream_prefix(reasoning), end="", flush=True)
                was_reasoning = True

            # --- visible answer tokens (rendered as markdown) --------------
            content = delta.get("content")
            if content:
                if was_reasoning:
                    print("\n")
                content_parts.append(content)
                md.feed(content)               # rendered line-by-line as it arrives
                was_reasoning = False

            # --- tool call deltas (arguments arrive in fragments) ----------
            for tc_delta in delta.get("tool_calls") or []:
                idx = tc_delta.get("index", 0)
                slot = tool_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc_delta.get("id"):
                    slot["id"] = tc_delta["id"]                    # call id (first fragment)
                fn = tc_delta.get("function", {})
                if fn.get("name"):
                    slot["name"] += fn["name"]                     # function name
                if fn.get("arguments"):
                    slot["arguments"] += fn["arguments"]           # JSON args, fragment by fragment

    # Flush any trailing incomplete line, then start the next output on a fresh line
    md.end()
    print()

    # Assemble the final assistant message exactly as the non-streaming API would return it.
    reply = {"role": "assistant", "content": "".join(content_parts) or None}
    if reasoning_parts:
        reply["reasoning_content"] = "".join(reasoning_parts)
    if tool_calls:
        reply["tool_calls"] = [
            {"id": tc["id"],
             "type": "function",
             "function": {"name": tc["name"], "arguments": tc["arguments"]}}
            for _, tc in sorted(tool_calls.items())
        ]
    return reply

# ---------------------------------------------------------------------------
# Tool execution
# ---------------------------------------------------------------------------

def get_tool_args(call):
    fn = call["function"]
    args = json.loads(fn["arguments"])
    cmd = args["command"]
    return cmd

def run_tool(call):
    fn = call["function"]
    try:
        cmd = get_tool_args(call)
    except Exception as e:
        return f"error: bad tool arguments: {e}"      # errors are data for the model
    match fn["name"]:
        case "shell":
            try:
                p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                                   timeout=TOOL_TIMEOUT, stdin=subprocess.DEVNULL)
                out = p.stdout + p.stderr
            except subprocess.TimeoutExpired:
                out = f"error: timed out after {TOOL_TIMEOUT}s"
            if len(out) > MAX_OUTPUT: # keep head and tail of huge output
                half = MAX_OUTPUT // 2
                out = out[:half] + "\n[truncated]\n" + out[-half:]
            return out or "(no output)"
        case _:
            return "error: unknown tool"

def main():
    messages = [
        {
            "role": "system",
            "content": f"You are a helpful coding assistant."
        }
    ]
    while True:
        try:
            user_input = input(f"\n{cyan('> ')}")           # read the next user prompt
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input.strip():
            continue
        messages.append({"role": "user", "content": user_input})   # record the user turn in history
        try:
            for _ in range(MAX_TOOL_ITERATIONS):               # max tool iterations per turn
                reply = stream_chat(messages)
                messages.append(reply)                         # keep assistant turn in history
                calls = reply.get("tool_calls")
                if not calls:
                    # No tool calls: the answer already streamed live; nothing more to print.
                    break
                for call in calls:
                    print(yellow(f"\n[{call['function']['name']}] $ {get_tool_args(call)}"))
                    result = run_tool(call)
                    print(yellow(result))
                    messages.append({"role": "tool",             # feed result back to the model
                                     "tool_call_id": call["id"],
                                     "content": result})
            else:
                print(red("[stopped: too many tool iterations]"))
        except KeyboardInterrupt:
            print(red("\n[interrupted]"))
            break
        except urllib.error.URLError as e:
            print(red(f"[error: could not reach server: {e}]"))

if __name__ == "__main__":
    main()
