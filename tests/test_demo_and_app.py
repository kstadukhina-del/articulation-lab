from pathlib import Path

import pandas as pd
import pytest

from articulation_lab import config, db, demo, materials, scoring, ui

ROOT = Path(__file__).resolve().parent.parent


def test_demo_files_are_marked_and_consistent():
    participants = pd.read_csv(demo.PARTICIPANTS_CSV)
    ratings = pd.read_csv(demo.RATINGS_CSV)
    assert participants["code"].str.startswith("DEMO-").all()
    assert set(participants["grp"]) == set(config.GROUPS)
    assert set(ratings["code"]) == set(participants["code"])
    assert ratings["score"].between(0, 5).all()
    for ph_id, part in ratings.groupby("phenomenon_id"):
        assert set(part["criterion"]) == set(materials.phenomenon(ph_id)["criteria"])


def test_demo_load_is_flagged_and_removable():
    real = db.save_participant("R-001", config.GROUP_ANGLO, "B2", "HSK 2")
    db.save_ratings(real, "en_theta", "pre", {"articulation": 3})
    n = demo.load_demo()
    assert n == len(db.participants_df(demo=True)) and demo.demo_loaded()
    # демо не попадает в выборку реальных данных
    assert set(db.ratings_df(demo=False)["code"]) == {"R-001"}
    assert db.ratings_df(demo=True)["code"].str.startswith("DEMO-").all()
    phen = scoring.phenomenon_scores(db.ratings_df(demo=True))
    assert set(phen["stage"]) == {"pre", "post"}
    demo.remove_demo()
    assert not demo.demo_loaded()
    assert len(db.participants_df()) == 1


def test_all_pages_exist():
    for path in ui.PAGES.values():
        assert (ROOT / path).exists(), path


def _run(page: str, participant: int | None = None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    if participant is not None:
        at.session_state["pending_participant"] = participant
    at.run()
    if page != "home":
        at.switch_page(ui.PAGES[page])
        at.run()
    return at


@pytest.mark.parametrize("page", list(ui.PAGES))
def test_pages_render_on_empty_database(page):
    at = _run(page)
    assert not at.exception, at.exception


@pytest.mark.parametrize("page", list(ui.PAGES))
def test_pages_render_with_demo_participant(page):
    demo.load_demo()
    pid = db.get_participant_by_code("DEMO-A01")["id"]
    at = _run(page, pid)
    assert not at.exception, at.exception


def test_profile_form_creates_participant():
    at = _run("profile")
    at.text_input[0].set_value("T-100")
    at.radio[0].set_value(config.GROUP_SINO)
    at.button[0].click().run()
    assert not at.exception
    person = db.get_participant_by_code("T-100")
    assert person and person["grp"] == config.GROUP_SINO and person["is_demo"] == 0
