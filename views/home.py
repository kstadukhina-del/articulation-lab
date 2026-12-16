"""Главная страница."""
import streamlit as st

from articulation_lab import config, db, ui

st.markdown(
    """
    <div class="al-hero">
      <div class="al-eyebrow">Цифровая фонетическая лаборатория</div>
      <h1>Articulation Lab</h1>
      <p>Формирование и коррекция артикуляционных навыков при изучении английского и китайского
      языков: диагностика произношения, экспертная оценка, тренажёр и сравнение результатов
      «до» и «после» коррекции.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

buttons = st.columns(3)
if buttons[0].button("Начать диагностику", type="primary", width="stretch",
                     icon=":material/record_voice_over:"):
    st.switch_page(ui.PAGES["profile"] if ui.current_participant() is None else ui.PAGES["diag_en"])
if buttons[1].button("Перейти к тренировкам", width="stretch", icon=":material/fitness_center:"):
    st.switch_page(ui.PAGES["trainer"])
if buttons[2].button("Посмотреть результаты", width="stretch", icon=":material/bar_chart:"):
    st.switch_page(ui.PAGES["stats"])

st.markdown("")
left, right = st.columns(2, gap="large")
with left:
    st.subheader("О проекте")
    st.markdown(
        "Приложение — вспомогательный инструмент магистерского исследования "
        "**«Формирование и коррекция артикуляционных навыков у англофонов и синоистов: "
        "сопоставительно-экспериментальное исследование»**. Участники — русскоязычные студенты "
        "лингвистических вузов, изучающие английский и китайский языки в разной последовательности."
    )
with right:
    st.subheader("Цель исследования")
    st.markdown(
        "Выяснить, различаются ли артикуляционные навыки и характер произносительных трудностей "
        "у студентов в зависимости от того, какой иностранный язык они начали изучать первым."
    )

st.subheader("Две группы участников")
groups = st.columns(2, gap="large")
with groups[0]:
    ui.card("Группа 1 — англофилы",
            "Русский — родной<br>Английский — первый иностранный<br>Китайский — второй иностранный", "en")
with groups[1]:
    ui.card("Группа 2 — синологи",
            "Русский — родной<br>Китайский — первый иностранный<br>Английский — второй иностранный", "zh")
st.caption("Обе группы русскоязычные: различается только последовательность изучения иностранных языков.")

st.subheader("Маршрут участника")
steps = ["Профиль", "Диагностика", "Запись произношения", "Экспертная оценка",
         "Коррекционные упражнения", "Повторная диагностика", "Сравнительный отчёт"]
st.markdown(
    '<div class="al-flow">'
    + '<span class="arrow">→</span>'.join(f'<span class="step">{s}</span>' for s in steps)
    + "</div>",
    unsafe_allow_html=True,
)

st.subheader("Что проверяется")
langs = st.columns(2, gap="large")
with langs[0]:
    ui.card("Английский язык",
            "/θ/ и /ð/ · /w/ · /ɪ/ — /iː/ (ship — sheep) · /æ/ — /e/ · /ŋ/", "en")
with langs[1]:
    ui.card("Китайский язык (путунхуа)",
            "придыхание pʰ/p, tʰ/t, kʰ/k · zh/z, ch/c, sh/s · четыре тона и нейтральный тон · "
            "инициали и финали", "zh")

st.subheader("Как устроена оценка")
honest = st.columns(2, gap="large")
with honest[0]:
    ui.card("Экспертная оценка — основная",
            "Преподаватель слушает записи и ставит баллы 0–5 по шести критериям: артикуляция, "
            "положение языка, положение губ, придыхание, голосообразование, тоны. "
            "Вся статистика строится только на этих оценках.")
with honest[1]:
    ui.card("Автоматический анализ — только тоны, экспериментально",
            "Для китайских тонов приложение локально строит контур высоты голоса и сравнивает его "
            "с эталонным. Для /θ/, /ð/, /w/, придыхания, ретрофлексных согласных и гласных "
            "автоматический анализ <b>не реализован</b>. Образцы произношения — синтез речи "
            "компьютера, а не запись носителя языка.")

real = db.participants_df(demo=False)
demo = db.participants_df(demo=True)
st.subheader("Состояние базы")
m = st.columns(4)
m[0].metric("Участников (реальные)", len(real))
m[1].metric(config.GROUPS[config.GROUP_ANGLO], int((real["grp"] == config.GROUP_ANGLO).sum()))
m[2].metric(config.GROUPS[config.GROUP_SINO], int((real["grp"] == config.GROUP_SINO).sum()))
m[3].metric("Демонстрационных записей", len(demo))
