"""Диагностика китайского произношения (первичная)."""
import streamlit as st

from articulation_lab import config, ui

ui.page_header("Диагностика: китайский язык",
               "Первичный фонетический тест (путунхуа): придыхание, ретрофлексные и альвеолярные "
               "согласные, тоны, инициали и финали.")
person = ui.require_participant()
if person:
    st.caption(f"Участник: {ui.participant_caption(person)}")
    ui.render_diagnostics("zh", config.STAGE_PRE, person)
