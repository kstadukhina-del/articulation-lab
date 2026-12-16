"""Выгрузка результатов в CSV и Excel."""
from __future__ import annotations

import io

import pandas as pd

from . import config, materials, scoring

_PARTICIPANT_COLS = {
    "code": "Код участника", "grp": "Группа", "level_en": "Уровень EN", "level_zh": "Уровень ZH",
    "en_pre": "EN до", "en_post": "EN после", "en_delta": "EN изменение",
    "zh_pre": "ZH до", "zh_post": "ZH после", "zh_delta": "ZH изменение",
}


def _groups(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "grp" in df.columns:
        df["grp"] = df["grp"].map(config.GROUPS).fillna(df["grp"])
    return df


def participants_sheet(participants: pd.DataFrame, phen: pd.DataFrame) -> pd.DataFrame:
    table = _groups(scoring.participant_table(participants, phen))
    return table[list(_PARTICIPANT_COLS)].rename(columns=_PARTICIPANT_COLS).round(2)


def ratings_sheet(ratings: pd.DataFrame) -> pd.DataFrame:
    df = _groups(ratings)
    if df.empty:
        return pd.DataFrame(columns=["Код участника", "Группа", "Язык", "Явление", "Этап", "Критерий", "Балл", "Комментарий"])
    return pd.DataFrame({
        "Код участника": df["code"],
        "Группа": df["grp"],
        "Язык": df["phenomenon_id"].map(materials.phenomenon_language()).map(config.LANGUAGES),
        "Явление": df["phenomenon_id"].map(materials.phenomenon_titles()),
        "Этап": df["stage"].map(config.STAGES),
        "Критерий": df["criterion"].map(config.CRITERIA),
        "Балл": df["score"],
        "Комментарий": df["comment"],
    }).sort_values(["Код участника", "Этап", "Явление", "Критерий"]).reset_index(drop=True)


def comparison_sheet(phen: pd.DataFrame) -> pd.DataFrame:
    comp = _groups(scoring.compare_pre_post(phen))
    return pd.DataFrame({
        "Код участника": comp["code"],
        "Группа": comp["grp"],
        "Язык": comp["language"].map(config.LANGUAGES),
        "Явление": comp["phenomenon_id"].map(materials.phenomenon_titles()),
        "До": comp["pre"].round(2),
        "После": comp["post"].round(2),
        "Изменение": comp["delta"].round(2),
    })


def groups_sheet(phen: pd.DataFrame) -> pd.DataFrame:
    means = _groups(scoring.group_means(phen, by="phenomenon_id"))
    return pd.DataFrame({
        "Группа": means["grp"],
        "Явление": means["phenomenon_id"].map(materials.phenomenon_titles()),
        "Этап": means["stage"].map(config.STAGES),
        "Средний балл": means["mean"].round(2),
        "Число участников": means["n"],
    })


def to_csv(df: pd.DataFrame) -> bytes:
    """CSV в UTF-8 с BOM, чтобы кириллица корректно открывалась в Excel."""
    return df.to_csv(index=False).encode("utf-8-sig")


def to_excel(participants: pd.DataFrame, ratings: pd.DataFrame, data_label: str) -> bytes:
    phen = scoring.phenomenon_scores(ratings)
    info = pd.DataFrame({
        "Параметр": ["Проект", "Источник данных", "Шкала", "Балл по явлению", "Балл по языку"],
        "Значение": [
            "Articulation Lab",
            data_label,
            "Экспертная оценка 0–5 по применимым критериям",
            "Среднее по применимым критериям",
            "Среднее по явлениям языка",
        ],
    })
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        info.to_excel(writer, sheet_name="Описание", index=False)
        participants_sheet(participants, phen).to_excel(writer, sheet_name="Участники", index=False)
        ratings_sheet(ratings).to_excel(writer, sheet_name="Оценки", index=False)
        comparison_sheet(phen).to_excel(writer, sheet_name="До и после", index=False)
        groups_sheet(phen).to_excel(writer, sheet_name="Группы", index=False)
    return buffer.getvalue()
