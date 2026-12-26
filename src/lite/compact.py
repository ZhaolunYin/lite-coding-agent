#!/usr/bin/env python3
from .chatapi import stream_chat
from .config import BASE, MODEL, KEY
from .prompts import SYSTEM_PROMPT, COMPACTION_PROMPT


def silent_turn(messages):
    """Run one model turn without printing anything; return the reply dict."""
    reply = None
    for kind, payload in stream_chat(messages, BASE, MODEL, KEY):
        if kind == "message":
            reply = payload
    return reply


def compact(messages):
    """Replace history with [system, summary]; never mutates the input.
    Returns None if summarization fails, leaving the caller's history alone.
    """
    prompt = messages + [ COMPACTION_PROMPT ]
    reply = silent_turn(prompt)
    summary = (reply or {}).get("content")
    if not summary:
        return None                         # compaction failed; keep history
    return [ SYSTEM_PROMPT, {"role": "assistant", "content": summary} ]
