from .chatapi import ServerUnreachable, APIError, stream_chat, decode_tool_calls
from .config import BASE, MAX_CONTEXT, MODEL, KEY, SHOW_REASONING
from .config import MAX_TOOL_ITERATIONS
from .config import FORMAT_THINK, FORMAT_INPUT, FORMAT_ERROR, FORMAT_COMPACT
from .tools import run_tool
from .commands import run_command
from .compact import compact
from . import sessions
from .sessions import save_session
from .commands.resume import resume, resume_command
import argparse

def _consume_turn(messages):
    """Stream one assistant turn, printing it verbatim; return the reply dict."""
    was_reasoning = False
    reply = None
    for kind, payload in stream_chat(messages, BASE, MODEL, KEY):
        if kind == "reasoning":
            if SHOW_REASONING:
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
    parser = argparse.ArgumentParser(prog="lite", description="A minimal coding agent.")
    parser.add_argument("-r", "--resume", nargs="?", const=[], default=None, help=resume_command.description)
    args = parser.parse_args()
    if args.resume is not None:
        s = args.resume if not args.resume else [ args.resume ]
        resume(s)

    while True:
        try:
            user_input = input(f"\n{FORMAT_INPUT('|> ')}")           # read the next user prompt
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input.strip():
            continue
        if user_input.startswith("/"):
            run_command(user_input.split())
            continue
        # Session state is read through the module, not imported by value:
        # /resume rebinds these names and the loop must see the new ones.
        sessions.MESSAGES.append({"role": "user", "content": user_input})   # record the user turn in history
        save_session(sessions.MESSAGES, sessions.SESSION_ID, sessions.SESSION_TIME)
        try:
            for _ in range(MAX_TOOL_ITERATIONS):               # max tool iterations per turn
                reply = _consume_turn(sessions.MESSAGES)
                if not isinstance(reply, dict):
                    print(FORMAT_ERROR("[stopped: server sent no message]"))
                    break
                sessions.MESSAGES.append(reply)                # keep assistant turn in history
                calls = decode_tool_calls(reply)
                if not calls:
                    # No tool calls: the answer already streamed live; nothing more to print.
                    break
                for call in calls:
                    result = run_tool(call)
                    sessions.MESSAGES.append({"role": "tool",   # feed result back to the model
                                             "tool_call_id": call.id,
                                             "content": result})
            else:
                print(FORMAT_ERROR("[stopped: too many tool iterations]"))
        except KeyboardInterrupt:
            print(FORMAT_ERROR("\n[interrupted]"))
            break
        except ServerUnreachable as e:
            print(FORMAT_ERROR(f"[error: could not reach server: {e}]"))
        except APIError as e:
            print(FORMAT_ERROR(f"[error: {e}]"))
        save_session(sessions.MESSAGES, sessions.SESSION_ID, sessions.SESSION_TIME)

if __name__ == "__main__":
    main()
