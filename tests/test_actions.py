from datetime import timedelta

import pytest

from tests.conftest import code

OLD = "2026-12-29T16:30:00+05:30"
NEW = "2026-12-28T17:30:00+05:30"


def move(call, caller, session_id, new_datetime):
    return call(
        "reschedule_session", caller, session_id=session_id, new_datetime=new_datetime
    )


def test_move_is_saved_and_logged_once(call, repo, log):
    session = move(call, "P014", "S005", NEW)["data"]["session"]
    assert session["start"] == NEW

    listed = call("list_sessions", "ST014", student_id="ST014")["data"]["sessions"]
    assert [s["start"] for s in listed if s["session_id"] == "S005"] == [NEW]

    [entry] = log()
    assert (entry["old_start"], entry["new_start"]) == (OLD, NEW)


def test_utc_time_is_saved_as_india_time(call):
    response = move(call, "P014", "S005", "2026-12-28T12:00:00Z")

    assert response["data"]["session"]["start"] == NEW


@pytest.mark.parametrize(
    ("caller", "session_id", "new_datetime", "expected"),
    [
        ("P001", "S005", NEW, "forbidden"),  # not their child
        ("P001", "S999", NEW, "not_found"),
        (
            "ST007",
            "S007",
            "2026-12-24T11:00:00+05:30",
            "invalid_request",
        ),  # 90 min away
        ("ST003", "S010", NEW, "invalid_request"),  # completed
        ("ST004", "S009", NEW, "invalid_request"),  # cancelled
        ("ST002", "S006", NEW, "invalid_request"),  # "scheduled" but already past
        ("P014", "S005", "2026-12-20T17:30:00+05:30", "invalid_request"),  # past
        (
            "P014",
            "S005",
            "2026-12-30T10:00:00+05:30",
            "invalid_request",
        ),  # break starts
        ("P014", "S005", "2027-01-03T19:00:00+05:30", "invalid_request"),  # break ends
        ("P014", "S005", "2026-12-29T20:00:00Z", "invalid_request"),  # 30 Dec in India
        ("P014", "S005", OLD, "invalid_request"),  # already then
        ("P014", "S005", "9999-12-31T23:30:00+05:30", "invalid_request"),
        (
            "P004",
            "S003",
            "2026-12-24T17:15:00+05:30",
            "invalid_request",
        ),  # student busy
        ("P001", "S001", "2026-12-26T16:15:00+05:30", "invalid_request"),  # mentor busy
        ("P014", "S005", "next Thursday", "invalid_request"),
        ("P014", "S005", "2026-12-28T17:30:00+05:90", "invalid_request"),
("P014", "S005", "2026-12-28X17:30:00+05:30", "invalid_request"),
        ("P014", "S005", "2026-12-28T17:30:00", "needs_clarification"),  # no time zone
        ("P014", "S005", "2026-12-28", "needs_clarification"),  # no time
    ],
)
def test_refused_moves_change_nothing(
    call, repo, log, caller, session_id, new_datetime, expected
):
    before = {key: dict(session) for key, session in repo.sessions.items()}

    assert code(move(call, caller, session_id, new_datetime)) == expected
    assert repo.sessions == before
    assert log() == []


def test_mentor_conflict_does_not_name_the_other_student(call):
    message = str(move(call, "P001", "S001", "2026-12-26T16:15:00+05:30"))

    assert "ST005" not in message
    assert "Kabir" not in message


def test_back_to_back_sessions_are_allowed(call):
    """S004 runs from 17:00 to 17:45, so 17:45 is free."""
    assert move(call, "P004", "S003", "2026-12-24T17:45:00+05:30")["ok"] is True


@pytest.mark.parametrize(("minutes", "ok"), [(12 * 60, True), (12 * 60 - 1, False)])
def test_notice_is_exactly_twelve_hours(call, repo, minutes, ok):
    start = repo.now + timedelta(minutes=minutes)
    repo.sessions["S005"]["start"] = start.isoformat()

    assert move(call, "P014", "S005", NEW)["ok"] is ok


def test_fourth_move_is_refused_whoever_asks(call, log):
    for caller, day in [("P014", 22), ("ST014", 23), ("C02", 24)]:
        assert move(call, caller, "S005", f"2026-12-{day}T10:00:00+05:30")["ok"] is True

    response = move(call, "P014", "S067", "2026-12-27T10:00:00+05:30")
    assert code(response) == "invalid_request"
    assert len(log()) == 3


def test_failed_log_write_leaves_the_session_alone(call, repo, tmp_path):
    repo.log_path = tmp_path / "missing_folder" / "log.jsonl"

    with pytest.raises(FileNotFoundError):
        move(call, "P014", "S005", NEW)

    assert repo.sessions["S005"]["start"] == OLD
    assert repo.moves["ST014"] == 0


def test_escalation_goes_to_the_students_own_coach(call, log):
    response = call(
        "escalate_to_coach",
        "P009",
        student_id="ST009",
        reason="mentor_change",
        summary="Evenings after 6 PM are better.",
    )

    task = response["data"]["task"]
    assert set(task) == {"task_id", "student_id", "coach_id", "reason"}
    assert task["coach_id"] == "C02"
    assert log()[0]["summary"] == "Evenings after 6 PM are better."


@pytest.mark.parametrize(
    ("caller", "extra", "expected"),
    [
        ("P001", {}, "forbidden"),
        ("P009", {"summary": "  "}, "invalid_request"),
        ("P009", {"coach_id": "C01"}, "invalid_request"),  # cannot choose the coach
    ],
)
def test_refused_escalations_are_not_logged(call, log, caller, extra, expected):
    args = {"student_id": "ST009", "reason": "mentor_change", "summary": "Help"} | extra

    assert code(call("escalate_to_coach", caller, **args)) == expected
    assert log() == []


def test_feedback_gets_its_own_id_and_one_line_each(call, log):
    first = call(
        "log_feedback", "ST010", student_id="ST010", text="Too fast.\nSlow down"
    )
    second = call("log_feedback", "ST010", student_id="ST010", text="Better now")

    ids = [r["data"]["feedback"]["feedback_id"] for r in (first, second)]
    assert len(set(ids)) == 2
    assert [entry["text"] for entry in log()] == ["Too fast.\nSlow down", "Better now"]


@pytest.mark.parametrize(
    ("caller", "text", "expected"),
    [("ST010", "   ", "invalid_request"), ("ST001", "Hello", "forbidden")],
)
def test_refused_feedback_is_not_logged(call, log, caller, text, expected):
    response = call("log_feedback", caller, student_id="ST010", text=text)

    assert code(response) == expected
    assert log() == []
