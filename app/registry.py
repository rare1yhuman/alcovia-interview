from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app import schemas
from app.permissions import Caller
from app.repository import Repository
from app.services import actions, faqs, progress, sessions, students

ERROR_HELP = (
    " On failure, 'forbidden' means stop, and do not retry or guess other IDs. "
    "'invalid_request' means fix what the message says. 'not_found' means tell the "
    "user it does not exist. 'needs_clarification' means ask the user."
)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[Repository, Caller, Any], BaseModel]

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description + ERROR_HELP,
            "parameters": self.args_model.model_json_schema(),
        }


ALL_TOOLS = [
    Tool(
        "list_students",
        "List the students this caller can act for, with ID, name, grade, coach and "
        "status. Call this first when you need a student_id. If more than one student "
        "matches a name, ask the user which one they mean. An empty list means no "
        "student the caller can access matches.",
        schemas.ListStudentsArgs,
        students.list_students,
    ),
    Tool(
        "get_roadmap",
        "Get one student's goals and milestones, with status and due dates. Use it for "
        "questions about plans and what is left to do. For dated notes about what "
        "happened, use get_progress. The two can disagree. Give both dates and do not "
        "pick one. 'not_found' means the student has no roadmap yet.",
        schemas.GetRoadmapArgs,
        students.get_roadmap,
    ),
    Tool(
        "list_sessions",
        "List one student's mentor sessions, earliest first, with times in India time "
        "(+05:30). Use it to answer when a session is, and to find the session_id "
        "before reschedule_session. A null summary means no summary was written.",
        schemas.ListSessionsArgs,
        sessions.list_sessions,
    ),
    Tool(
        "get_progress",
        "Get one student's dated progress entries, earliest first. 'from' and 'to' are "
        "both optional and both included in the range. An empty list means nothing was "
        "logged in that range, not that the student made no progress.",
        schemas.GetProgressArgs,
        progress.get_progress,
    ),
    Tool(
        "search_faqs",
        "Search the programme's FAQs for policies such as rescheduling, refunds, "
        "workshops and breaks. Best match first. Answer only from the entries returned. "
        "An empty list means there is no approved answer. Say so and do not guess.",
        schemas.SearchFaqsArgs,
        faqs.search_faqs,
    ),
    Tool(
        "reschedule_session",
        "Move one scheduled session to a new time. This changes a real booking, so call "
        "it only after the user has confirmed the exact session and the exact new time. "
        "Allow at least 12 hours before the current start, at most 3 moves per student "
        "per month, nothing from 30 December to 3 January, and both student and mentor "
        "must be free.",
        schemas.RescheduleSessionArgs,
        actions.reschedule_session,
    ),
    Tool(
        "escalate_to_coach",
        "Create a task for the student's own coach, for requests that need a person, "
        "such as changing mentor. The coach is chosen automatically. This only records "
        "the task and sends no message, so do not promise a reply time.",
        schemas.EscalateToCoachArgs,
        actions.escalate_to_coach,
    ),
    Tool(
        "log_feedback",
        "Record a comment or complaint about the programme for a student. It does not "
        "create a task. If the user wants someone to act, use escalate_to_coach.",
        schemas.LogFeedbackArgs,
        actions.log_feedback,
    ),
]
TOOLS = {tool.name: tool for tool in ALL_TOOLS}
