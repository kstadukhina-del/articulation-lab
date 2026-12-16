"""Артикуляционный тренажёр."""
import streamlit as st

from articulation_lab import config, db, materials, ui

ui.page_header("Артикуляционный тренажёр",
               "Упражнения с инструкцией, образцом, записью, повтором и отметкой о выполнении.")

# переход из коррекционной программы на конкретное упражнение
pending = st.session_state.pop("trainer_open", None)
if pending:
    st.session_state["trainer_lang"] = materials.exercise(pending)["language"]
    st.session_state["trainer_exercise"] = pending

person = ui.current_participant()
if person is None:
    st.info("Участник не выбран: упражнения можно прослушивать, но запись и отметки о выполнении "
            "доступны только после выбора профиля.")
    st.page_link(ui.PAGES["profile"], label="Перейти к профилю участника", icon=":material/person:")
else:
    st.caption(f"Участник: {ui.participant_caption(person)}")
progress = db.get_progress(person["id"]) if person else {}

lang = st.radio("Язык", list(config.LANGUAGES), format_func=config.LANGUAGES.get,
                horizontal=True, key="trainer_lang")
ex_list = materials.exercises(lang)
ex_ids = [e["id"] for e in ex_list]
if st.session_state.get("trainer_exercise") not in ex_ids:
    st.session_state["trainer_exercise"] = ex_ids[0]
ex_id = st.selectbox(
    "Упражнение", ex_ids, key="trainer_exercise",
    format_func=lambda i: materials.exercise(i)["title"]
                          + ("  ✓" if progress.get(i, {}).get("done") else ""),
)
ex = materials.exercise(ex_id)
ph = materials.phenomenon(ex["phenomenon"])
state = progress.get(ex_id, {"done": 0, "repeats": 0})

st.markdown(
    f'<div class="al-card {lang}">'
    + ui.chip(ph["title"], "blue" if lang == "en" else "violet")
    + (ui.chip("выполнено", "green") if state["done"] else ui.chip("не выполнено", "grey"))
    + ui.chip(f"повторов: {state['repeats']}", "grey")
    + f'<h4 style="margin-top:.6rem">{ui.esc(ex["title"])}</h4>'
    + f'<p><b>Инструкция.</b> {ui.esc(ex["instruction"])}</p></div>',
    unsafe_allow_html=True,
)

left, right = st.columns([5, 6], gap="large")
with left:
    st.subheader("Образцы")
    for item in ex["items"]:
        cols = st.columns([4, 6])
        cols[0].markdown(
            f"<div style='font-size:1.35rem;font-weight:600;color:#1E1B4B'>{ui.esc(item['label'])}</div>"
            f"<div class='al-ipa' style='font-size:1rem'>{ui.esc(item['sub'])}</div>",
            unsafe_allow_html=True,
        )
        with cols[1]:
            ui.sample_player(item["id"], item["tts"], lang)
    ui.sample_source_note()

with right:
    st.subheader("Запись")
    if person is None:
        st.caption("Выберите участника, чтобы записывать и сохранять попытки.")
    else:
        labels = {it["id"]: it["label"] for it in ex["items"]}
        target = st.radio("Что записываете", list(labels), format_func=labels.get, horizontal=True,
                          key=f"trainer_target_{ex_id}")
        item = next(it for it in ex["items"] if it["id"] == target)
        rec = ui.recorder(person["id"], item["id"], config.STAGE_TRAINING,
                          key=f"train_{person['id']}_{item['id']}_{state['repeats']}")
        if rec and item.get("tone"):
            ui.tone_block(rec["abs_path"], item["tone"], key=f"train_tone_{item['id']}")
        elif ph["id"] != "zh_tones" or not item.get("tone"):
            st.caption("Автоматическая оценка для этого упражнения не реализована: "
                       "сравните запись с образцом на слух или покажите её преподавателю.")

        st.divider()
        actions = st.columns(2)
        if actions[0].button("Повторить упражнение", icon=":material/replay:", width="stretch",
                             help="Засчитывает повтор и очищает поле записи для новой попытки."):
            db.add_exercise_repeat(person["id"], ex_id)
            st.rerun()
        done = actions[1].checkbox("Упражнение выполнено", value=bool(state["done"]),
                                   key=f"trainer_done_{person['id']}_{ex_id}")
        if done != bool(state["done"]):
            db.set_exercise_done(person["id"], ex_id, done)
            st.rerun()

st.page_link(ui.PAGES["program"], label="Индивидуальная коррекционная программа", icon=":material/checklist:")
