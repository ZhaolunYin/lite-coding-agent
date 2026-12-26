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
import urllib.error
from .tools import TOOLS_JSON
from dataclasses import dataclass, field


class ServerUnreachable(Exception):
    """The API server could not be contacted (connection failure/timeout)."""


class APIError(Exception):
    """The server was reached but rejected the request with an error status.

    Kept distinct from ServerUnreachable because the remedy differs: a bad
    key, context overflow, or rate limit needs a different fix than a dead
    connection.
    """

    def __init__(self, status, detail=""):
        self.status = status
        self.detail = detail
        super().__init__(f"HTTP {status}: {detail}" if detail else f"HTTP {status}")


@dataclass
class ToolCall:
    """Built from json sent by server"""
    id: str
    name: str
    arguments: dict = field(default_factory=dict)
    error: str | None = None    # set when the argument stream was malformed


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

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

    Raises ServerUnreachable if the server cannot be reached, APIError if it
    rejects the request with an HTTP error status.
    """
    body = json.dumps({
        "model": model,
        "messages": messages,
        "tools": TOOLS_JSON,
        "stream": True,          # ask the server for SSE token streaming
        "stream_options": {
            "include_usage": True
        }
    }).encode()

    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    req = urllib.request.Request(f"{base}/chat/completions", data=body, headers=headers)

    # Accumulators for the final assembled message.
    content_parts = []      # visible answer text chunks
    reasoning_parts = []    # thinking tokens (field varies by server)
    raw_calls = {}          # index -> partially assembled tool call
    usage = None            # token usage from the final chunk (if server reports it)

    try:
        conn = urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as e:
        # HTTPError subclasses OSError, so it must be handled first: the
        # request got through and the server answered with an error status.
        detail = e.read().decode("utf-8", "replace").strip()
        raise APIError(e.code, (detail or e.reason)[:500]) from e
    except OSError as e:
        raise ServerUnreachable(e) from e
    try:
        with conn as r:
            for raw in r:                      # iterate SSE lines as they arrive
                line = raw.decode("utf-8").strip()
                if not line or not line.startswith("data:"):
                    continue                   # skip blank lines and SSE comments
                payload = line[len("data:"):].strip()
                if payload == "[DONE]":
                    break                      # end of the event stream
                try:
                    chunk = json.loads(payload)
                except json.JSONDecodeError:
                    continue                   # ignore malformed keep-alive frames
                choices = chunk.get("choices") or [{}]   # some servers send empty choices
                delta = choices[0].get("delta") or {}
                if chunk.get("usage"):        # only the final chunk carries it;
                    usage = chunk["usage"]    # keep the last non-None value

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
                        slot["id"] = tc_delta["id"]                # call id (first fragment)
                    fn = tc_delta.get("function", {})
                    if fn.get("name"):
                        slot["name"] = slot["name"] or fn["name"]  # function name (servers may repeat it)
                    if fn.get("arguments"):
                        slot["arguments"] += fn["arguments"]       # JSON args, fragment by fragment
    except OSError as e:
        # the connection can also drop mid-stream; report it the same way as
        # a connect-time failure so the caller can recover gracefully
        raise ServerUnreachable(e) from e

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
    yield ("usage", usage)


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
