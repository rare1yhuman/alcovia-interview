from dataclasses import dataclass

from app.errors import ToolError
from app.repository import Repository


@dataclass(frozen=True)
class Caller:
    caller_id: str
    role: str
    student_ids: frozenset[str]


def resolve_caller(repo: Repository, caller_id: str, role: str) -> Caller:
    """Check that the ID belongs to the role, then find the caller's students."""
    people = {"teen": repo.students, "parent": repo.parents, "coach": repo.coaches}

    if caller_id not in people[role]:
        raise ToolError("forbidden", "This caller does not have access.")

    student_ids = frozenset(
        student_id
        for student_id, student in repo.students.items()
        if (role == "teen" and student_id == caller_id)
        or (role == "parent" and caller_id in student["parent_ids"])
        or (role == "coach" and caller_id == student["coach_id"])
    )
    return Caller(caller_id, role, student_ids)


def require_access(caller: Caller, student_id: str) -> None:
    """Same answer for another family's student and for one that does not exist."""
    if student_id not in caller.student_ids:
        raise ToolError("forbidden", "This caller does not have access.")
