#!/usr/bin/env python3

from chatapi import ServerUnreachable, stream_chat, decode_tool_calls

from config import BASE, MODEL, KEY
from config import MAX_TOOL_ITERATIONS, TOOL_TIMEOUT, MAX_OUTPUT
from config import FORMAT_THINK, FORMAT_INPUT, FORMAT_ERROR, FORMAT_TOOL
from tools import run_tool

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
    if not was_reasoning:
        print()                     # ensure the next output starts on a fresh line
    return reply

def main():
    messages = [
        {
            "role": "system",
            "content": f"You are a helpful coding assistant."
        }
    ]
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
                        print(FORMAT_TOOL(f"\n[{call.name}] $ {call.arguments.get('command', '')}"))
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
