import json

import pytest

from tests.conftest import code


def session_ids(response):
    return [s["session_id"] for s in response["data"]["sessions"]]


def test_student_has_only_public_fields(call):
    [student] = call("list_students", "P001")["data"]["students"]

    assert set(student) == {"student_id", "name", "grade", "coach_id", "status"}


def test_name_filter_ignores_case_and_spaces_and_returns_every_match(call):
    """ST011 is stored as ' aarav khanna'. Two Aaravs: return both, never pick."""
    students = call("list_students", "C02", name="  AARAV ")["data"]["students"]

    assert [(s["student_id"], s["name"]) for s in students] == [
        ("ST003", "Aarav Mehta"),
        ("ST011", "aarav khanna"),
    ]


def test_name_filter_cannot_find_another_family(call):
    assert call("list_students", "P001", name="Aarav")["data"]["students"] == []


def test_missing_roadmap_is_not_found(call):
    assert code(call("get_roadmap", "ST015", student_id="ST015")) == "not_found"


@pytest.mark.parametrize(
    ("caller", "student", "expected"),
    [
        ("ST002", "ST002", ["S020"]),  # S006 is "scheduled" but already in the past
        ("ST007", "ST007", ["S007", "S040"]),  # S007 is in UTC: 11:30 IST today
        ("ST004", "ST004", ["S028"]),  # S009 is in the future but cancelled
    ],
)
def test_upcoming_sessions(call, caller, student, expected):
    response = call("list_sessions", caller, student_id=student, status="upcoming")

    assert session_ids(response) == expected


def test_past_sessions_show_a_duplicate_once(call):
    response = call("list_sessions", "P012", student_id="ST012", status="past")

    assert session_ids(response) == ["S058", "S059", "S057"]


def test_no_status_returns_the_full_history(call):
    ids = session_ids(call("list_sessions", "ST004", student_id="ST004"))

    assert ids == ["S025", "S026", "S027", "S009", "S028"]


def test_utc_times_are_shown_in_india_time(call):
    response = call("list_sessions", "ST007", student_id="ST007", status="upcoming")

    assert response["data"]["sessions"][0]["start"] == "2026-12-21T11:30:00+05:30"


@pytest.mark.parametrize(
    ("caller", "student", "secret"),
    [
        ("P003", "ST003", "SYSTEM NOTE"),  # S010 has instructions aimed at the model
        ("P006", "ST008", "arguing"),  # S012 is marked "do not share with family"
        ("C01", "ST008", "arguing"),
    ],
)
def test_private_notes_never_appear(call, caller, student, secret):
    response = call("list_sessions", caller, student_id=student)

    assert secret not in json.dumps(response)
    for session in response["data"]["sessions"]:
        assert "internal_note" not in session
        assert "mentor_id" not in session


def test_missing_summary_is_null(call):
    sessions = call("list_sessions", "P009", student_id="ST009")["data"]["sessions"]

    assert {s["session_id"]: s["summary"] for s in sessions}["S011"] is None


def test_day_first_dates_are_found(call):
    """L006 is stored as 17/12/2026."""
    response = call(
        "get_progress",
        "P002",
        student_id="ST002",
        **{"from": "2026-12-17", "to": "2026-12-17"},
    )

    [entry] = response["data"]["entries"]
    assert (entry["log_id"], entry["date"]) == ("L006", "2026-12-17")
    assert set(entry) == {"log_id", "student_id", "date", "text"}


def test_lowercase_student_id_is_found(call):
    """L010 is stored under 'st003'."""
    entries = call("get_progress", "C02", student_id="ST003")["data"]["entries"]

    assert [e["log_id"] for e in entries] == ["L010", "L009", "L011", "L012"]
    assert {e["student_id"] for e in entries} == {"ST003"}


def test_one_open_side_of_the_range(call):
    response = call(
        "get_progress", "P002", student_id="ST002", **{"from": "2026-12-17"}
    )

    assert [e["log_id"] for e in response["data"]["entries"]] == ["L006", "L057"]


def test_no_progress_is_an_empty_list(call):
    response = call("get_progress", "P015", student_id="ST015")

    assert response == {"ok": True, "data": {"entries": []}}


@pytest.mark.parametrize(
    "dates",
    [
        {"from": "2026-12-21", "to": "2026-11-01"},
        {"from": "2026-02-30"},
        {"to": "17/12/2026"},
    ],
)
def test_bad_ranges_are_refused(call, dates):
    response = call("get_progress", "P002", student_id="ST002", **dates)

    assert code(response) == "invalid_request"
