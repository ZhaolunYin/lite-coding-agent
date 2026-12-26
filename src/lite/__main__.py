from .chatapi import ServerUnreachable, APIError, stream_chat, decode_tool_calls
from .config import BASE, MAX_CONTEXT, MODEL, KEY
from .config import MAX_TOOL_ITERATIONS
from .config import FORMAT_INPUT, FORMAT_ERROR, FORMAT_COMPACT
from .tools import run_tool
from .commands import run_command
from .compact import compact
from .plugins import load_plugins
from .render import TurnRenderer
from . import sessions
from .sessions import save_session
from .commands.resume import resume, resume_command
import argparse

def _consume_turn(messages):
    """Stream one assistant turn, rendering it as it arrives; return the reply dict."""
    renderer = TurnRenderer()
    reply = None
    for kind, payload in stream_chat(messages, BASE, MODEL, KEY):
        if kind == "reasoning":
            renderer.reasoning(payload)
        elif kind == "content":
            renderer.content(payload)
        elif kind == "message":
            reply = payload
        elif kind == "usage":
            if payload and payload.get("prompt_tokens", 0) > MAX_CONTEXT:
                compacted = compact(messages)
                if compacted:
                    messages[:] = compacted
                    print(FORMAT_COMPACT(f"\n[Compacted]"))
    renderer.done()
    return reply

def main():
    load_plugins()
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
            try:
                run_command(user_input.split())
            except SystemExit:                  # /exit ends the loop the same way
                break                           # Ctrl-D does, so the hint below prints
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

    print(f"Resume this session:")
    print(f"lite --resume {sessions.SESSION_ID}")

if __name__ == "__main__":
    main()
