import json
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Any

Record = dict[str, Any]

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_PATH = BASE_DIR / "actions_log.jsonl"
IST = timezone(timedelta(hours=5, minutes=30))


def load_json(name: str) -> Any:
    with (DATA_DIR / name).open(encoding="utf-8") as f:
        return json.load(f)


def load_source_data() -> dict[str, Any]:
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


def build_id_index(records: list[Record], id_field: str) -> dict[str, Record]:
    index: dict[str, Record] = {}

    for record in records:
        record_id = record[id_field]

        if record_id in index:
            raise ValueError(f"Duplicate {id_field}: {record_id}")

        index[record_id] = record

    return index


def build_session_index(sessions: list[Record]) -> dict[str, Record]:
    """Drop exact copies (S057). Stop if two different records share an ID."""
    index: dict[str, Record] = {}

    for session in sessions:
        session_id = session["session_id"]

        if session_id in index and index[session_id] != session:
            raise ValueError(f"Conflicting session records: {session_id}")

        index[session_id] = session

    return index


def group_sessions_by_student(sessions: dict[str, Record]) -> dict[str, list[str]]:
    group: dict[str, list[str]] = {}

    for session_id, session in sessions.items():
        group.setdefault(session["student_id"], []).append(session_id)

    return group


def group_progress_by_student(progress_logs: list[Record]) -> dict[str, list[Record]]:
    group: dict[str, list[Record]] = {}

    for log in progress_logs:
        student_id = log["student_id"].strip().upper()  # L010 is stored as "st003"
        group.setdefault(student_id, []).append(log)

    return group


def parse_progress_date(value: str) -> date:
    """Most dates are 2026-12-17. L006, L023 and L042 are 17/12/2026."""
    for date_format in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    raise ValueError(f"Unsupported progress date format: {value}")


def parse_session_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def to_ist(value: datetime) -> datetime:
    return value.astimezone(IST)


def load_reference_time(meta: dict[str, str]) -> datetime:
    return parse_session_datetime(meta["now"])


class Repository:
    """The only owner of the data, the fixed clock and the action log."""

    def __init__(self, source: dict[str, Any], log_path: Path = LOG_PATH) -> None:
        self._baseline = source
        self.log_path = log_path
        self.lock = Lock()
        self.restore()

    def restore(self) -> None:
        self._working = deepcopy(self._baseline)
        self.now = load_reference_time(self._working["meta"])

        self.students = build_id_index(self._working["students"], "student_id")
        self.parents = build_id_index(self._working["parents"], "parent_id")
        self.coaches = build_id_index(self._working["coaches"], "coach_id")
        self.roadmaps = build_id_index(self._working["roadmaps"], "student_id")
        self.sessions = build_session_index(self._working["sessions"])
        self.faqs: list[Record] = self._working["faqs"]

        self.sessions_by_student = group_sessions_by_student(self.sessions)
        self.progress_by_student = group_progress_by_student(
            self._working["progress_logs"]
        )

        # Moves per student. The clock is fixed, so there is only one month to count.
        self.moves: Counter[str] = Counter()

    def reset(self) -> None:
        self.log_path.write_text("", encoding="utf-8")
        self.restore()

    def append_action(self, entry: Record) -> None:
        """Add one line to the log. json.dumps keeps line breaks in text escaped."""
        line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        with self.log_path.open("ab", buffering=0) as file:
            start = file.tell()
            try:
                if file.write(line) != len(line):
                    raise OSError("Incomplete action log entry")
            except OSError:
                file.truncate(start)
                raise
