#!/usr/bin/env python3
"""
Wire-protocol layer for the chat harness.

ALL JSON lives in this module: request serialization, SSE frame parsing,
tool-call fragment reassembly, and tool-argument decoding. Callers of this
module only ever see plain Python events and ToolCall objects -- never JSON
bytes, string fragments, or wire-format dicts.

Connection settings (base URL, model name, API key) are provided by the
caller; see main.py for the environment variables used to set them.
"""
import json
import urllib.request
from dataclasses import dataclass, field


class ServerUnreachable(Exception):
    """The API server could not be contacted (connection failure/timeout)."""

# Tool definitions sent to the model.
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
# Public API
# ---------------------------------------------------------------------------

@dataclass
class ToolCall:
    """A fully reassembled tool call with its arguments already parsed."""
    id: str
    name: str
    arguments: dict = field(default_factory=dict)
    error: str | None = None    # set when the argument stream was malformed


def stream_chat(messages, base, model, key=""):
    """
    Stream one assistant turn from the model.

    base:    OpenAI-compatible API base URL
    model:   model name to talk to
    key:     bearer token (empty string to omit the Authorization header)

    Yields tuples:
      ("reasoning", str)  -- one thinking token, as it arrives
      ("content", str)    -- one visible answer token, as it arrives
      ("message", dict)   -- the assembled assistant message (exactly once, last)

    The message dict is in the conversation-history format the server expects
    (assistant role + optional tool_calls); callers append it verbatim.

    Raises ServerUnreachable if the server cannot be reached.
    """
    body = json.dumps({
        "model": model,
        "messages": messages,
        "tools": TOOLS,
        "stream": True,          # ask the server for SSE token streaming
    }).encode()

    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    req = urllib.request.Request(f"{base}/chat/completions", data=body, headers=headers)

    # Accumulators for the final assembled message.
    content_parts = []      # visible answer text chunks
    reasoning_parts = []    # thinking tokens (field varies by server)
    raw_calls = {}          # index -> partially assembled tool call

    try:
        conn = urllib.request.urlopen(req, timeout=600)
    except OSError as e:
        raise ServerUnreachable(e) from e
    with conn as r:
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
            choices = chunk.get("choices") or [{}]   # some servers send empty choices
            delta = choices[0].get("delta") or {}

            # --- thinking / reasoning tokens -------------------------------
            # Different servers name this field differently; try them all.
            reasoning = (delta.get("reasoning_content")
                         or delta.get("reasoning")
                         or delta.get("thinking"))
            if reasoning:
                reasoning_parts.append(reasoning)
                yield ("reasoning", reasoning)

            # --- visible answer tokens --------------------------------------
            content = delta.get("content")
            if content:
                content_parts.append(content)
                yield ("content", content)

            # --- tool call deltas (arguments arrive in fragments) ----------
            for tc_delta in delta.get("tool_calls") or []:
                idx = tc_delta.get("index", 0)
                slot = raw_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc_delta.get("id"):
                    slot["id"] = tc_delta["id"]                    # call id (first fragment)
                fn = tc_delta.get("function", {})
                if fn.get("name"):
                    slot["name"] += fn["name"]                     # function name
                if fn.get("arguments"):
                    slot["arguments"] += fn["arguments"]           # JSON args, fragment by fragment

    # Assemble the final assistant message exactly as the API would return it
    # unstreamed, and hand it over once.
    reply = {"role": "assistant", "content": "".join(content_parts) or None}
    if reasoning_parts:
        reply["reasoning_content"] = "".join(reasoning_parts)
    if raw_calls:
        reply["tool_calls"] = [
            {"id": tc["id"],
             "type": "function",
             "function": {"name": tc["name"], "arguments": tc["arguments"]}}
            for _, tc in sorted(raw_calls.items())
        ]
    yield ("message", reply)


def decode_tool_calls(message):
    """Convert the raw tool calls in an assembled message into ToolCall objects.

    Malformed argument streams are reported via ToolCall.error instead of
    raising, so the caller can feed the problem back to the model.
    """
    out = []
    for tc in message.get("tool_calls") or []:
        fn = tc.get("function", {})
        call_id, name = tc.get("id", ""), fn.get("name", "?")
        try:
            args = json.loads(fn.get("arguments") or "{}")
            if not isinstance(args, dict):
                args = {}
        except json.JSONDecodeError as e:
            out.append(ToolCall(id=call_id, name=name, error=str(e)))
            continue
        out.append(ToolCall(id=call_id, name=name, arguments=args))
    return out
