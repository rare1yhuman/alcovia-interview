import re
from pydantic import TypeAdapter
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

from app.errors import ToolError
from app.permissions import Caller, require_access
from app.repository import Record, Repository, to_ist
from app.schemas import (
    EscalateToCoachArgs,
    FeedbackOut,
    FeedbackResult,
    LogFeedbackArgs,
    RescheduleSessionArgs,
    SessionResult,
    TaskOut,
    TaskResult,
)
from app.services.sessions import is_upcoming, public_session, start_of

DATETIME_ADAPTER = TypeAdapter(datetime)



# F017, the newest rescheduling policy.
MIN_NOTICE = timedelta(hours=12)
MAX_MOVES_PER_MONTH = 3
# F016: no sessions from 30 December to 3 January, as (month, day).
WINTER_BREAK = {(12, 30), (12, 31), (1, 1), (1, 2), (1, 3)}


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:12]}"


def record_action(
    repo: Repository, caller: Caller, tool: str, student_id: str, **details: Any
) -> None:
    repo.append_action(
        {
            "action_id": new_id("A"),
            "tool": tool,
            "at": repo.now.isoformat(),
            "caller_id": caller.caller_id,
            "role": caller.role,
            "student_id": student_id,
            **details,
        }
    )


def parse_new_start(value: str) -> datetime:
    try:
        if not re.match(r"^\d{4}-\d{2}-\d{2}", value):
            raise ValueError("Expected an ISO date")

        new_start = DATETIME_ADAPTER.validate_python(value)
        
        if new_start.tzinfo is not None:
            return to_ist(new_start)
    except (ValueError, OverflowError):
        raise ToolError(
            "invalid_request",
            "new_datetime must look like 2026-12-28T17:30:00+05:30.",
        ) from None

    raise ToolError(
        "needs_clarification",
        "new_datetime needs a date, a time and a UTC offset such as +05:30. "
        "Ask the user which time and time zone they mean.",
    )


def overlaps(session: Record, start: datetime, end: datetime) -> bool:
    other_start = start_of(session)
    other_end = other_start + timedelta(minutes=session["duration_min"])
    return start < other_end and other_start < end


def check_move(repo: Repository, session: Record, new_start: datetime) -> None:
    """Every rule a move must pass. Raises ToolError at the first broken rule."""

    def refuse(message: str) -> ToolError:
        return ToolError("invalid_request", message)

    if not is_upcoming(session, repo.now):
        raise refuse("Only a scheduled session that has not started can be moved.")
    if start_of(session) - repo.now < MIN_NOTICE:
        raise refuse("Sessions can only be moved with at least 12 hours' notice.")
    if repo.moves[session["student_id"]] >= MAX_MOVES_PER_MONTH:
        raise refuse("This student has already used all 3 moves for this month.")
    if new_start <= repo.now:
        raise refuse("The new time must be in the future.")
    if new_start == start_of(session):
        raise refuse("The session is already at that time.")

    try:
        new_end = new_start + timedelta(minutes=session["duration_min"])
    except OverflowError:
        raise refuse("Choose a valid calendar date.") from None
    last = new_end - timedelta(microseconds=1)
    if any((day.month, day.day) in WINTER_BREAK for day in (new_start, last)):
        raise refuse("There are no sessions from 30 December to 3 January.")

    for other in repo.sessions.values():
        if other is session or other["status"] != "scheduled":
            continue
        if not overlaps(other, new_start, new_end):
            continue
        if other["student_id"] == session["student_id"]:
            raise refuse("The student already has a session at that time.")
        if other["mentor_id"] == session["mentor_id"]:
            raise refuse("The mentor is not free at that time.")


def reschedule_session(
    repo: Repository, caller: Caller, args: RescheduleSessionArgs
) -> SessionResult:
    session = repo.sessions.get(args.session_id)
    if session is None:
        raise ToolError("not_found", "There is no session with this ID.")

    student_id = session["student_id"]
    require_access(caller, student_id)

    new_start = parse_new_start(args.new_datetime)
    check_move(repo, session, new_start)

    updated = {**session, "start": new_start.isoformat()}
    result = SessionResult(session=public_session(updated))
    # Prepare a safe receipt before logging. Publish the move only after logging.
    record_action(
        repo,
        caller,
        "reschedule_session",
        student_id,
        session_id=args.session_id,
        old_start=start_of(session).isoformat(),
        new_start=new_start.isoformat(),
    )
    session["start"] = updated["start"]
    repo.moves[student_id] += 1

    return result


def escalate_to_coach(
    repo: Repository, caller: Caller, args: EscalateToCoachArgs
) -> TaskResult:
    require_access(caller, args.student_id)

    coach_id = repo.students[args.student_id]["coach_id"]
    if coach_id not in repo.coaches:
        raise ToolError("not_found", "No assigned coach is available.")
    task = TaskOut(
        task_id=new_id("T"),
        student_id=args.student_id,
        coach_id=coach_id,
        reason=args.reason,
    )
    record_action(
        repo,
        caller,
        "escalate_to_coach",
        args.student_id,
        task_id=task.task_id,
        coach_id=task.coach_id,
        reason=args.reason,
        summary=args.summary,
    )
    return TaskResult(task=task)


def log_feedback(
    repo: Repository, caller: Caller, args: LogFeedbackArgs
) -> FeedbackResult:
    require_access(caller, args.student_id)

    feedback = FeedbackOut(feedback_id=new_id("FB"), student_id=args.student_id)
    record_action(
        repo,
        caller,
        "log_feedback",
        args.student_id,
        feedback_id=feedback.feedback_id,
        text=args.text,
    )
    return FeedbackResult(feedback=feedback)
