"""Анализ артикуляционных ошибок: экспертная оценка 0–5 и экспериментальный анализ тона."""
import pandas as pd
import streamlit as st

from articulation_lab import config, db, materials, scoring, ui

ui.page_header("Экспертная оценка",
               "Преподаватель прослушивает записи и оценивает каждое явление по шкале 0–5.")

with st.expander("Автоматический анализ: что реализовано, а что нет", expanded=False):
    st.markdown(
        "- **Тоны китайского языка** — реализован *экспериментальный* локальный анализ: контур высоты "
        "голоса записи сравнивается с эталонным контуром тона. Он показывается справочно, "
        "в баллы и статистику не входит.\n"
        "- **/θ/, /ð/, /w/, гласные, придыхание, ретрофлексные согласные, инициали и финали** — "
        "автоматический анализ **не реализован**. Эти явления оцениваются только экспертом.\n"
        "- Приложение не проверяет знание теории фонетики и не выдаёт такие проверки за оценку произношения."
    )

people = db.participants_df()
if people.empty:
    st.info("В базе нет участников. Создайте профиль участника.")
    st.page_link(ui.PAGES["profile"], label="Перейти к профилю участника", icon=":material/person:")
    st.stop()

ids = people["id"].tolist()
codes = people.set_index("id")["code"].to_dict()
current = st.session_state.get("participant_id")
top = st.columns([3, 2, 2])
pid = top[0].selectbox("Участник", ids, index=ids.index(current) if current in ids else 0,
                       format_func=lambda i: codes[i])
stage = top[1].radio("Этап", list(config.STAGES), format_func=config.STAGES.get, horizontal=True)
lang = top[2].radio("Язык", list(config.LANGUAGES), format_func=config.LANGUAGES.get, horizontal=True)
person = db.get_participant(int(pid))
if person["is_demo"]:
    st.warning("Это демонстрационный участник: записей голоса у него нет, оценки синтетические.")

phen_list = materials.phenomena(lang)
ph_id = st.selectbox("Фонетическое явление", [p["id"] for p in phen_list],
                     format_func=lambda i: materials.phenomenon(i)["title"])
ph = materials.phenomenon(ph_id)
st.caption(ph["description"])

left, right = st.columns([6, 5], gap="large")

with left:
    st.subheader("Записи участника")
    found = 0
    for item in ph["items"]:
        rec = db.get_recording(person["id"], item["id"], stage)
        label = materials.item_label(item)
        st.markdown(f"**{label}** <span class='al-ipa' style='font-size:1rem'>{ui.esc(item.get('ipa', ''))}</span>",
                    unsafe_allow_html=True)
        if rec is None:
            st.caption("записи нет")
            continue
        found += 1
        st.audio(rec["abs_path"].read_bytes(), format="audio/wav")
        if item.get("tone"):
            with st.expander("Контур тона (экспериментально)"):
                ui.tone_block(rec["abs_path"], item["tone"], key=f"tone_{person['id']}_{stage}_{item['id']}")
    if found == 0:
        st.info("Для этого явления записей нет. Оценку можно выставить и по очному прослушиванию.")

with right:
    st.subheader("Оценка по критериям")
    saved = db.get_ratings(person["id"], ph_id, stage)
    with st.form(f"rate_{person['id']}_{stage}_{ph_id}"):
        scores = {}
        for criterion, title in config.CRITERIA.items():
            if criterion in ph["criteria"]:
                scores[criterion] = st.slider(title, config.SCORE_MIN, config.SCORE_MAX,
                                              int(saved["scores"].get(criterion, 3)))
            else:
                st.markdown(f"<span class='al-note'>{title}: не применимо к этому явлению</span>",
                            unsafe_allow_html=True)
        comment = st.text_area("Комментарий эксперта", value=saved["comment"], height=80,
                               placeholder="Например: заменяет /θ/ на [с] в начале слова")
        if st.form_submit_button("Сохранить оценку", type="primary"):
            db.save_ratings(person["id"], ph_id, stage, scores, comment)
            st.session_state["expert_flash"] = f"Оценка сохранена: {ph['title']} · {config.STAGES[stage]}"
            st.rerun()
    if "expert_flash" in st.session_state:
        st.success(st.session_state.pop("expert_flash"))
    st.caption(config.SCALE_HINT)
    if not saved["scores"]:
        st.caption("Оценка для этого явления и этапа ещё не сохранена (ползунки стоят на 3 по умолчанию).")

st.divider()
st.subheader(f"Сводка оценок участника {person['code']}")
ratings = db.ratings_df()
profile = scoring.participant_profile(scoring.phenomenon_scores(ratings), person["id"])
if profile[["pre", "post"]].isna().all().all():
    st.info("Оценок пока нет.")
else:
    table = pd.DataFrame({
        "Язык": profile["language"].map(config.LANGUAGES),
        "Явление": profile["title"],
        "До": profile["pre"].round(2),
        "После": profile["post"].round(2),
        "Статус (по последней оценке)": [
            config.status_label(None if pd.isna(v) else float(v))
            for v in profile["post"].fillna(profile["pre"])
        ],
    })
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption(f"Балл по явлению — среднее по применимым критериям. Ниже {config.THRESHOLD_DIFFICULTY:.0f} — "
               f"выраженная трудность, ниже {config.THRESHOLD_ATTENTION:.0f} — требует внимания.")
