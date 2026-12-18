from app.errors import ToolError
from app.permissions import Caller, require_access
from app.repository import Repository
from app.schemas import (
    GetRoadmapArgs,
    ListStudentsArgs,
    RoadmapResult,
    StudentOut,
    StudentsResult,
)


def normalize_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def list_students(
    repo: Repository, caller: Caller, args: ListStudentsArgs
) -> StudentsResult:
    wanted = normalize_name(args.name or "")

    return StudentsResult(
        students=[
            StudentOut.model_validate(repo.students[student_id])
            for student_id in sorted(caller.student_ids)
            if wanted in normalize_name(repo.students[student_id]["name"])
        ]
    )


def get_roadmap(
    repo: Repository, caller: Caller, args: GetRoadmapArgs
) -> RoadmapResult:
    require_access(caller, args.student_id)

    roadmap = repo.roadmaps.get(args.student_id)
    if roadmap is None:
        raise ToolError("not_found", "This student does not have a roadmap yet.")

    return RoadmapResult.model_validate(roadmap)
