from datetime import date
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caller_id: str
    role: Literal["teen", "parent", "coach"]
    args: dict[str, Any]


# ---------- Reusable field types ----------


def parse_iso_date(value: object) -> date:
    try:
        day = date.fromisoformat(str(value))
        if day.isoformat() != value:
            raise ValueError
        return day
    except ValueError:
        raise ValueError("use a real date like 2026-12-21") from None


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
RecordId = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1)
]
IsoDate = Annotated[date, BeforeValidator(parse_iso_date)]
StudentId = Annotated[
    RecordId,
    Field(description="Student ID such as ST001. Get it from list_students."),
]


# ---------- Arguments: what a caller may send ----------


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListStudentsArgs(ToolArgs):
    name: Text | None = Field(
        default=None,
        description="Part of a student's name, in any letter case. "
        "Leave out to list every student the caller can act for.",
    )


class GetRoadmapArgs(ToolArgs):
    student_id: StudentId


class ListSessionsArgs(ToolArgs):
    student_id: StudentId
    status: Literal["upcoming", "past"] | None = Field(
        default=None,
        description="'upcoming' for booked sessions still to come, 'past' for "
        "sessions whose start time has passed. Leave out for the full history, "
        "including cancelled sessions.",
    )


class GetProgressArgs(ToolArgs):
    student_id: StudentId
    from_date: IsoDate | None = Field(
        default=None,
        alias="from",
        description="First date to include, as YYYY-MM-DD.",
    )
    to_date: IsoDate | None = Field(
        default=None,
        alias="to",
        description="Last date to include, as YYYY-MM-DD.",
    )

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("'from' must not be after 'to'")
        return self


class SearchFaqsArgs(ToolArgs):
    query: Text = Field(
        description="The question in the user's own words, for example "
        "'how do I reschedule a session'."
    )


class RescheduleSessionArgs(ToolArgs):
    session_id: RecordId = Field(
        description="Session ID such as S005. Get it from list_sessions."
    )
    new_datetime: Text = Field(
        description="New start time in ISO 8601 with a UTC offset, for example "
        "2026-12-28T17:30:00+05:30. Ask the user if the date, the time or the "
        "time zone is unclear.",
        json_schema_extra={"format": "date-time"},
    )


class EscalateToCoachArgs(ToolArgs):
    student_id: StudentId
    reason: Text = Field(
        description="Short label for the request, for example 'mentor_change'."
    )
    summary: Text = Field(
        description="One to three sentences telling the coach what happened and "
        "what the family wants."
    )


class LogFeedbackArgs(ToolArgs):
    student_id: StudentId
    text: Text = Field(description="The feedback or complaint in the user's words.")


# ---------- Results: the only fields a caller may see ----------


class StudentOut(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    student_id: str
    name: str
    grade: int
    coach_id: str
    status: str


class StudentsResult(BaseModel):
    students: list[StudentOut]


class MilestoneOut(BaseModel):
    milestone_id: str
    title: str
    status: str
    due_date: str


class GoalOut(BaseModel):
    goal_id: str
    title: str
    milestones: list[MilestoneOut]


class RoadmapResult(BaseModel):
    student_id: str
    updated_at: str
    goals: list[GoalOut]


class SessionOut(BaseModel):
    session_id: str
    student_id: str
    type: str
    mentor_name: str
    start: str
    duration_min: int
    status: str
    summary: str | None


class SessionsResult(BaseModel):
    sessions: list[SessionOut]


class SessionResult(BaseModel):
    session: SessionOut


class ProgressEntryOut(BaseModel):
    log_id: str
    student_id: str
    date: str
    text: str


class ProgressResult(BaseModel):
    entries: list[ProgressEntryOut]


class FaqOut(BaseModel):
    faq_id: str
    question: str
    answer: str
    updated_at: str


class FaqsResult(BaseModel):
    results: list[FaqOut]


class TaskOut(BaseModel):
    task_id: str
    student_id: str
    coach_id: str
    reason: str


class TaskResult(BaseModel):
    task: TaskOut


class FeedbackOut(BaseModel):
    feedback_id: str
    student_id: str


class FeedbackResult(BaseModel):
    feedback: FeedbackOut
