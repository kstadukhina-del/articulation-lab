"""Профиль участника."""
import streamlit as st

from articulation_lab import config, db, ui

ui.page_header("Профиль участника",
               "Анонимный код, экспериментальная группа и уровни владения языками.")

person = ui.current_participant()
if person:
    st.success(f"Текущий участник: {ui.participant_caption(person)}")

left, right = st.columns([5, 4], gap="large")
with left:
    st.subheader("Создать или изменить профиль")
    with st.form("profile_form"):
        code = st.text_input(
            "Анонимный код участника", max_chars=20, placeholder="например, A-017",
            help="3–20 символов: латинские буквы, цифры, дефис, подчёркивание. "
                 "Не используйте имя, фамилию или номер зачётки.",
        )
        grp = st.radio(
            "Экспериментальная группа", list(config.GROUPS),
            format_func=lambda g: f"{config.GROUPS[g]} — {config.GROUP_DESCRIPTIONS[g]}",
        )
        cols = st.columns(2)
        level_en = cols[0].selectbox("Уровень английского (CEFR)", config.LEVELS_EN, index=2)
        level_zh = cols[1].selectbox("Уровень китайского (HSK)", config.LEVELS_ZH, index=1)
        submitted = st.form_submit_button("Сохранить профиль", type="primary")
    if submitted:
        code = code.strip()
        existing = db.get_participant_by_code(code) if code else None
        if not db.valid_code(code):
            st.error("Код участника: 3–20 символов, только латинские буквы, цифры, дефис и подчёркивание.")
        elif code.upper().startswith("DEMO-"):
            st.error("Коды, начинающиеся с DEMO-, зарезервированы для демонстрационных данных.")
        elif existing and existing["is_demo"]:
            st.error("Этот код занят демонстрационным участником.")
        else:
            pid = db.save_participant(code, grp, level_en, level_zh)
            ui.select_participant(pid)
            st.session_state["profile_flash"] = (
                f"Профиль {code} {'обновлён' if existing else 'создан'} и выбран текущим."
            )
            st.rerun()
    if "profile_flash" in st.session_state:
        st.success(st.session_state.pop("profile_flash"))
    if person:
        st.page_link(ui.PAGES["diag_en"], label="Перейти к диагностике английского",
                     icon=":material/record_voice_over:")
        st.page_link(ui.PAGES["diag_zh"], label="Перейти к диагностике китайского",
                     icon=":material/translate:")

with right:
    st.subheader("Группы")
    ui.card("Англофилы", ui.esc(config.GROUP_DESCRIPTIONS[config.GROUP_ANGLO]), "en")
    ui.card("Синологи", ui.esc(config.GROUP_DESCRIPTIONS[config.GROUP_SINO]), "zh")
    st.caption("Чтобы изменить существующий профиль, введите тот же код и сохраните новые значения.")

st.subheader("Участники в базе")
people = db.participants_df()
if people.empty:
    st.info("Участников пока нет.")
else:
    table = people.assign(
        grp=people["grp"].map(config.GROUPS),
        is_demo=people["is_demo"].map({0: "реальные", 1: "демонстрационные"}),
        created_at=people["created_at"].str.replace("T", " "),
    )[["code", "grp", "level_en", "level_zh", "is_demo", "created_at"]]
    table.columns = ["Код", "Группа", "Уровень EN", "Уровень ZH", "Данные", "Создан"]
    st.dataframe(table, hide_index=True, width="stretch")

    with st.expander("Удалить участника"):
        real = people[people["is_demo"] == 0]
        if real.empty:
            st.caption("Реальных участников нет. Демонстрационные данные удаляются на странице «Статистика».")
        else:
            victim = st.selectbox("Участник", real["id"].tolist(),
                                  format_func=lambda i: real.set_index("id").loc[i, "code"])
            sure = st.checkbox("Удалить профиль, все его записи и оценки без возможности восстановления")
            if st.button("Удалить", disabled=not sure):
                db.delete_participant(int(victim))
                if st.session_state.get("participant_id") == int(victim):
                    ui.select_participant(None)
                st.rerun()
