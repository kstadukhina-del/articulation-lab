"""Коррекционная программа: индивидуальный список упражнений по результатам оценки."""
import streamlit as st

from articulation_lab import config, db, scoring, ui

ui.page_header("Коррекционная программа",
               "Рекомендации и индивидуальный список упражнений по результатам экспертной оценки.")
person = ui.require_participant()
if person is None:
    st.stop()
st.caption(f"Участник: {ui.participant_caption(person)}")

phen = scoring.phenomenon_scores(db.ratings_df())
profile = scoring.participant_profile(phen, person["id"])
rated = profile[["pre", "post"]].notna().any(axis=1).sum()

if rated == 0:
    st.info("Программа формируется по экспертным оценкам, а их пока нет. "
            "Пройдите диагностику и попросите преподавателя оценить записи.")
    st.page_link(ui.PAGES["diag_en"], label="Диагностика: английский", icon=":material/record_voice_over:")
    st.page_link(ui.PAGES["diag_zh"], label="Диагностика: китайский", icon=":material/translate:")
    st.page_link(ui.PAGES["expert"], label="Экспертная оценка", icon=":material/fact_check:")
    st.stop()

recs = scoring.recommendations(profile)
progress = db.get_progress(person["id"])
if rated < len(profile):
    st.warning(f"Оценены не все явления ({rated} из {len(profile)}): программа построена по имеющимся оценкам.")

if not recs:
    st.success(f"По оценённым явлениям трудностей не выявлено (все баллы не ниже "
               f"{config.THRESHOLD_ATTENTION:.0f}). Любые упражнения доступны в тренажёре.")
    st.page_link(ui.PAGES["trainer"], label="Открыть тренажёр", icon=":material/fitness_center:")
    st.stop()

all_ex = [ex for rec in recs for ex in rec["exercises"]]
done_n = sum(1 for ex in all_ex if progress.get(ex["id"], {}).get("done"))
st.progress(done_n / len(all_ex), text=f"Выполнено упражнений: {done_n} из {len(all_ex)}")
st.caption(f"В программу включены явления с баллом ниже {config.THRESHOLD_ATTENTION:.0f} "
           "(по последней имеющейся оценке), начиная с самых трудных.")

for rec in recs:
    lang = rec["language"]
    st.markdown(
        f'<div class="al-card {lang}">'
        + ui.chip(config.LANGUAGES[lang], "blue" if lang == "en" else "violet")
        + ui.status_chip(rec["score"])
        + ui.chip(f"балл {rec['score']:.1f} из 5", "grey")
        + f'<h4 style="margin-top:.6rem">{ui.esc(rec["title"])}</h4>'
        + f'<p>{ui.esc(rec["recommendation"])}</p></div>',
        unsafe_allow_html=True,
    )
    for ex in rec["exercises"]:
        state = progress.get(ex["id"], {"done": 0, "repeats": 0})
        cols = st.columns([5, 3, 2])
        cols[0].markdown(f"**{ex['title']}**")
        cols[1].markdown(
            (ui.chip("выполнено", "green") if state["done"] else ui.chip("не выполнено", "grey"))
            + f"<span class='al-note'>повторов: {state['repeats']}</span>",
            unsafe_allow_html=True,
        )
        if cols[2].button("Открыть", key=f"open_{ex['id']}", width="stretch",
                          icon=":material/fitness_center:"):
            st.session_state["trainer_open"] = ex["id"]
            st.switch_page(ui.PAGES["trainer"])

st.divider()
st.markdown("После выполнения упражнений пройдите повторную диагностику — приложение сравнит результаты.")
st.page_link(ui.PAGES["retest"], label="Перейти к повторной диагностике", icon=":material/compare_arrows:")
