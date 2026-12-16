"""Расчёты по экспертным оценкам: баллы по явлениям, «до/после», трудности, рекомендации.

Все функции принимают DataFrame из db.ratings_df() и не обращаются к базе —
это позволяет проверять их тестами на любых данных.
"""
from __future__ import annotations

import pandas as pd

from . import config, materials

PHEN_COLUMNS = ["participant_id", "code", "grp", "phenomenon_id", "language", "stage", "score"]


def phenomenon_scores(ratings: pd.DataFrame) -> pd.DataFrame:
    """Средний балл по явлению (среднее по применимым критериям) для участника и этапа."""
    if ratings.empty:
        return pd.DataFrame(columns=PHEN_COLUMNS)
    out = (
        ratings.groupby(["participant_id", "code", "grp", "phenomenon_id", "stage"], as_index=False)["score"]
        .mean()
    )
    out["language"] = out["phenomenon_id"].map(materials.phenomenon_language())
    return out[PHEN_COLUMNS]


def language_scores(phen: pd.DataFrame) -> pd.DataFrame:
    """Средний балл участника по языку и этапу (среднее по явлениям)."""
    if phen.empty:
        return pd.DataFrame(columns=["participant_id", "code", "grp", "language", "stage", "score"])
    return phen.groupby(["participant_id", "code", "grp", "language", "stage"], as_index=False)["score"].mean()


def participant_table(participants: pd.DataFrame, phen: pd.DataFrame) -> pd.DataFrame:
    """Сводная таблица: по строке на участника, баллы EN/ZH до и после, прирост."""
    cols = ["code", "grp", "level_en", "level_zh"]
    base = participants[["id"] + cols].rename(columns={"id": "participant_id"}).copy()
    lang = language_scores(phen)
    for language in config.LANGUAGES:
        for stage in (config.STAGE_PRE, config.STAGE_POST):
            part = lang[(lang["language"] == language) & (lang["stage"] == stage)]
            base = base.merge(
                part[["participant_id", "score"]].rename(columns={"score": f"{language}_{stage}"}),
                on="participant_id", how="left",
            )
        base[f"{language}_delta"] = base[f"{language}_post"] - base[f"{language}_pre"]
    return base


def compare_pre_post(phen: pd.DataFrame) -> pd.DataFrame:
    """Для каждой пары участник × явление: балл до, после и изменение."""
    cols = ["participant_id", "code", "grp", "phenomenon_id", "language", "pre", "post", "delta"]
    if phen.empty:
        return pd.DataFrame(columns=cols)
    wide = phen.pivot_table(
        index=["participant_id", "code", "grp", "phenomenon_id", "language"],
        columns="stage", values="score",
    ).reset_index()
    for stage in (config.STAGE_PRE, config.STAGE_POST):
        if stage not in wide.columns:
            wide[stage] = float("nan")
    wide["delta"] = wide[config.STAGE_POST] - wide[config.STAGE_PRE]
    wide.columns.name = None
    return wide[cols]


def group_means(phen: pd.DataFrame, by: str = "language") -> pd.DataFrame:
    """Средние по группам и этапам. by: 'language' или 'phenomenon_id'."""
    if phen.empty:
        return pd.DataFrame(columns=["grp", by, "stage", "mean", "n"])
    source = language_scores(phen) if by == "language" else phen
    out = (
        source.groupby(["grp", by, "stage"])["score"]
        .agg(mean="mean", n="count")
        .reset_index()
    )
    return out


def difficulty_rates(phen: pd.DataFrame, stage: str = config.STAGE_PRE,
                     threshold: float = config.THRESHOLD_DIFFICULTY) -> pd.DataFrame:
    """Доля участников группы, у которых балл по явлению ниже порога."""
    cols = ["grp", "phenomenon_id", "n", "n_difficulty", "share"]
    part = phen[phen["stage"] == stage] if not phen.empty else phen
    if part.empty:
        return pd.DataFrame(columns=cols)
    part = part.assign(difficulty=part["score"] < threshold)
    out = (
        part.groupby(["grp", "phenomenon_id"])["difficulty"]
        .agg(n="count", n_difficulty="sum")
        .reset_index()
    )
    out["share"] = out["n_difficulty"] / out["n"]
    return out[cols]


def criterion_means(ratings: pd.DataFrame, stage: str = config.STAGE_PRE) -> pd.DataFrame:
    """Средний балл по каждому критерию в каждой группе."""
    part = ratings[ratings["stage"] == stage] if not ratings.empty else ratings
    if part.empty:
        return pd.DataFrame(columns=["grp", "criterion", "mean", "n"])
    return part.groupby(["grp", "criterion"])["score"].agg(mean="mean", n="count").reset_index()


def participant_profile(phen: pd.DataFrame, participant_id: int) -> pd.DataFrame:
    """Баллы одного участника по всем явлениям материалов (включая неоценённые)."""
    comp = compare_pre_post(phen[phen["participant_id"] == participant_id] if not phen.empty else phen)
    rows = []
    for ph in materials.phenomena():
        match = comp[comp["phenomenon_id"] == ph["id"]]
        pre = match["pre"].iloc[0] if len(match) else float("nan")
        post = match["post"].iloc[0] if len(match) else float("nan")
        rows.append({
            "phenomenon_id": ph["id"], "language": ph["language"], "title": ph["title"],
            "pre": pre, "post": post, "delta": post - pre,
        })
    return pd.DataFrame(rows)


def recommendations(profile: pd.DataFrame, threshold: float = config.THRESHOLD_ATTENTION) -> list[dict]:
    """Индивидуальная программа: явления с баллом ниже порога и упражнения к ним.

    Берётся последняя имеющаяся оценка (после повторной диагностики — она, иначе первичная).
    Сортировка — от самых низких баллов.
    """
    out = []
    for row in profile.to_dict("records"):
        score = row["post"] if pd.notna(row["post"]) else row["pre"]
        if pd.isna(score) or score >= threshold:
            continue
        ph = materials.phenomenon(row["phenomenon_id"])
        out.append({
            "phenomenon_id": ph["id"],
            "language": ph["language"],
            "title": ph["title"],
            "score": float(score),
            "status": config.status_label(float(score)),
            "recommendation": ph["recommendation"],
            "exercises": materials.exercises_for(ph["id"]),
        })
    return sorted(out, key=lambda r: r["score"])
