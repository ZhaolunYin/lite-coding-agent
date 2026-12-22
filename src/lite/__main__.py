#!/usr/bin/env python3
from .chatapi import ServerUnreachable, stream_chat, decode_tool_calls
from .config import BASE, MAX_CONTEXT, MODEL, KEY
from .config import MAX_TOOL_ITERATIONS, TOOL_TIMEOUT, MAX_OUTPUT
from .config import FORMAT_THINK, FORMAT_INPUT, FORMAT_ERROR, FORMAT_TOOL, FORMAT_COMPACT
from .color import green, red
from .prompts import SYSTEM_PROMPT
from .tools import run_tool, format_arguments
from .compact import compact

def _consume_turn(messages):
    """Stream one assistant turn, printing it verbatim; return the reply dict."""
    was_reasoning = False
    reply = None
    for kind, payload in stream_chat(messages, BASE, MODEL, KEY):
        if kind == "reasoning":
            if not was_reasoning:
                print(FORMAT_THINK("\n[Reasoning]"))
            print(FORMAT_THINK(payload), end="", flush=True)
            was_reasoning = True
        elif kind == "content":
            if was_reasoning:
                print("\n")
            print(payload, end="", flush=True)   # raw text, no markdown processing
            was_reasoning = False
        elif kind == "message":
            reply = payload
        elif kind == "usage":
            if payload and payload.get("prompt_tokens", 0) > MAX_CONTEXT:
                print(FORMAT_COMPACT(f"\n[Compacted]"))
                messages[:] = compact(messages)
    if not was_reasoning:
        print()                     # ensure the next output starts on a fresh line
    return reply

def main():
    messages = [ SYSTEM_PROMPT ]
    while True:
        try:
            user_input = input(f"\n{FORMAT_INPUT('> ')}")           # read the next user prompt
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input.strip():
            continue
        messages.append({"role": "user", "content": user_input})   # record the user turn in history
        try:
            for _ in range(MAX_TOOL_ITERATIONS):               # max tool iterations per turn
                reply = _consume_turn(messages)
                messages.append(reply)                         # keep assistant turn in history
                calls = decode_tool_calls(reply)
                if not calls:
                    # No tool calls: the answer already streamed live; nothing more to print.
                    break
                for call in calls:
                    if call.error:
                        result = f"error: bad tool arguments: {call.error}"
                        print(FORMAT_TOOL(f"\n[{call.name}] {result}"))
                    else:
                        args = format_arguments(call.arguments).splitlines()
                        head = args[0] if args else ""
                        print(FORMAT_TOOL(f"\n[{call.name}] {head}".rstrip()))
                        for line in args[1:]:           # diff-style continuation lines
                            style = red if line.startswith("-") else green if line.startswith("+") else FORMAT_TOOL
                            print(style(f"   {line}"))
                        result = run_tool(call)
                        print(FORMAT_TOOL(result))
                    messages.append({"role": "tool",             # feed result back to the model
                                     "tool_call_id": call.id,
                                     "content": result})
            else:
                print(FORMAT_ERROR("[stopped: too many tool iterations]"))
        except KeyboardInterrupt:
            print(FORMAT_ERROR("\n[interrupted]"))
            break
        except ServerUnreachable as e:
            print(FORMAT_ERROR(f"[error: could not reach server: {e}]"))

if __name__ == "__main__":
    main()
