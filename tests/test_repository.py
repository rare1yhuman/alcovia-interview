import pytest

from app.repository import (
    Repository,
    build_id_index,
    build_session_index,
    load_source_data,
    parse_progress_date,
)

ORIGINAL = "2026-12-29T16:30:00+05:30"
MOVED = "2026-12-30T17:00:00+05:30"


def test_restore_undoes_a_session_change() -> None:
    source = load_source_data()
    repo = Repository(source)

    repo.sessions["S005"]["start"] = MOVED

    baseline = build_session_index(source["sessions"])
    assert baseline["S005"]["start"] == ORIGINAL

    repo.restore()

    assert repo.sessions["S005"]["start"] == ORIGINAL
    assert len(repo.students) == 15
    assert len(repo.sessions) == 68


def test_live_list_uses_the_current_session() -> None:
    source = load_source_data()
    repo = Repository(source)

    def starts() -> list[str]:
        return [
            repo.sessions[key]["start"]
            for key in repo.sessions_by_student["ST014"]
            if key == "S005"
        ]

    assert starts() == [ORIGINAL]
    repo.sessions["S005"]["start"] = MOVED
    assert starts() == [MOVED]
    assert build_session_index(source["sessions"])["S005"]["start"] == ORIGINAL

    repo.restore()
    assert starts() == [repo.sessions["S005"]["start"]] == [ORIGINAL]
    assert sum(map(len, repo.progress_by_student.values())) == 57


def test_records_that_disagree_stop_the_app() -> None:
    """An exact copy is safe to drop. Two versions of one record are not."""
    with pytest.raises(ValueError, match="S001"):
        build_session_index(
            [
                {"session_id": "S001", "start": ORIGINAL},
                {"session_id": "S001", "start": MOVED},
            ]
        )

    with pytest.raises(ValueError, match="ST001"):
        build_id_index([{"student_id": "ST001"}] * 2, "student_id")


def test_unknown_date_format_is_an_error() -> None:
    with pytest.raises(ValueError, match="Dec 17"):
        parse_progress_date("Dec 17")
