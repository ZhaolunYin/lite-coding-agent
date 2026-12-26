"""Terminal markdown renderer for streamed assistant output.

The renderer is line-buffered: tokens are fed in as they arrive, but each
line is only printed once its newline has been seen (so inline markers
that span tokens are never rendered half-finished). Whatever remains in
the buffer at the end of the turn is printed by flush().

Tables are the exception to line-at-a-time printing: column widths depend on
the widest cell, so the lines of a table are held back and printed together
once the table ends. Lines that merely contain a `|` are released as soon as
they turn out not to be part of a table.

Supported: headings, bold, italic, bold-italic, strikethrough, inline code,
fenced code blocks, links, tables, unordered/ordered lists, blockquotes,
horizontal rules. Everything else passes through untouched.
"""
import re
import unicodedata
from .color import bold, cyan, dim, yellow, blue

_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})")   # a fence may be indented at most 3 spaces
_HEADING = re.compile(r"^(#{1,6})\s+(.*)")
_BULLET = re.compile(r"^(\s*)([-*+])(\s+)(.*)")
_ORDERED = re.compile(r"^(\s*)(\d+[.)])(\s+)(.*)")
_QUOTE = re.compile(r"^(\s*>)(\s?)(.*)")
_HRULE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
_RULE_HR = "\u2500"   # drawn as a solid rule rather than a row of dashes

# Tables
_TABLE_SEP = "  "                          # gutter between columns
_TABLE_ALIGN = re.compile(r"^:?-+:?$")     # one cell of the delimiter row
_ANSI = re.compile(r"\033\[[0-9;]*m")      # to measure rendered, not escape, width

# Inline constructs; alternation order matters: longer/delimited forms
# (***bold italic**, **bold**, ~~strike~~) must be tried before their shorter
# siblings. The `_` forms are additionally restricted to whitespace/line
# boundaries: without that, identifiers and paths in ordinary prose
# (snake_case_name, __init__.py) get picked apart as emphasis.
_W = r"(?<!\S)"    # start of line or preceded by whitespace
_Wz = r"(?!\S)"    # end of line or followed by whitespace
_INLINE = re.compile(
    r"(?P<code>`[^`\n]+`)"
    r"|(?P<link>\[[^\]\n]*\]\([^)\s]+(?: [^)]*)?\))"
    r"|(?P<bolditalic>\*\*\*[^*\n]+\*\*\*|" + _W + r"__[^_\n]+__" + _Wz + r")"
    r"|(?P<bold>\*\*[^*\n]+\*\*|" + _W + r"__[^_\n]+__" + _Wz + r")"
    r"|(?P<strike>~~[^~\n]+~~)"
    r"|(?P<italic>\*[^*\n]+\*|" + _W + r"_[^_\n]+_" + _Wz + r")"
)

def _render_inline(text):
    """Apply inline formatting (code, links, emphasis) to a single line."""
    def repl(m):
        if m.lastgroup == "code":
            return blue(m.group())
        if m.lastgroup == "link":
            return underline_url(m.group())
        if m.lastgroup == "bolditalic":
            return bold(dim(m.group()[3:-3]))
        if m.lastgroup == "bold":
            return bold(m.group()[2:-2])
        if m.lastgroup == "strike":
            return dim(m.group()[2:-2])   # terminals lack strikethrough; dim instead
        if m.lastgroup == "italic":
            return dim(m.group()[1:-1])
        return m.group()
    return _INLINE.sub(repl, text)

def underline_url(text):
    # [label](url): bold the label, dim the destination.
    m = re.match(r"\[([^\]]*)\]\(([^)]*)\)", text)
    if not m:
        return text
    label, url = m.groups()
    # An empty label carries no information: show just the destination.
    return f"{bold(label)}{dim('(' + url + ')')}" if label else blue(url)

def _split_row(line):
    """Split a table row into cells; a backslash-escaped pipe is literal."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]

def _display_width(text):
    """Width of `text` on screen: escapes take no room, wide chars count double."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1
               for ch in _ANSI.sub("", text))

def _pad(text, width, align):
    """Pad `text` out to `width` columns, aligned per the delimiter row."""
    fill = " " * max(0, width - _display_width(text))
    if align == "right":
        return fill + text
    if align == "center":
        left = len(fill) // 2
        return " " * left + text + fill[:len(fill) - left]
    return text + fill

def _table_lines(rows):
    """Render `rows` as an aligned table, or return None if they are not one.

    A table is a header row over a delimiter row whose cells are all `---`,
    `:---`, `---:` or `:---:`, with as many cells as the header has.
    """
    if len(rows) < 2:
        return None
    # A line that already means something else (a list item, quote, heading...)
    # cannot be a table header, even if it contains a pipe.
    if any(p.match(rows[0]) for p in (_FENCE, _HEADING, _BULLET, _ORDERED, _QUOTE, _HRULE)):
        return None
    aligns = []
    for cell in _split_row(rows[1]):
        if not _TABLE_ALIGN.match(cell):
            return None
        centered, right = cell.startswith(":"), cell.endswith(":")
        aligns.append("center" if centered and right else "right" if right else "left")
    if not aligns:
        return None

    cells = [_split_row(r) for r in rows]
    if len(cells[0]) != len(aligns):        # header/delimiter width mismatch
        return None
    cells = [row[:len(aligns)] + [""] * (len(aligns) - len(row)) for row in cells]
    rendered = [[_render_inline(c) for c in row] for row in cells]
    header, data = rendered[0], rendered[2:]   # rows[1] is the delimiter itself
    widths = [max(_display_width(r[i]) for r in [header, *data])
              for i in range(len(aligns))]

    def line(row):
        cells = (_pad(c, w, a) for c, w, a in zip(row, widths, aligns))
        return _TABLE_SEP.join(cells).rstrip()

    out = [bold(line(header)),
           dim(_TABLE_SEP.join(_RULE_HR * w for w in widths))]
    out += [line(row) for row in data]
    return out

class MarkdownRenderer:
    """Feed streamed markdown in with feed(); close the turn with flush()."""

    def __init__(self):
        self._buffer = ""
        self._fence = None    # the fence marker (``` or ~~~) when inside a code block
        self._block = []      # consecutive lines held back as possible table rows

    def feed(self, text):
        """Add tokens; print every complete line as soon as it arrives."""
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            # A stray \r (CRLF input) would send the cursor back to column 0
            # and make the next line overwrite this one.
            self._line(line.rstrip("\r"))

    def flush(self):
        """Print any trailing partial line and reset state at end of turn."""
        if self._buffer:
            self._line(self._buffer)
            self._buffer = ""
        self._flush_block()
        self._fence = None

    def _line(self, line):
        """Print one line, unless it might still turn out to be a table row."""
        if self._fence is None and "|" in line and line.strip():
            self._block.append(line)
            return
        self._flush_block()
        print(self._render_line(line))

    def _flush_block(self):
        """Release the held lines: as a table if they form one, else verbatim."""
        if not self._block:
            return
        block, self._block = self._block, []
        table = _table_lines(block)
        if table is None:
            for line in block:
                print(self._render_line(line))
            return
        for line in table:
            print(line)

    def _render_line(self, line):
        # --- fenced code blocks: verbatim, dimmed, no inline processing -----
        fence = _FENCE.match(line)
        if fence:
            marker = fence.group(2)
            if self._fence is None:
                self._fence = marker
                return dim(line)
            if marker[0] == self._fence[0] and len(marker) >= len(self._fence):
                self._fence = None
                return dim(line)
        if self._fence is not None:
            return dim(line)

        # --- block-level constructs -----------------------------------------
        if _HRULE.match(line):
            return dim(_RULE_HR * 40)
        heading = _HEADING.match(line)
        if heading:
            return bold(cyan(heading.group(2)))
        quote = _QUOTE.match(line)
        if quote:
            marker, space, rest = quote.groups()
            return dim(marker + space) + _render_inline(rest)
        bullet = _BULLET.match(line)
        if bullet:
            indent, marker, space, rest = bullet.groups()
            return f"{indent}{cyan(marker)}{space}{_render_inline(rest)}"
        ordered = _ORDERED.match(line)
        if ordered:
            indent, marker, space, rest = ordered.groups()
            return f"{indent}{yellow(marker)}{space}{_render_inline(rest)}"

        # --- plain paragraph line --------------------------------------------
        return _render_inline(line)
