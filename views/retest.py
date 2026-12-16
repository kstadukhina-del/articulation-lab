"""Повторная диагностика и сравнение «до / после» для одного участника."""
import pandas as pd
import streamlit as st

from articulation_lab import charts, config, db, scoring, ui

ui.page_header("Повторная диагностика",
               "Те же задания после коррекционных упражнений и сравнение с первичной диагностикой.")
person = ui.require_participant()
if person is None:
    st.stop()
st.caption(f"Участник: {ui.participant_caption(person)}")

tab_cmp, tab_en, tab_zh = st.tabs(["Сравнение «до / после»", "Повторный тест: английский",
                                   "Повторный тест: китайский"])

with tab_en:
    ui.render_diagnostics("en", config.STAGE_POST, person)
with tab_zh:
    ui.render_diagnostics("zh", config.STAGE_POST, person)

with tab_cmp:
    phen = scoring.phenomenon_scores(db.ratings_df())
    profile = scoring.participant_profile(phen, person["id"])
    has_pre = profile["pre"].notna().any()
    has_post = profile["post"].notna().any()
    if person["is_demo"]:
        st.warning("Демонстрационный участник: оценки синтетические.")
    if not has_pre and not has_post:
        st.info("Экспертных оценок пока нет — сравнивать нечего. Сравнение строится по оценкам "
                "преподавателя за первичную и повторную диагностику.")
    else:
        if not has_post:
            st.info("Есть только первичная оценка. Запишите повторный тест на соседних вкладках и "
                    "попросите преподавателя оценить его на этапе «Повторная диагностика».")
        both = profile.dropna(subset=["pre", "post"])
        m = st.columns(4)
        for col, lang in zip(m[:2], config.LANGUAGES):
            part = both[both["language"] == lang]
            if part.empty:
                col.metric(f"{config.LANGUAGES[lang]}: средний балл", "—")
            else:
                col.metric(f"{config.LANGUAGES[lang]}: средний балл", f"{part['post'].mean():.2f}",
                           delta=f"{part['delta'].mean():+.2f}")
        if both.empty:
            m[2].metric("Общий прогресс", "—")
            m[3].metric("Явлений с улучшением", "—")
        else:
            m[2].metric("Общий прогресс", f"{both['post'].mean():.2f}",
                        delta=f"{both['delta'].mean():+.2f}",
                        help="Средний балл по явлениям, оценённым на обоих этапах, и его изменение.")
            m[3].metric("Явлений с улучшением", f"{int((both['delta'] > 0).sum())} из {len(both)}")

        st.plotly_chart(charts.pre_post_participant(profile), width="stretch", config=ui.PLOT_CONFIG, key="retest_chart")

        table = pd.DataFrame({
            "Язык": profile["language"].map(config.LANGUAGES),
            "Явление": profile["title"],
            "До": profile["pre"].round(2),
            "После": profile["post"].round(2),
            "Изменение": profile["delta"].round(2),
            "Статус после": [config.status_label(None if pd.isna(v) else float(v)) for v in profile["post"]],
        })
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption("Балл по явлению — среднее экспертных оценок (0–5) по применимым критериям. "
                   "Общий прогресс считается только по явлениям, оценённым на обоих этапах.")
