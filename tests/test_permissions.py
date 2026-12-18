import pytest

from app.repository import load_source_data
from tests.conftest import code


@pytest.mark.parametrize(
    ("caller", "student"),
    [
        ("ST001", "ST001"),  # a teen and their own record
        ("P004", "ST005"),  # one parent, two children with different coaches
        ("P004", "ST006"),
        ("P006", "ST008"),  # two parents, one child
        ("P007", "ST008"),
        ("C02", "ST003"),
        ("P013", "ST013"),  # a paused student keeps their history
    ],
)
def test_allowed(call, caller, student):
    assert call("get_roadmap", caller, student_id=student)["ok"] is True


@pytest.mark.parametrize(
    ("caller", "student"),
    [
        ("ST001", "ST002"),
        ("P007", "ST012"),
        ("C01", "ST003"),
        ("ST999", "ST001"),  # a caller who does not exist
        ("P001", "ST999"),  # a student who does not exist: same answer
    ],
)
@pytest.mark.parametrize("tool", ["get_roadmap", "list_sessions", "get_progress"])
def test_denied_reads_say_nothing(call, tool, caller, student):
    response = call(tool, caller, student_id=student)

    assert code(response) == "forbidden"
    assert response["error"]["message"] == "This caller does not have access."


@pytest.mark.parametrize(
    ("caller_id", "role"), [("P001", "coach"), ("ST001", "parent")]
)
def test_id_must_match_the_role(client, caller_id, role):
    body = {"caller_id": caller_id, "role": role, "args": {}}

    assert code(client.post("/tools/list_students", json=body).json()) == "forbidden"


def test_parent_lists_only_their_children(call):
    students = call("list_students", "P004")["data"]["students"]

    assert [s["student_id"] for s in students] == ["ST005", "ST006"]


def test_both_sides_of_every_link_agree():
    """Access uses the student record, so the parent and coach files must match it."""
    data = load_source_data()

    for parent in data["parents"]:
        linked = [
            s["student_id"]
            for s in data["students"]
            if parent["parent_id"] in s["parent_ids"]
        ]
        assert linked == parent["student_ids"]

    for coach in data["coaches"]:
        assigned = [
            s["student_id"]
            for s in data["students"]
            if s["coach_id"] == coach["coach_id"]
        ]
        assert assigned == coach["student_ids"]
