import pytest

from tests.conftest import SAMPLES, code

NEW = "2026-12-28T17:30:00+05:30"


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample["tool"])
def test_sample_calls(client, sample):
    response = client.post(f"/tools/{sample['tool']}", json=sample["request"]).json()
    expected = sample["response"]

    if sample["tool"] == "search_faqs":  # extra relevant entries are allowed
        response["data"]["results"] = response["data"]["results"][:1]
    for kind, id_field in [("task", "task_id"), ("feedback", "feedback_id")]:
        if kind in expected["data"]:  # any unique ID is allowed
            assert response["data"][kind][id_field]
            response["data"][kind][id_field] = expected["data"][kind][id_field]

    assert response == expected


def test_directory_matches_the_samples(client):
    tools = client.get("/tools").json()

    assert [t["name"] for t in tools] == [s["tool"] for s in SAMPLES]
    for tool, sample in zip(tools, SAMPLES, strict=True):
        assert tool["description"]
        assert set(sample["request"]["args"]) <= set(tool["parameters"]["properties"])


def test_directory_uses_the_public_field_names(client):
    [tool] = [t for t in client.get("/tools").json() if t["name"] == "get_progress"]

    assert set(tool["parameters"]["properties"]) == {"student_id", "from", "to"}
    assert tool["parameters"]["required"] == ["student_id"]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_roadmap", {}),  # student_id is missing
        ("get_roadmap", {"student_id": 1}),
        ("list_sessions", {"student_id": "ST001", "status": "tomorrow"}),
        ("list_students", {"role": "coach"}),  # arguments cannot change the role
    ],
)
def test_bad_arguments_are_refused(call, tool, args):
    assert code(call(tool, "ST001", **args)) == "invalid_request"


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"{}",
        b'{"caller_id": "P001", "role": "admin", "args": {}}',
        b'{"caller_id": "P001", "role": "parent"}',
    ],
)
def test_bad_envelopes_use_the_agreed_error_format(client, body):
    response = client.post(
        "/tools/list_students",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert code(response.json()) == "invalid_request"


def test_unknown_tool_is_not_found(call):
    assert code(call("delete_student", "P001")) == "not_found"


def test_reset_restores_sessions_moves_and_log(client, call, log):
    def move(day):
        return call(
            "reschedule_session",
            "P014",
            session_id="S005",
            new_datetime=f"2026-12-{day}T10:00:00+05:30",
        )

    assert [move(day)["ok"] for day in (22, 23, 24, 25)] == [True, True, True, False]

    for _ in range(2):  # a second reset changes nothing more
        assert client.post("/reset").json()["ok"] is True
        assert log() == []

    sessions = call("list_sessions", "P014", student_id="ST014")["data"]["sessions"]
    assert "2026-12-29T16:30:00+05:30" in [s["start"] for s in sessions]
    assert move(22)["ok"] is True
    assert len(log()) == 1


def test_mixed_actions_then_reset(client, call, log):
    for sample in SAMPLES[5:]:
        result = client.post("/tools/" + sample["tool"], json=sample["request"])
        assert result.json()["ok"] is True
    assert len(log()) == 3
    refused = call("reschedule_session", "P001", session_id="S005", new_datetime=NEW)
    assert code(refused) == "forbidden"
    assert len(log()) == 3

    def times():
        rows = call("list_sessions", "P014", student_id="ST014")["data"]["sessions"]
        return [row["start"] for row in rows if row["session_id"] == "S005"]

    assert times() == [NEW]
    for _ in range(2):
        assert client.post("/reset").json()["ok"] is True
        assert times() == ["2026-12-29T16:30:00+05:30"]
        assert log() == []
