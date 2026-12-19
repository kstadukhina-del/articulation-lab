from articulation_lab import config, materials


def test_required_phenomena_present():
    ids = {p["id"] for p in materials.phenomena()}
    assert {"en_theta", "en_eth", "en_w", "en_i_ii"} <= ids
    assert {"zh_aspiration", "zh_retroflex", "zh_tones", "zh_initials_finals"} <= ids


def test_ids_unique():
    item_ids = [it["id"] for lang in config.LANGUAGES for it in materials.items(lang)]
    ex_item_ids = [it["id"] for ex in materials.exercises() for it in ex["items"]]
    all_ids = item_ids + ex_item_ids
    assert len(all_ids) == len(set(all_ids))
    ex_ids = [ex["id"] for ex in materials.exercises()]
    assert len(ex_ids) == len(set(ex_ids))


def test_criteria_are_known():
    for ph in materials.phenomena():
        assert ph["criteria"], ph["id"]
        assert set(ph["criteria"]) <= set(config.CRITERIA), ph["id"]
    # тоны оцениваются только в китайском
    for ph in materials.phenomena("en"):
        assert "tones" not in ph["criteria"]


def test_all_six_criteria_used():
    used = {c for ph in materials.phenomena() for c in ph["criteria"]}
    assert used == set(config.CRITERIA)


def test_items_have_required_fields():
    for item in materials.items("en"):
        assert item["text"] and item["ipa"]
    for item in materials.items("zh"):
        assert item["hanzi"] and item["pinyin"] and item["ipa"]


def test_every_phenomenon_has_exercise_and_recommendation():
    for ph in materials.phenomena():
        assert ph["recommendation"]
        assert materials.exercises_for(ph["id"]), ph["id"]


def test_exercises_reference_existing_phenomena():
    ids = {p["id"] for p in materials.phenomena()}
    for ex in materials.exercises():
        assert ex["phenomenon"] in ids
        assert ex["language"] == materials.phenomenon(ex["phenomenon"])["language"]
        assert ex["instruction"] and ex["items"]
        for item in ex["items"]:
            assert item["label"] and item["tts"]


def test_tone_items():
    tones = sorted(it["tone"] for it in materials.items("zh") if it.get("tone"))
    assert tones == [1, 2, 3, 4]


def test_audio_source_label(tmp_path, monkeypatch):
    from articulation_lab import config, materials

    monkeypatch.setattr(config, "DICTOR_AUDIO_DIR", tmp_path)
    assert materials.audio_source("en_theta_think") is None
    (tmp_path / "sources.json").write_text('{"en_theta_think": "синтезированная речь"}', encoding="utf-8")
    assert materials.audio_source("en_theta_think") == "синтезированная речь"
    assert materials.audio_source("zh_tone_ma1") is None
    (tmp_path / "sources.json").write_text("не json", encoding="utf-8")
    assert materials.audio_source("en_theta_think") is None
