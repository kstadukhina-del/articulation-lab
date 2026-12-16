import pandas as pd
import pytest

from articulation_lab import config, db, export, scoring


@pytest.fixture
def data():
    a = db.save_participant("A-01", config.GROUP_ANGLO, "B2", "HSK 2")
    s = db.save_participant("S-01", config.GROUP_SINO, "B1", "HSK 4")
    # англофил: /θ/ 2 -> 4, тоны 1 -> 3
    db.save_ratings(a, "en_theta", "pre", {"articulation": 2, "tongue": 2, "voicing": 2})
    db.save_ratings(a, "en_theta", "post", {"articulation": 4, "tongue": 4, "voicing": 4})
    db.save_ratings(a, "zh_tones", "pre", {"articulation": 1, "tones": 1})
    db.save_ratings(a, "zh_tones", "post", {"articulation": 3, "tones": 3})
    # синолог: /θ/ 1, тоны 5 (только первичная)
    db.save_ratings(s, "en_theta", "pre", {"articulation": 1, "tongue": 1, "voicing": 1})
    db.save_ratings(s, "zh_tones", "pre", {"articulation": 5, "tones": 5})
    return {"a": a, "s": s, "ratings": db.ratings_df()}


def test_empty_inputs_do_not_fail():
    empty = db.ratings_df()
    phen = scoring.phenomenon_scores(empty)
    assert phen.empty
    assert scoring.language_scores(phen).empty
    assert scoring.compare_pre_post(phen).empty
    assert scoring.group_means(phen).empty
    assert scoring.difficulty_rates(phen).empty
    assert scoring.criterion_means(empty).empty


def test_phenomenon_score_is_mean_of_criteria(data):
    db.save_ratings(data["a"], "en_w", "pre", {"articulation": 5, "tongue": 4, "lips": 3})
    phen = scoring.phenomenon_scores(db.ratings_df())
    row = phen[(phen["participant_id"] == data["a"]) & (phen["phenomenon_id"] == "en_w")]
    assert row["score"].iloc[0] == pytest.approx(4.0)
    assert row["language"].iloc[0] == "en"


def test_compare_pre_post(data):
    comp = scoring.compare_pre_post(scoring.phenomenon_scores(data["ratings"]))
    a_theta = comp[(comp["code"] == "A-01") & (comp["phenomenon_id"] == "en_theta")].iloc[0]
    assert (a_theta["pre"], a_theta["post"], a_theta["delta"]) == (2, 4, 2)
    s_theta = comp[(comp["code"] == "S-01") & (comp["phenomenon_id"] == "en_theta")].iloc[0]
    assert pd.isna(s_theta["post"]) and pd.isna(s_theta["delta"])


def test_participant_table(data):
    phen = scoring.phenomenon_scores(data["ratings"])
    table = scoring.participant_table(db.participants_df(), phen).set_index("code")
    assert table.loc["A-01", "en_pre"] == 2 and table.loc["A-01", "en_post"] == 4
    assert table.loc["A-01", "zh_delta"] == 2
    assert pd.isna(table.loc["S-01", "en_post"])


def test_group_means(data):
    phen = scoring.phenomenon_scores(data["ratings"])
    means = scoring.group_means(phen, by="language")
    row = means[(means["grp"] == config.GROUP_SINO) & (means["language"] == "zh") & (means["stage"] == "pre")]
    assert row["mean"].iloc[0] == 5 and row["n"].iloc[0] == 1
    by_ph = scoring.group_means(phen, by="phenomenon_id")
    assert set(by_ph["phenomenon_id"]) == {"en_theta", "zh_tones"}


def test_difficulty_rates(data):
    rates = scoring.difficulty_rates(scoring.phenomenon_scores(data["ratings"])).set_index(["grp", "phenomenon_id"])
    assert rates.loc[(config.GROUP_ANGLO, "zh_tones"), "share"] == 1.0
    assert rates.loc[(config.GROUP_SINO, "zh_tones"), "share"] == 0.0
    assert rates.loc[(config.GROUP_SINO, "en_theta"), "n_difficulty"] == 1


def test_recommendations_follow_low_scores(data):
    phen = scoring.phenomenon_scores(data["ratings"])
    # синолог: трудность только с /θ/
    recs = scoring.recommendations(scoring.participant_profile(phen, data["s"]))
    assert [r["phenomenon_id"] for r in recs] == ["en_theta"]
    assert recs[0]["exercises"] and "межзубн" in recs[0]["recommendation"]
    # англофил: после повторной диагностики /θ/ = 4 (в норме), тоны = 3 (ещё в программе)
    recs = scoring.recommendations(scoring.participant_profile(phen, data["a"]))
    assert [r["phenomenon_id"] for r in recs] == ["zh_tones"]
    assert recs[0]["score"] == 3


def test_recommendations_empty_without_ratings():
    pid = db.save_participant("N-01", config.GROUP_ANGLO, "B2", "HSK 2")
    profile = scoring.participant_profile(scoring.phenomenon_scores(db.ratings_df()), pid)
    assert scoring.recommendations(profile) == []


def test_export_csv_and_excel(data):
    ratings = data["ratings"]
    participants = db.participants_df()
    sheet = export.ratings_sheet(ratings)
    assert len(sheet) == len(ratings)
    csv = export.to_csv(sheet)
    assert csv.startswith(b"\xef\xbb\xbf") and "Англофилы".encode("utf-8") in csv
    xlsx = export.to_excel(participants, ratings, "Реальные данные")
    book = pd.read_excel(pd.io.common.BytesIO(xlsx), sheet_name=None)
    assert {"Описание", "Участники", "Оценки", "До и после", "Группы"} == set(book)
    assert len(book["Участники"]) == 2
