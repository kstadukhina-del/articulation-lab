"""Articulation Lab — точка входа.  Запуск:  streamlit run app.py"""
from __future__ import annotations

import streamlit as st

from articulation_lab import config, db, ui

st.set_page_config(page_title="Articulation Lab", page_icon=":material/graphic_eq:", layout="wide")
ui.setup()

P = ui.PAGES
navigation = st.navigation({
    "Лаборатория": [
        st.Page(P["home"], title="Главная", icon=":material/home:", default=True),
        st.Page(P["profile"], title="Профиль участника", icon=":material/person:"),
    ],
    "Диагностика": [
        st.Page(P["diag_en"], title="Английский язык", icon=":material/record_voice_over:"),
        st.Page(P["diag_zh"], title="Китайский язык", icon=":material/translate:"),
        st.Page(P["expert"], title="Экспертная оценка", icon=":material/fact_check:"),
    ],
    "Коррекция": [
        st.Page(P["program"], title="Коррекционная программа", icon=":material/checklist:"),
        st.Page(P["trainer"], title="Тренажёр", icon=":material/fitness_center:"),
        st.Page(P["retest"], title="Повторная диагностика", icon=":material/compare_arrows:"),
    ],
    "Результаты": [
        st.Page(P["stats"], title="Статистика", icon=":material/bar_chart:"),
    ],
})

# --- Текущий участник (боковая панель) ---
people = db.participants_df()
ids = people["id"].tolist()
labels = {
    row["id"]: f"{row['code']} · {config.GROUPS[row['grp']]}" + (" · демо" if row["is_demo"] else "")
    for row in people.to_dict("records")
}
if "pending_participant" in st.session_state:
    st.session_state["participant_id"] = st.session_state.pop("pending_participant")
if st.session_state.get("participant_id") not in ids:
    st.session_state["participant_id"] = None
# Участник хранится в обычном ключе сессии (состояние виджета Streamlit может сбрасывать
# при переходе между страницами), а виджет каждый раз синхронизируется с ним.
st.session_state["participant_select"] = st.session_state["participant_id"]


def _participant_changed() -> None:
    st.session_state["participant_id"] = st.session_state["participant_select"]


with st.sidebar:
    st.selectbox(
        "Текущий участник", [None] + ids, key="participant_select", on_change=_participant_changed,
        format_func=lambda i: "— не выбран —" if i is None else labels[i],
        placeholder="— не выбран —",
        help="Записи, оценки и упражнения привязываются к выбранному участнику.",
    )
    st.caption("Данные хранятся локально на этом компьютере. Внешние сервисы и модели ИИ не используются.")

navigation.run()
