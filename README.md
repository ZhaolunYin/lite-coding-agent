# lite coding agent

A minimal terminal coding assistant. `lite` talks to any OpenAI-compatible chat
API, streams the model's replies (including reasoning tokens) live in your
terminal, and lets it run tools — shell commands and file reads/writes/edits — in a
loop until it has an answer.

Pure Python standard library: no third-party dependencies.

## Features

- **Streaming chat** over SSE against any OpenAI-compatible `/chat/completions` endpoint
- **Live tool loop** — tool calls and their results are printed as they happen
- **Built-in tools**: `shell`, `read` (numbered output), `write`, `edit`
- **Reasoning token support** — handles `reasoning_content` / `reasoning` / `thinking` fields
- **Automatic context compaction** — when prompt tokens exceed the configured
  limit, the history is summarized into a checkpoint and replaced
- **Colored output** — respects `NO_COLOR` and non-TTY stdout
- **No CLI flags** — everything is driven by the config file
- **First-run setup** — when the config file is missing, `lite` asks for the server
  details and writes it for you

## Requirements

- Python 3.14+
- An OpenAI-compatible API server (e.g. vLLM, llama.cpp, Ollama, or any hosted provider)

## Configuration

`lite` reads its config from `~/.config/lite.toml` at startup. When that file does not
exist, the first run starts a short setup that asks for the values it cannot guess and
writes the file:

```
First run: no config file at ~/.config/lite.toml
Values in [brackets] are the defaults; press Enter to keep them.

API base URL [http://localhost:8000/v1]:
Model name:
API key (blank to use "dummy"):
Context window in tokens [32768]:

Wrote ~/.config/lite.toml
```

Keys left blank are omitted from the file, so the defaults below apply. `Ctrl-C` or
`Ctrl-D` cancels the setup and writes nothing. You can also create the file yourself
before the first run instead:

```sh
mkdir -p ~/.config && $EDITOR ~/.config/lite.toml
```

```toml
show_reasoning = true               # optional: display reasoning tokens (defaults to true)

[server]
base = "http://localhost:8000/v1"   # required: API base URL
model = "your-model-name"           # required: model name
key = "optional-api-key"            # optional bearer token (defaults to "dummy")
context = 32768                     # optional: prompt token limit that triggers compaction

[tools]
max_iterations = 250                # optional: max tool calls per turn
timeout = 240                       # optional: shell timeout in seconds
max_output = 524288                 # optional: max tool output bytes before truncation

[prompts]
system_append = ""                  # optional: text appended verbatim to the system prompt
compact_append = ""                 # optional: text appended verbatim to the compaction prompt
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

- Reasoning tokens stream in dim gray under a `[Reasoning]` header
  (set `show_reasoning = false` in the config to hide them).
- Tool calls appear in yellow, e.g. `[shell] ls -la` followed by its output.
- `edit` calls render as a diff under the file name, with `-` removed lines in
  red and `+` added lines in green.
- `[Compacted]` (magenta) is shown when the history is summarized. This only
  happens if your server reports `prompt_tokens` in the final usage chunk.
- A turn that exceeds `max_iterations` tool calls stops with
  `[stopped: too many tool iterations]`; the history is kept so you can
  continue with a new prompt.
- `Ctrl-C` aborts the current turn (printing `[interrupted]`) and exits;
  `Ctrl-D` quits at the prompt. Blank input is ignored.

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

## Project layout

```
src/lite/
  __main__.py   # REPL, tool loop, turn streaming
  chatapi.py    # all JSON/wire protocol: SSE parsing, tool-call reassembly
  config.py     # ~/.config/lite.toml loading, format helpers
  setup.py      # first-run config setup
  prompts.py    # system + compaction prompts
  compact.py    # context summarization
  color.py      # ANSI helpers (NO_COLOR aware)
  tools/        # shell, read, write, edit tools
    __init__.py # tool registry, TOOLS_JSON, run_tool dispatch
    base.py     # Tool dataclass, argument/diff rendering
```

## License

MIT — see [LICENSE](LICENSE).
