from app.repository import Repository, build_session_index, load_source_data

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
