from app.permissions import Caller, require_access
from app.repository import Repository, parse_progress_date
from app.schemas import GetProgressArgs, ProgressEntryOut, ProgressResult


def get_progress(
    repo: Repository, caller: Caller, args: GetProgressArgs
) -> ProgressResult:
    require_access(caller, args.student_id)

    logs = repo.progress_by_student.get(args.student_id, [])
    dated = [(parse_progress_date(log["date"]), log) for log in logs]
    dated.sort(key=lambda pair: (pair[0], pair[1]["log_id"]))

    return ProgressResult(
        entries=[
            ProgressEntryOut(
                log_id=log["log_id"],
                student_id=args.student_id,
                date=day.isoformat(),
                text=log["text"],
            )
            for day, log in dated
            if (args.from_date is None or day >= args.from_date)
            and (args.to_date is None or day <= args.to_date)
        ]
    )
