# lite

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

## Requirements

- Python 3.14+
- An OpenAI-compatible API server (e.g. vLLM, llama.cpp, Ollama, or any hosted provider)

## Configuration

`lite` reads its config from `~/.config/lite.toml` at startup:

```toml
[server]
base = "http://localhost:8000/v1"   # required: API base URL
model = "your-model-name"           # required: model name
key = "optional-api-key"            # optional bearer token (default: none)
context = 32768                     # optional: prompt token limit that triggers compaction

[tools]
max_iterations = 250                # optional: max tool calls per turn
timeout = 240                       # optional: shell/read/write timeout in seconds
max_output = 524288                 # optional: max tool output bytes before truncation
```

`base` and `model` are required; `lite` exits with an error if they are missing.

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

Then type prompts at the `>` prompt:

```
> fix the failing test in test_main.py
> what does src/lite/config.py do?
```

- Reasoning tokens stream in dim gray under a `[Reasoning]` header.
- Tool calls appear in yellow, e.g. `[shell] ls -la` followed by its output.
- `edit` calls render as a diff under the file name, with `-` removed lines in
  red and `+` added lines in green.
- `[Compacted]` (magenta) is shown when the history is summarized.
- Press `Ctrl-C` to interrupt the current turn or exit; `Ctrl-D` to quit.

## Tools

| Tool    | Arguments                          | Description                              |
| ------- | ---------------------------------- | ---------------------------------------- |
| `shell` | `command` (string)                 | Run a shell command, return stdout+stderr |
| `read`  | `file` (string)                    | Read a UTF-8 text file with line numbers |
| `write` | `file` (string), `content` (string)| Write content to a file (creates parents) |
| `edit`  | `file` (string), `edits` (array of `{oldText, newText}`) | Replace unique occurrences of `oldText` in a file |

All tools enforce the configured timeout and truncate oversized output, keeping
the head and tail of the result.

## Project layout

```
src/lite/
  __main__.py   # REPL, tool loop, turn streaming
  chatapi.py    # all JSON/wire protocol: SSE parsing, tool-call reassembly
  config.py     # ~/.config/lite.toml loading, format helpers
  prompts.py    # system + compaction prompts
  compact.py    # context summarization
  color.py      # ANSI helpers (NO_COLOR aware)
  tools/        # shell, read, write, edit tools + Tool dataclass
```

## License

MIT — see [LICENSE](LICENSE).
