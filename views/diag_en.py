"""Диагностика английского произношения (первичная)."""
import streamlit as st

from articulation_lab import config, ui

ui.page_header("Диагностика: английский язык",
               "Первичный фонетический тест: /θ/, /ð/, /w/, /ɪ/ — /iː/, /æ/ — /e/, /ŋ/.")
person = ui.require_participant()
if person:
    st.caption(f"Участник: {ui.participant_caption(person)}")
    ui.render_diagnostics("en", config.STAGE_PRE, person)
