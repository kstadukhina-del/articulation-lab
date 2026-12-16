import pytest

from articulation_lab import config, db


def make(code="T-001", grp=config.GROUP_ANGLO):
    return db.save_participant(code, grp, "B2", "HSK 2")


def test_participant_saved_and_updated():
    pid = make()
    person = db.get_participant(pid)
    assert person["code"] == "T-001" and person["grp"] == config.GROUP_ANGLO and person["is_demo"] == 0
    same = db.save_participant("T-001", config.GROUP_SINO, "B1", "HSK 4")
    assert same == pid
    assert db.get_participant(pid)["grp"] == config.GROUP_SINO
    assert len(db.participants_df()) == 1


@pytest.mark.parametrize("code", ["", "ab", "Иванов", "a b c", "x" * 21])
def test_invalid_code_rejected(code):
    with pytest.raises(ValueError):
        db.save_participant(code, config.GROUP_ANGLO, "B2", "HSK 2")


def test_unknown_group_rejected():
    with pytest.raises(ValueError):
        db.save_participant("T-002", "other", "B2", "HSK 2")


def test_recording_file_and_link(isolated_data):
    pid = make()
    path = db.save_recording(pid, "en_theta_think", config.STAGE_PRE, b"RIFFfake")
    assert path.exists() and path.suffix == ".wav"
    assert isolated_data in path.parents
    rec = db.get_recording(pid, "en_theta_think", config.STAGE_PRE)
    assert rec["abs_path"] == path and not rec["path"].startswith("/")
    assert db.recorded_items(pid, config.STAGE_PRE) == {"en_theta_think"}
    assert db.get_recording(pid, "en_theta_think", config.STAGE_POST) is None
    # повторная запись заменяет прежнюю
    db.save_recording(pid, "en_theta_think", config.STAGE_PRE, b"RIFFnew")
    assert path.read_bytes() == b"RIFFnew"
    assert len(db.recordings_df()) == 1


def test_ratings_upsert_and_validation():
    pid = make()
    db.save_ratings(pid, "en_theta", config.STAGE_PRE, {"articulation": 2, "tongue": 3}, "замена на [с]")
    db.save_ratings(pid, "en_theta", config.STAGE_PRE, {"articulation": 4}, "лучше")
    got = db.get_ratings(pid, "en_theta", config.STAGE_PRE)
    assert got["scores"] == {"articulation": 4, "tongue": 3}
    assert len(db.ratings_df()) == 2
    with pytest.raises(ValueError):
        db.save_ratings(pid, "en_theta", config.STAGE_PRE, {"articulation": 6})
    with pytest.raises(ValueError):
        db.save_ratings(pid, "en_theta", config.STAGE_PRE, {"unknown": 3})
    with pytest.raises(ValueError):
        db.save_ratings(pid, "en_theta", config.STAGE_TRAINING, {"articulation": 3})


def test_exercise_progress():
    pid = make()
    assert db.get_progress(pid) == {}
    assert db.add_exercise_repeat(pid, "ex_en_theta") == 1
    assert db.add_exercise_repeat(pid, "ex_en_theta") == 2
    db.set_exercise_done(pid, "ex_en_theta", True)
    state = db.get_progress(pid)["ex_en_theta"]
    assert state["done"] == 1 and state["repeats"] == 2


def test_delete_participant_removes_everything():
    pid = make()
    path = db.save_recording(pid, "en_w_water", config.STAGE_PRE, b"RIFF")
    db.save_ratings(pid, "en_w", config.STAGE_PRE, {"lips": 3})
    db.delete_participant(pid)
    assert db.get_participant(pid) is None
    assert not path.exists()
    assert db.ratings_df().empty and db.recordings_df().empty


def test_demo_filter():
    make("T-001")
    db.save_participant("DEMO-X01", config.GROUP_SINO, "B1", "HSK 4", is_demo=True)
    assert list(db.participants_df(demo=False)["code"]) == ["T-001"]
    assert list(db.participants_df(demo=True)["code"]) == ["DEMO-X01"]
    assert db.delete_demo() == 1
    assert len(db.participants_df()) == 1
