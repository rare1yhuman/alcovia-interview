from datetime import datetime

from app.permissions import Caller, require_access
from app.repository import Record, Repository, parse_session_datetime, to_ist
from app.schemas import ListSessionsArgs, SessionOut, SessionsResult


def start_of(session: Record) -> datetime:
    return to_ist(parse_session_datetime(session["start"]))


def is_upcoming(session: Record, now: datetime) -> bool:
    return session["status"] == "scheduled" and start_of(session) > now


def public_session(session: Record) -> SessionOut:
    """Leaves out internal_note and mentor_id, because SessionOut has no such field."""
    return SessionOut.model_validate(
        {
            **session,
            "start": start_of(session).isoformat(),
            "summary": session.get("summary_for_family") or None,
        }
    )


def list_sessions(
    repo: Repository, caller: Caller, args: ListSessionsArgs
) -> SessionsResult:
    require_access(caller, args.student_id)

    session_ids = repo.sessions_by_student.get(args.student_id, [])
    sessions = [repo.sessions[session_id] for session_id in session_ids]

    if args.status == "upcoming":
        sessions = [s for s in sessions if is_upcoming(s, repo.now)]
    elif args.status == "past":
        sessions = [s for s in sessions if start_of(s) <= repo.now]

    sessions.sort(key=start_of)
    return SessionsResult(sessions=[public_session(s) for s in sessions])
