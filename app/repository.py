import json
from copy import deepcopy
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from typing import Any


# Base project path
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(name):
    file_path = DATA_DIR / name

    with file_path.open("r") as f:
        return json.load(f)


def load_source_data():
    return {
        "students": load_json("students.json"),
        "parents": load_json("parents.json"),
        "coaches": load_json("coaches.json"),
        "roadmaps": load_json("roadmaps.json"),
        "sessions": load_json("sessions.json"),
        "progress_logs": load_json("progress_logs.json"),
        "faqs": load_json("faqs.json"),
        "meta": load_json("meta.json"),
    }


def build_id_index(
    records: list[dict[str, Any]], id_field: str
) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}

    for record in records:
        record_id = record[id_field]

        if record_id in index:
            raise ValueError(f"Duplicate {id_field}: {record_id}")

        index[record_id] = record

    return index


def build_session_index(sessions):
    index = {}

    for session in sessions:
        session_id = session["session_id"]

        if session_id in index:
            if index[session_id] != session:
                raise ValueError(f"Duplicate sessions: {session_id} ")
            continue
        index[session_id] = session
    return index


def group_sessions_by_student(sessions):
    group = {}

    for session in sessions.values():
        student_id = session["student_id"]

        if student_id not in group:
            group[student_id] = []

        group[student_id].append(session["session_id"])

    return group


def group_progress_by_student(progress_logs):
    group = {}

    for log in progress_logs:
        student_id = log["student_id"]

        if student_id not in group:
            group[student_id] = []

        group[student_id].append(log)

    return group


# Parsing the date i.e fixing the the dates format


def parse_progress_date(value: str) -> date:
    formats = ("%Y-%m-%d", "%d/%m/%Y")

    for date_format in formats:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    raise ValueError(f"Unsupported progress date format: {value}")


def parse_session_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def to_ist(value: datetime) -> datetime:
    ist = timezone(timedelta(hours=5, minutes=30))
    return value.astimezone(ist)


def load_reference_time(meta: dict[str, str]) -> datetime:
    return parse_session_datetime(meta["now"])


class Repository:
    def __init__(self, source: dict[str, Any]) -> None:
        self._baseline = source
        self.now = load_reference_time(source["meta"])
        self.restore()

    def restore(self) -> None:
        self._working = deepcopy(self._baseline)

        self.students = build_id_index(self._working["students"], "student_id")
        self.parents = build_id_index(self._working["parents"], "parent_id")
        self.coaches = build_id_index(self._working["coaches"], "coach_id")
        self.roadmaps = build_id_index(self._working["roadmaps"], "student_id")
        self.sessions = build_session_index(self._working["sessions"])

        self.sessions_by_student = group_sessions_by_student(self.sessions)
        self.progress_by_student = group_progress_by_student(
            self._working["progress_logs"]
        )
