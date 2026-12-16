"""Графики Plotly."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from . import config, materials

BLUE, VIOLET = "#2563EB", "#7C3AED"
LIGHT = {"#2563EB": "#BFDBFE", "#7C3AED": "#DDD6FE"}
GROUP_COLOR = {config.GROUP_ANGLO: BLUE, config.GROUP_SINO: VIOLET}


def _layout(fig: go.Figure, height: int = 380, y_title: str = "Средний балл (0–5)", y_range=(0, 5)) -> go.Figure:
    fig.update_layout(
        height=height, barmode="group", plot_bgcolor="white",
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        yaxis=dict(title=y_title, range=list(y_range), gridcolor="#F3F4F6"),
        xaxis=dict(tickfont=dict(size=13)),
    )
    return fig


def _txt(values, digits: int = 1) -> list[str]:
    """Подписи столбцов; пропуски остаются пустыми."""
    return ["" if pd.isna(v) else f"{v:.{digits}f}" for v in values]


def _short(ids) -> list[str]:
    short = materials.phenomenon_short()
    return [short[i] for i in ids]


def pre_post_participant(profile: pd.DataFrame) -> go.Figure:
    """Один участник: балл по каждому явлению до и после."""
    fig = go.Figure()
    x = _short(profile["phenomenon_id"])
    fig.add_bar(x=x, y=profile["pre"], name="До коррекции", marker_color="#C7D2FE",
                text=_txt(profile["pre"], 1), textposition="outside")
    fig.add_bar(x=x, y=profile["post"], name="После коррекции", marker_color="#4F46E5",
                text=_txt(profile["post"], 1), textposition="outside")
    return _layout(fig, y_range=(0, 5.6))


def groups_by_language(means: pd.DataFrame) -> go.Figure:
    """Средние по языкам: группы × этап (до — светлый, после — насыщенный)."""
    fig = go.Figure()
    for grp, color in GROUP_COLOR.items():
        for stage, shade in ((config.STAGE_PRE, LIGHT[color]), (config.STAGE_POST, color)):
            part = means[(means["grp"] == grp) & (means["stage"] == stage)]
            if part.empty:
                continue
            fig.add_bar(
                x=part["language"].map(config.LANGUAGES), y=part["mean"],
                name=f"{config.GROUPS[grp]} · {config.STAGE_SHORT[stage].lower()}",
                marker_color=shade, text=_txt(part["mean"], 2), textposition="outside",
            )
    return _layout(fig, y_range=(0, 5.6))


def groups_by_phenomenon(means: pd.DataFrame, stage: str) -> go.Figure:
    """Средний балл по каждому явлению в двух группах на выбранном этапе."""
    fig = go.Figure()
    order = [p["id"] for p in materials.phenomena()]
    for grp, color in GROUP_COLOR.items():
        part = means[(means["grp"] == grp) & (means["stage"] == stage)].set_index("phenomenon_id")
        part = part.reindex([i for i in order if i in part.index])
        if part.empty:
            continue
        fig.add_bar(x=_short(part.index), y=part["mean"], name=config.GROUPS[grp], marker_color=color,
                    text=_txt(part["mean"], 1), textposition="outside")
    return _layout(fig, height=400, y_range=(0, 5.6))


def pre_post_by_phenomenon(means: pd.DataFrame, grp: str) -> go.Figure:
    """Одна группа: средний балл по явлениям до и после."""
    fig = go.Figure()
    color = GROUP_COLOR[grp]
    order = [p["id"] for p in materials.phenomena()]
    for stage, shade in ((config.STAGE_PRE, LIGHT[color]), (config.STAGE_POST, color)):
        part = means[(means["grp"] == grp) & (means["stage"] == stage)].set_index("phenomenon_id")
        part = part.reindex([i for i in order if i in part.index])
        if part.empty:
            continue
        fig.add_bar(x=_short(part.index), y=part["mean"], name=config.STAGES[stage], marker_color=shade,
                    text=_txt(part["mean"], 1), textposition="outside")
    return _layout(fig, height=400, y_range=(0, 5.6))


def difficulties(rates: pd.DataFrame) -> go.Figure:
    """Доля участников с выраженной трудностью по каждому явлению, по группам."""
    fig = go.Figure()
    totals = rates.groupby("phenomenon_id")["share"].mean().sort_values()
    order = list(totals.index)
    titles = materials.phenomenon_titles()
    for grp, color in GROUP_COLOR.items():
        part = rates[rates["grp"] == grp].set_index("phenomenon_id").reindex(order)
        fig.add_bar(
            y=[titles[i] for i in order], x=part["share"] * 100, name=config.GROUPS[grp],
            orientation="h", marker_color=color,
            text=[f"{v:.0f} %" if pd.notna(v) else "" for v in part["share"] * 100],
            textposition="outside",
        )
    fig.update_layout(
        height=120 + 46 * len(order), barmode="group", plot_bgcolor="white",
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        xaxis=dict(title="Доля участников группы, %", range=[0, 112], gridcolor="#F3F4F6"),
    )
    return fig


def criteria(means: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    order = [c for c in config.CRITERIA if c in set(means["criterion"])]
    for grp, color in GROUP_COLOR.items():
        part = means[means["grp"] == grp].set_index("criterion").reindex(order)
        fig.add_bar(x=[config.CRITERIA[c] for c in order], y=part["mean"], name=config.GROUPS[grp],
                    marker_color=color, text=_txt(part["mean"], 1), textposition="outside")
    return _layout(fig, y_range=(0, 5.6))
