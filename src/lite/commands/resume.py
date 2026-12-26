from .base import Command
from .. import sessions
from ..sessions import change_session_time, gen_session_time, load_session, show_history, show_sessions

def resume(session_id: list[str] = []):
    if len(session_id) == 1:
        sessions.MESSAGES = load_session(session_id[0])
        show_history(sessions.MESSAGES)
        sessions.SESSION_ID = session_id[0]
        sessions.SESSION_TIME = gen_session_time()
        change_session_time(session_id[0], sessions.SESSION_TIME)
    else:
        show_sessions()

resume_command = Command(
    name = "/resume",
    description="Resume from a session id or list existing sessions.",
    fn=resume,
)
