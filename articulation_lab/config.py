"""Константы и пути проекта."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATERIALS_DIR = ROOT / "materials"
DICTOR_AUDIO_DIR = MATERIALS_DIR / "audio"
DEMO_DIR = ROOT / "demo_data"


def data_dir() -> Path:
    """Папка с базой и записями. Переопределяется переменной ARTLAB_DATA_DIR."""
    path = Path(os.environ.get("ARTLAB_DATA_DIR", ROOT / "data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "articulation.db"


def recordings_dir() -> Path:
    path = data_dir() / "recordings"
    path.mkdir(parents=True, exist_ok=True)
    return path


# --- Экспериментальные группы -------------------------------------------------
GROUP_ANGLO = "anglophile"
GROUP_SINO = "sinologist"
GROUPS = {
    GROUP_ANGLO: "Англофилы",
    GROUP_SINO: "Синологи",
}
GROUP_DESCRIPTIONS = {
    GROUP_ANGLO: "русский — родной, английский — первый иностранный, китайский — второй",
    GROUP_SINO: "русский — родной, китайский — первый иностранный, английский — второй",
}
GROUP_COLORS = {"Англофилы": "#2563EB", "Синологи": "#7C3AED"}

LEVELS_EN = ["A1", "A2", "B1", "B2", "C1", "C2"]
LEVELS_ZH = ["HSK 1", "HSK 2", "HSK 3", "HSK 4", "HSK 5", "HSK 6"]

# --- Этапы --------------------------------------------------------------------
STAGE_PRE = "pre"
STAGE_POST = "post"
STAGE_TRAINING = "training"
STAGES = {STAGE_PRE: "Первичная диагностика", STAGE_POST: "Повторная диагностика"}
STAGE_SHORT = {STAGE_PRE: "До", STAGE_POST: "После"}

LANGUAGES = {"en": "Английский", "zh": "Китайский"}

# --- Критерии экспертной оценки (шкала 0–5) -----------------------------------
CRITERIA = {
    "articulation": "Правильность артикуляции",
    "tongue": "Положение языка",
    "lips": "Положение губ",
    "aspiration": "Придыхание (наличие / отсутствие)",
    "voicing": "Голосообразование",
    "tones": "Точность тонов (китайский)",
}
SCORE_MIN, SCORE_MAX = 0, 5
SCALE_HINT = (
    "0 — не воспроизводит; 1 — грубая ошибка; 2 — выраженная ошибка; "
    "3 — заметная неточность; 4 — незначительная неточность; 5 — нормативно"
)

# Пороги интерпретации среднего балла по явлению
THRESHOLD_DIFFICULTY = 3.0   # ниже — выраженная трудность
THRESHOLD_ATTENTION = 4.0    # ниже — требует внимания (попадает в коррекционную программу)


def status_label(score: float | None) -> str:
    if score is None:
        return "нет оценки"
    if score < THRESHOLD_DIFFICULTY:
        return "выраженная трудность"
    if score < THRESHOLD_ATTENTION:
        return "требует внимания"
    return "в норме"
