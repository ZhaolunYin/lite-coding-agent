# lite coding agent

A minimal terminal coding assistant. `lite` talks to any OpenAI-compatible chat
API, streams the model's replies (including reasoning tokens) live in your
terminal, and lets it run tools — shell commands and file reads/writes/edits — in a
loop until it has an answer.

Pure Python standard library: no third-party dependencies.

## Features

- **Streaming chat** over SSE against any OpenAI-compatible `/chat/completions` endpoint
- **Live tool loop** — tool calls are printed as they happen, and their results
  too when `show_tool_output` is on
- **Built-in tools**: `shell`, `read` (numbered output), `write`, `edit`
- **Reasoning token support** — handles `reasoning_content` / `reasoning` / `thinking` fields
- **Automatic context compaction** — when prompt tokens exceed the configured
  limit, the history is summarized into a checkpoint and replaced
- **Sessions** — history is saved per directory and can be resumed with `-r`
- **Colored output** — respects `NO_COLOR` and non-TTY stdout
- **Plugins** — add tools and commands from `~/.config/lite/plugins/`
- **Config-driven** — one flag (`-r`/`--resume`); everything else lives in the
  config file
- **First-run setup** — when the config file is missing, `lite` asks for the server
  details and writes it for you

## Requirements

- Python 3.14+
- An OpenAI-compatible API server (e.g. vLLM, llama.cpp, Ollama, or any hosted provider)

## Configuration

`lite` reads its config from `~/.config/lite/config.toml` at startup. When that file does not
exist, the first run starts a short setup that asks for the values it cannot guess and
writes the file:

```
First run: no config file at ~/.config/lite/config.toml
Values in [brackets] are the defaults; press Enter to keep them.

API base URL [http://localhost:8000/v1]:
Model name:
API key (blank to use "dummy"):
Context window in tokens [32768]:

Wrote ~/.config/lite/config.toml
```

Keys left blank are omitted from the file, so the defaults below apply. `Ctrl-C` or
`Ctrl-D` cancels the setup and writes nothing. You can also create the file yourself
before the first run instead:

```sh
mkdir -p ~/.config/lite && $EDITOR ~/.config/lite/config.toml
```

```toml
[server]
base = "http://localhost:8000/v1"   # required: API base URL
model = "your-model-name"           # required: model name
key = "optional-api-key"            # optional bearer token (defaults to "dummy")
context = 32768                     # optional: prompt token limit that triggers compaction

[display]
show_reasoning = false              # optional: stream reasoning tokens (defaults to false)
show_tool_output = false            # optional: print tool results under the call (defaults to false)

[tools]
max_iterations = 250                # optional: max tool calls per turn
timeout = 240                       # optional: shell timeout in seconds
max_output = 524288                 # optional: max tool output bytes before truncation

[prompts]
system_append = ""                  # optional: text appended verbatim to the system prompt
compact_append = ""                 # optional: text appended verbatim to the compaction prompt

[plugins]
files = []                          # optional: .py filenames in ~/.config/lite/plugins/ to load
```

The `system_append` and `compact_append` strings are joined onto the built-in
system and compaction prompts when set, so you can add project-specific or
task-specific instructions without editing `prompts.py`. Empty or omitted
values are ignored.

`base` and `model` are required; `lite` exits with an error naming the missing
keys if either is absent.

> Note: when `key` is omitted, `lite` still sends an `Authorization: Bearer dummy`
> header. Servers that reject unknown credentials should be given an explicit
> `key`, even if it is unused.
>
> Note: `context` must be an integer. A quoted value (`"32768"`) will make the
> compaction check raise a `TypeError`.

## Installation

### With pip

```sh
pip install .
```

### With Nix

```sh
nix run .#            # run directly from this flake
nix build             # build the package
```

The flake provides `lite` as a `buildPythonApplication` on `x86_64-linux`.

## Usage

```sh
lite
```

Then type prompts at the `|>` prompt:

```
|> fix the failing test in test_main.py
|> what does src/lite/config.py do?
```

- Reasoning tokens are hidden by default; set `show_reasoning = true` under
  `[display]` to stream them in dim gray under a `[Reasoning]` header.
- Tool calls appear in yellow, e.g. `[shell] ls -la`. The result is printed too
  only when `show_tool_output = true`; otherwise the model still receives it.
- `edit` calls render as a diff under the file name, with `-` removed lines in
  red and `+` added lines in green.
- `[Compacted]` (magenta) is shown when the history is summarized. This only
  happens if your server reports `prompt_tokens` in the final usage chunk.
- A turn that exceeds `max_iterations` tool calls stops with
  `[stopped: too many tool iterations]`; the history is kept so you can
  continue with a new prompt.
- `Ctrl-C` aborts the current turn (printing `[interrupted]`) and exits;
  `Ctrl-D` quits at the prompt. Blank input is ignored.
- Slash commands work at the prompt: `/help` lists them, `/resume` switches to a
  saved session, `/exit` quits.

## Sessions

Each turn is saved as `<timestamp>_<session id>.json` under
`~/.local/state/lite/<path of the current directory>/`, so sessions are kept
separately per directory. On exit `lite` prints the id:

```
Resume this session:
lite --resume 9f2c1e7a4b8d
```

Pass that to `-r`/`--resume`, or use `/resume` at the prompt. With no argument
both list the sessions saved for the current directory; with an id they load it,
print the history, and continue from there.

## Tools

| Tool    | Arguments                                            | Description                                |
| ------- | ---------------------------------------------------- | ------------------------------------------ |
| `shell` | `command` (string)                                   | Run a shell command, return stdout+stderr  |
| `read`  | `file` (string)                                      | Read a UTF-8 text file with line numbers   |
| `write` | `file` (string), `content` (string)                  | Write content to a file (creates parents)  |
| `edit`  | `file` (string), `edits` (array of `{oldText, newText}`) | Replace unique occurrences of `oldText` |

`shell` runs with `stdin` connected to `/dev/null`, so commands can never hang
waiting for input. `shell` and `read` truncate oversized output at `max_output`
bytes, keeping the head and tail of the result joined by a `[truncated]` marker.
The `timeout` setting applies to `shell` only; `read`/`write`/`edit` return
errors as strings (e.g. file not found, permission denied) rather than raising,
so the model can react to them.

`edit` requires every `oldText` to match exactly one location in the file and
rejects overlapping spans, so ambiguous edits fail loudly instead of guessing.

## Plugins

A plugin is a Python file in `~/.config/lite/plugins/` that extends `lite` at
startup. That directory is created on every run, so it exists even when you have
no plugins yet. List the ones you want loaded under `[plugins]` in the config, as
bare filenames with no path:

```toml
[plugins]
files = ["greet.py"]
```

Each file must define a `setup()` function. `lite` imports the file and then
calls `setup()`, which registers tools and commands:

```python
# ~/.config/lite/plugins/greet.py
from lite.tools import register as add_tool
from lite.tools.base import Tool
from lite.commands import register as add_command
from lite.commands.base import Command

def setup():
    def greet(args):
        name = args.get("name")
        if not isinstance(name, str):
            return "error: missing 'name'"
        return f"hello, {name}"

    add_tool(Tool(name="greet", description="Greet a person by name.",
                  parameters={"name": {"type": "string"}}, fn=greet))
    add_command(Command(name="/hi", description="Say hello from the plugin.",
                        fn=lambda: print("hi from plugin")))
```

Both registries export a function called `register`, hence the `add_tool` /
`add_command` aliases. A plugin tool needs no prompt change: the model sees the
schema built from `description` and `parameters`, so write them as you would for
a built-in tool.

Plugins load once at startup, before the first request. A file that fails to
import, has no `setup()`, or raises while registering is reported and skipped;
the rest still load and `lite` starts normally:

```
[plugin broken.py: import failed: deliberately broken at import]
[plugin nosection.py: no setup()]
```

Filenames must end in `.py`, and `files` must be a list — a bare string exits
with an error instead of iterating character by character.

> Plugins are ordinary Python running with your full permissions, loaded from a
> config directory. There is no sandbox: only list files you trust.

## Project layout

```
src/lite/
  __main__.py   # REPL, tool loop, turn streaming
  chatapi.py    # all JSON/wire protocol: SSE parsing, tool-call reassembly
  config.py     # ~/.config/lite/config.toml loading, format helpers
  setup.py      # first-run config setup
  prompts.py    # system + compaction prompts
  compact.py    # context summarization
  sessions.py   # per-directory session files, /resume listing
  render.py     # streamed turn printing: [Reasoning] header, answer body
  markdown.py   # incremental markdown rendering as lines arrive
  color.py      # ANSI helpers (NO_COLOR aware)
  plugins.py    # imports the extensions named in [plugins] files
  tools/        # shell, read, write, edit tools
    __init__.py # tool registry, TOOLS_JSON, run_tool dispatch
    base.py     # Tool dataclass, argument/diff rendering
  commands/     # /resume, /exit, /help
    __init__.py # command registry, run_command dispatch
    base.py     # Command dataclass
```

## License

MIT — see [LICENSE](LICENSE).
