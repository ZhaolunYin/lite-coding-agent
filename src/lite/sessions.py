from pathlib import Path
import os
import json
import datetime
import uuid
from .prompts import SYSTEM_PROMPT
from .config import FORMAT_TOOL
from .color import cyan, green, yellow, white

_STATE_PATH = "~/.local/state/lite/"

def _get_path():
    cwd = os.getcwd().lstrip(os.sep)
    path = Path(_STATE_PATH).expanduser() / cwd
    return path

def _get_sid(path: Path):
    filename = path.name
    sid_start = filename.find("_") + 1
    sid_end = filename.find(".json")
    return filename[sid_start:sid_end]

def _get_date(path: Path):
    filename = path.name
    date_end = filename.find("_")
    dtime = datetime.datetime.fromisoformat(filename[:date_end])
    date = dtime.date()
    time = dtime.time()
    return f"{date} {time.hour:02d}:{time.minute:02d}"

def _get_user_msg(path: Path):
    with path.open("r", encoding="utf-8") as f:
        messages = json.load(f)
    for msg in messages:
        if msg.get("role") == "user":
            return msg.get("content")

def gen_session_id():
    return str(uuid.uuid4().hex)
def gen_session_time():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def save_session(messages, session_id, time):
    path = _get_path()
    path.mkdir(parents=True, exist_ok=True)

    file = path / f"{time}_{session_id}.json"

    with file.open("w", encoding="utf-8") as f:
        json.dump(messages, f)

def load_session(session_id):
    path = _get_path()

    matches = sorted(path.glob(f"*_{session_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Session {session_id} does not exist")
    with matches[-1].open("r", encoding="utf-8") as f:
        return json.load(f)

def change_session_time(session_id, session_time):
    path = _get_path()

    matches = sorted(path.glob(f"*_{session_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Session {session_id} does not exist")
    matches[-1].rename(matches[-1].with_stem(f"{session_time}_{session_id}"))

def get_sessions():
    path = _get_path()
    if not path.is_dir():
        return []                       # nothing saved for this directory yet
    files = path.iterdir()
    session_ids = []
    for f in files:
        session_ids.append(_get_sid(f))
    return session_ids

_ROLE_COLORS = {
    "user": cyan,
    "assistant": green,
    "tool": yellow,
}

def show_history(messages):
    """Print a loaded session turn by turn, skipping the system prompt."""
    for msg in messages:
        role = msg.get("role", "?")
        if role == "system":
            continue
        label = _ROLE_COLORS.get(role, white)(f"{role}: ")
        print(label + (msg.get("content") or ""))
        for call in msg.get("tool_calls") or []:
            fn = call.get("function", {})
            print(FORMAT_TOOL(f"    [{fn.get('name')}] {fn.get('arguments')}"))

def show_sessions():
    session_ids = get_sessions()
    path = _get_path()

    files = []
    for i in session_ids:
        for f in path.glob(f"*_{i}.json"):
            files.append(f)
    files.sort()
    if not files:
        print(f"No sessions in the current working directory")
        return
    for f in files:
        print(f"{_get_date(f)}  {_get_sid(f)}  {_get_user_msg(f)}")


MESSAGES = [ SYSTEM_PROMPT ]
SESSION_ID = gen_session_id()
SESSION_TIME = gen_session_time()
