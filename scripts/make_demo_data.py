"""Генератор демонстрационных данных (синтетика, не результаты исследования).

Запуск из корня проекта:  python scripts/make_demo_data.py
Результат детерминирован (фиксированное зерно) и записывается в demo_data/.
Заложенные в генератор различия между группами — произвольное допущение,
нужное только для того, чтобы графики и сравнения было на чём показать.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from articulation_lab import config, materials  # noqa: E402

SEED = 20260101
N_PER_GROUP = 8

# условная «базовая» успешность по языку для группы (шкала 0–5)
BASE = {
    (config.GROUP_ANGLO, "en"): 3.6, (config.GROUP_ANGLO, "zh"): 2.7,
    (config.GROUP_SINO, "en"): 2.9, (config.GROUP_SINO, "zh"): 3.5,
}
OFFSET = {
    "en_theta": -0.5, "en_eth": -0.7, "en_w": 0.2, "en_i_ii": -0.2, "en_ae_e": -0.3, "en_ng": 0.1,
    "zh_aspiration": -0.3, "zh_retroflex": -0.5, "zh_tones": -0.4, "zh_initials_finals": 0.1,
}
LEVELS = {
    (config.GROUP_ANGLO, "en"): ["B2", "C1", "B2", "C1", "B2", "B2", "C1", "B1"],
    (config.GROUP_ANGLO, "zh"): ["HSK 2", "HSK 3", "HSK 2", "HSK 3", "HSK 1", "HSK 2", "HSK 3", "HSK 2"],
    (config.GROUP_SINO, "en"): ["B1", "B1", "A2", "B2", "B1", "A2", "B1", "B2"],
    (config.GROUP_SINO, "zh"): ["HSK 4", "HSK 5", "HSK 4", "HSK 5", "HSK 4", "HSK 3", "HSK 4", "HSK 5"],
}


def main() -> None:
    rng = np.random.default_rng(SEED)
    participants, ratings = [], []
    for grp, letter in ((config.GROUP_ANGLO, "A"), (config.GROUP_SINO, "S")):
        for i in range(N_PER_GROUP):
            code = f"DEMO-{letter}{i + 1:02d}"
            participants.append({
                "code": code, "grp": grp,
                "level_en": LEVELS[(grp, "en")][i], "level_zh": LEVELS[(grp, "zh")][i],
            })
            ability = rng.normal(0, 0.35)
            for ph in materials.phenomena():
                level = BASE[(grp, ph["language"])] + OFFSET[ph["id"]] + ability
                for criterion in ph["criteria"]:
                    pre = int(np.clip(round(level + rng.normal(0, 0.7)), 0, 5))
                    gain = max(0.0, rng.normal(0.8, 0.6))
                    post = int(np.clip(round(pre + gain), 0, 5))
                    for stage, score in ((config.STAGE_PRE, pre), (config.STAGE_POST, post)):
                        ratings.append({
                            "code": code, "phenomenon_id": ph["id"], "stage": stage,
                            "criterion": criterion, "score": score,
                        })
    config.DEMO_DIR.mkdir(exist_ok=True)
    pd.DataFrame(participants).to_csv(config.DEMO_DIR / "demo_participants.csv", index=False)
    pd.DataFrame(ratings).to_csv(config.DEMO_DIR / "demo_ratings.csv", index=False)
    print(f"participants: {len(participants)}, ratings: {len(ratings)}")


if __name__ == "__main__":
    main()
