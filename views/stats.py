"""Статистика и сравнительный анализ двух экспериментальных групп."""
import pandas as pd
import streamlit as st

from articulation_lab import charts, config, db, demo, export, materials, scoring, ui

ui.page_header("Статистика и сравнительный анализ",
               "Результаты двух экспериментальных групп, сравнение «до / после», частые трудности, выгрузка.")

REAL, DEMO = "Реальные данные", "Демонстрационные данные"
has_real = not db.participants_df(demo=False).empty
has_demo = demo.demo_loaded()

top = st.columns([3, 2])
with top[0]:
    source = st.radio("Источник данных", [REAL, DEMO], horizontal=True,
                      index=0 if has_real or not has_demo else 1,
                      help="Реальные и демонстрационные данные никогда не смешиваются в расчётах.")
with top[1]:
    st.markdown("")
    if has_demo:
        if st.button("Удалить демонстрационные данные", icon=":material/delete:", width="stretch"):
            demo.remove_demo()
            st.rerun()
    elif st.button("Загрузить демонстрационные данные", icon=":material/science:", width="stretch"):
        demo.load_demo()
        st.rerun()

is_demo = source == DEMO
if is_demo:
    st.warning("**Демонстрационные данные.** Синтетические оценки, созданные генератором случайных чисел. "
               "Они не получены от реальных участников и не являются результатами исследования — "
               "показывают только, как работают расчёты и графики.", icon=":material/science:")

participants = db.participants_df(demo=is_demo)
ratings = db.ratings_df(demo=is_demo)
phen = scoring.phenomenon_scores(ratings)

if participants.empty:
    if is_demo:
        st.info("Демонстрационные данные не загружены. Нажмите «Загрузить демонстрационные данные».")
    else:
        st.info("Реальных участников пока нет. Создайте профили и проведите диагностику — "
                "или переключитесь на демонстрационные данные.")
    st.stop()

rated_ids = set(ratings["participant_id"]) if not ratings.empty else set()
m = st.columns(4)
m[0].metric("Участников", len(participants))
m[1].metric(config.GROUPS[config.GROUP_ANGLO], int((participants["grp"] == config.GROUP_ANGLO).sum()))
m[2].metric(config.GROUPS[config.GROUP_SINO], int((participants["grp"] == config.GROUP_SINO).sum()))
m[3].metric("С экспертными оценками", len(rated_ids))

# --- Таблица участников ---
st.subheader("Результаты участников")
table = export.participants_sheet(participants, phen)
st.dataframe(table, hide_index=True, width="stretch")
st.caption("EN / ZH — средний балл по явлениям языка (экспертная оценка 0–5); «изменение» — разница «после − до».")

if ratings.empty:
    st.info("Экспертных оценок пока нет — графики появятся после их внесения.")
    st.stop()

small = participants.groupby("grp").size().reindex(list(config.GROUPS), fill_value=0)
if small.min() < 5:
    st.caption("В одной из групп меньше 5 участников: средние приведены как описательная статистика, "
               "делать по ним выводы о различиях групп нельзя.")

# --- Средние по языкам ---
st.subheader("Средние показатели по английскому и китайскому языкам")
lang_means = scoring.group_means(phen, by="language")
left, right = st.columns([3, 2], gap="large")
with left:
    st.plotly_chart(charts.groups_by_language(lang_means), width="stretch", config=ui.PLOT_CONFIG, key="chart_lang")
with right:
    pivot = lang_means.assign(
        grp=lang_means["grp"].map(config.GROUPS),
        language=lang_means["language"].map(config.LANGUAGES),
        stage=lang_means["stage"].map(config.STAGE_SHORT),
    ).pivot_table(index=["grp", "language"], columns="stage", values="mean").round(2)
    pivot = pivot.reindex(columns=[c for c in ("До", "После") if c in pivot.columns])
    if {"До", "После"} <= set(pivot.columns):
        pivot["Изменение"] = (pivot["После"] - pivot["До"]).round(2)
    pivot.index.names = ["Группа", "Язык"]
    st.dataframe(pivot.reset_index(), hide_index=True, width="stretch")

# --- Группы по явлениям ---
st.subheader("Результаты двух групп по фонетическим явлениям")
phen_means = scoring.group_means(phen, by="phenomenon_id")
stages_present = [s for s in config.STAGES if s in set(phen["stage"])]
stage = st.radio("Этап", stages_present, format_func=config.STAGES.get, horizontal=True, key="stats_stage")
st.plotly_chart(charts.groups_by_phenomenon(phen_means, stage), width="stretch", config=ui.PLOT_CONFIG, key="chart_phen")

# --- До и после ---
st.subheader("Сравнение показателей до и после коррекции")
if config.STAGE_POST not in stages_present:
    st.info("Оценок повторной диагностики пока нет.")
else:
    cols = st.columns(2, gap="large")
    for col, grp in zip(cols, config.GROUPS):
        with col:
            st.markdown(f"**{config.GROUPS[grp]}**")
            if phen_means[phen_means["grp"] == grp].empty:
                st.caption("нет данных")
            else:
                st.plotly_chart(charts.pre_post_by_phenomenon(phen_means, grp),
                                width="stretch", key=f"chart_prepost_{grp}")

# --- Частые трудности ---
st.subheader("Наиболее частые артикуляционные трудности")
rates = scoring.difficulty_rates(phen, stage=config.STAGE_PRE)
if rates.empty:
    st.info("Нет оценок первичной диагностики.")
else:
    st.plotly_chart(charts.difficulties(rates), width="stretch", config=ui.PLOT_CONFIG, key="chart_diff")
    st.caption(f"Доля участников группы, у которых на первичной диагностике балл по явлению ниже "
               f"{config.THRESHOLD_DIFFICULTY:.0f} из 5.")
    tops = st.columns(2, gap="large")
    titles = materials.phenomenon_titles()
    for col, grp in zip(tops, config.GROUPS):
        part = rates[(rates["grp"] == grp) & (rates["n_difficulty"] > 0)].sort_values("share", ascending=False)
        with col:
            st.markdown(f"**{config.GROUPS[grp]}: чаще всего**")
            if rates[rates["grp"] == grp].empty:
                st.caption("нет данных")
            elif part.empty:
                st.caption("выраженных трудностей не отмечено")
            for row in part.head(3).to_dict("records"):
                st.markdown(f"- {titles[row['phenomenon_id']]} — {row['share'] * 100:.0f} % "
                            f"({int(row['n_difficulty'])} из {int(row['n'])})")

with st.expander("Средние баллы по критериям оценки (первичная диагностика)"):
    crit = scoring.criterion_means(ratings, stage=config.STAGE_PRE)
    if crit.empty:
        st.caption("нет данных")
    else:
        st.plotly_chart(charts.criteria(crit), width="stretch", config=ui.PLOT_CONFIG, key="chart_crit")

# --- Экспорт ---
st.subheader("Выгрузка результатов")
suffix = "demo" if is_demo else "real"
if is_demo:
    st.caption("Выгружаются демонстрационные данные — файлы получают суффикс _demo.")
e = st.columns(3)
e[0].download_button("Участники (CSV)", export.to_csv(table), f"articulation_lab_participants_{suffix}.csv",
                     "text/csv", width="stretch", icon=":material/download:")
e[1].download_button("Все оценки (CSV)", export.to_csv(export.ratings_sheet(ratings)),
                     f"articulation_lab_ratings_{suffix}.csv", "text/csv",
                     width="stretch", icon=":material/download:")
e[2].download_button("Полный отчёт (Excel)", export.to_excel(participants, ratings, source),
                     f"articulation_lab_{suffix}.xlsx",
                     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     width="stretch", icon=":material/download:")
