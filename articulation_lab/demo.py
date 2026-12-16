"""Демонстрационные данные.

ВНИМАНИЕ: это синтетические данные, созданные генератором случайных чисел
(scripts/make_demo_data.py). Они не получены от реальных участников и не отражают
результатов исследования. В базе они помечаются флагом is_demo = 1, коды начинаются с «DEMO-».
"""
from __future__ import annotations

import pandas as pd

from . import config, db

DEMO_PREFIX = "DEMO-"
PARTICIPANTS_CSV = config.DEMO_DIR / "demo_participants.csv"
RATINGS_CSV = config.DEMO_DIR / "demo_ratings.csv"


def demo_loaded() -> bool:
    return not db.participants_df(demo=True).empty


def load_demo() -> int:
    """Загружает демо-участников и их оценки из demo_data/. Возвращает число участников."""
    participants = pd.read_csv(PARTICIPANTS_CSV)
    ratings = pd.read_csv(RATINGS_CSV)
    ids = {}
    for row in participants.to_dict("records"):
        if not str(row["code"]).startswith(DEMO_PREFIX):
            raise ValueError("Код демонстрационного участника должен начинаться с DEMO-")
        ids[row["code"]] = db.save_participant(
            row["code"], row["grp"], row["level_en"], row["level_zh"], is_demo=True
        )
    for (code, phenomenon_id, stage), part in ratings.groupby(["code", "phenomenon_id", "stage"]):
        scores = dict(zip(part["criterion"], part["score"].astype(int)))
        db.save_ratings(ids[code], phenomenon_id, stage, scores, comment="демонстрационные данные")
    return len(ids)


def remove_demo() -> int:
    return db.delete_demo()
