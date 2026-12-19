"""Общие элементы интерфейса Streamlit: стили, карточки, образец, запись, диагностика."""
from __future__ import annotations

import hashlib
import html
import json

import plotly.graph_objects as go
import streamlit as st

from . import config, db, materials, pitch

PAGES = {
    "home": "views/home.py",
    "profile": "views/profile.py",
    "diag_en": "views/diag_en.py",
    "diag_zh": "views/diag_zh.py",
    "expert": "views/expert.py",
    "trainer": "views/trainer.py",
    "program": "views/program.py",
    "retest": "views/retest.py",
    "stats": "views/stats.py",
}

PLOT_CONFIG = {"displayModeBar": False}
BLUE, VIOLET, INK, MUTED = "#2563EB", "#7C3AED", "#1E1B4B", "#6B7280"

CSS = """
<style>
.block-container {padding-top: 3.6rem; max-width: 1150px;}
h1, h2, h3 {color: #1E1B4B; letter-spacing: -0.01em;}
.al-hero {background: linear-gradient(120deg, #EEF2FF 0%, #F5F3FF 55%, #FFFFFF 100%);
  border: 1px solid #E0E7FF; border-radius: 18px; padding: 2.2rem 2.4rem; margin-bottom: 1.2rem;}
.al-hero h1 {font-size: 2.6rem; margin: 0 0 .3rem 0; padding: 0;
  background: linear-gradient(90deg, #2563EB, #7C3AED); -webkit-background-clip: text;
  -webkit-text-fill-color: transparent; background-clip: text;}
.al-hero p {color: #374151; font-size: 1.05rem; margin: 0; max-width: 760px;}
.al-eyebrow {text-transform: uppercase; letter-spacing: .12em; font-size: .72rem;
  color: #6366F1; font-weight: 600; margin-bottom: .4rem;}
.al-card {background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px;
  padding: 1.1rem 1.3rem; margin-bottom: .9rem; box-shadow: 0 1px 2px rgba(30,27,75,.04);}
.al-card.en {border-top: 4px solid #2563EB;}
.al-card.zh {border-top: 4px solid #7C3AED;}
.al-card h4 {margin: 0 0 .35rem 0; padding: 0; color: #1E1B4B; font-size: 1.05rem;}
.al-card p {margin: 0; color: #4B5563; font-size: .93rem;}
.al-word {font-size: 2.6rem; font-weight: 650; color: #1E1B4B; line-height: 1.15;}
.al-hanzi {font-family: "PingFang SC", "Songti SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
  font-size: 3.6rem; color: #1E1B4B; line-height: 1.1;}
.al-pinyin {font-size: 1.5rem; color: #7C3AED; font-weight: 500;}
.al-ipa {font-family: "Charis SIL", "Doulos SIL", "Gentium Plus", "Lucida Sans Unicode",
  "Arial Unicode MS", "Segoe UI", sans-serif; font-size: 1.35rem; color: #2563EB;}
.al-gloss {color: #6B7280; font-size: .92rem; margin-top: .2rem;}
.al-chip {display: inline-block; padding: .16rem .6rem; border-radius: 999px; font-size: .78rem;
  font-weight: 600; margin-right: .3rem;}
.al-chip.blue {background: #DBEAFE; color: #1D4ED8;}
.al-chip.violet {background: #EDE9FE; color: #6D28D9;}
.al-chip.grey {background: #F3F4F6; color: #4B5563;}
.al-chip.amber {background: #FEF3C7; color: #92400E;}
.al-chip.red {background: #FEE2E2; color: #B91C1C;}
.al-chip.green {background: #DCFCE7; color: #166534;}
.al-flow {display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; margin: .3rem 0 1rem 0;}
.al-flow span.step {background: #FFFFFF; border: 1px solid #C7D2FE; color: #3730A3;
  border-radius: 10px; padding: .35rem .7rem; font-size: .86rem;}
.al-flow span.arrow {color: #A5B4FC;}
.al-note {color: #6B7280; font-size: .85rem;}
div[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 12px;
  padding: .7rem 1rem;}
</style>
"""


def setup() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(value) -> str:
    return html.escape(str(value))


def chip(text: str, color: str = "grey") -> str:
    return f'<span class="al-chip {color}">{esc(text)}</span>'


def status_chip(score) -> str:
    if score is None or score != score:  # None или NaN
        return chip("нет оценки", "grey")
    label = config.status_label(float(score))
    color = {"выраженная трудность": "red", "требует внимания": "amber", "в норме": "green"}[label]
    return chip(label, color)


def page_header(title: str, subtitle: str = "", eyebrow: str = "Articulation Lab") -> None:
    st.markdown(f'<div class="al-eyebrow">{esc(eyebrow)}</div>', unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def card(title: str, body: str, kind: str = "") -> None:
    """Карточка. body — готовый HTML (экранируйте пользовательский текст через esc)."""
    st.markdown(
        f'<div class="al-card {kind}"><h4>{esc(title)}</h4><p>{body}</p></div>',
        unsafe_allow_html=True,
    )


# --- Текущий участник ---------------------------------------------------------
def select_participant(participant_id: int | None) -> None:
    """Запрашивает смену текущего участника (применяется в app.py до отрисовки боковой панели)."""
    st.session_state["pending_participant"] = participant_id


def current_participant() -> dict | None:
    pid = st.session_state.get("participant_id")
    return db.get_participant(pid) if pid else None


def require_participant() -> dict | None:
    person = current_participant()
    if person is None:
        st.info("Сначала создайте или выберите профиль участника — записи и результаты привязываются к его коду.")
        st.page_link(PAGES["profile"], label="Перейти к профилю участника", icon=":material/person:")
    return person


def participant_caption(person: dict) -> str:
    demo = " · демонстрационный" if person.get("is_demo") else ""
    return f"{person['code']} · {config.GROUPS[person['grp']]} · EN {person['level_en']} · ZH {person['level_zh']}{demo}"


# --- Аудиообразец -------------------------------------------------------------
_TTS_HTML = """
<style>
  html, body {overflow: hidden;}
  body {margin: 0; font-family: "Source Sans Pro", -apple-system, "Segoe UI", sans-serif;}
  .row {display: flex; align-items: center; gap: 6px; flex-wrap: nowrap;}
  button {border: 1px solid #C7D2FE; background: #EEF2FF; color: #3730A3; border-radius: 8px;
    padding: 5px 10px; font-size: 13px; cursor: pointer; white-space: nowrap;}
  button:hover {background: #E0E7FF;}
  button:disabled {opacity: .5; cursor: default;}
  #info {font-size: 12px; color: #6B7280; margin-top: 5px; line-height: 1.3;}
</style>
<div class="row">
  <button id="play">&#9654; Образец</button>
  <button id="slow">&#9654; Медленно</button>
</div>
<div id="info">Синтез речи системы…</div>
<script>
const TEXT = __TEXT__, LANG = __LANG__;
const info = document.getElementById('info');
const buttons = [document.getElementById('play'), document.getElementById('slow')];
const synth = window.speechSynthesis;
function norm(l) { return (l || '').replace('_', '-').toLowerCase(); }
function pickVoice() {
  if (!synth) return null;
  const base = LANG.split('-')[0].toLowerCase();
  // только локальные голоса: текст не уходит во внешние сервисы
  let voices = synth.getVoices().filter(v => v.localService && norm(v.lang).startsWith(base));
  if (base === 'zh') voices = voices.filter(v => !/hk|yue|canton/i.test(v.lang + ' ' + v.name));
  if (!voices.length) return null;
  const order = base === 'zh' ? ['zh-cn', 'zh-hans', 'zh-tw', 'zh'] : [norm(LANG), 'en-gb', 'en-us', 'en'];
  for (const pref of order) {
    const hit = voices.find(v => norm(v.lang).startsWith(pref));
    if (hit) return hit;
  }
  return voices[0];
}
function refresh() {
  if (!synth) {
    info.textContent = 'Образец недоступен: браузер не поддерживает синтез речи.';
    buttons.forEach(b => b.disabled = true);
    return;
  }
  const voice = pickVoice();
  if (voice) {
    info.textContent = 'Синтез речи системы: ' + voice.name + ' (' + voice.lang + ')';
    buttons.forEach(b => b.disabled = false);
  } else {
    info.textContent = 'Образец недоступен: нет локального голоса ' + LANG + ' (см. README).';
    buttons.forEach(b => b.disabled = true);
  }
}
function speak(rate) {
  const voice = pickVoice();
  if (!voice) { refresh(); return; }
  synth.cancel();
  const u = new SpeechSynthesisUtterance(TEXT);
  u.voice = voice; u.lang = voice.lang; u.rate = rate;
  synth.speak(u);
}
buttons[0].onclick = () => speak(0.9);
buttons[1].onclick = () => speak(0.55);
if (synth) synth.onvoiceschanged = refresh;
refresh();
setTimeout(refresh, 600);
</script>
"""


def sample_player(item_id: str, text: str, lang: str) -> None:
    """Образец произношения: запись диктора из materials/audio/, иначе синтез речи системы."""
    dictor = materials.dictor_audio(item_id)
    if dictor is not None:
        st.audio(dictor.read_bytes())
        st.caption(f"Образец: {materials.audio_source(item_id) or 'запись диктора'}")
        return
    page = _TTS_HTML.replace("__TEXT__", json.dumps(text)).replace(
        "__LANG__", json.dumps(materials.tts_lang(lang)))
    if hasattr(st, "iframe"):
        st.iframe(page, height=86)
    else:  # старые версии Streamlit
        import streamlit.components.v1 as components
        components.html(page, height=86)


def sample_source_note() -> None:
    st.caption(
        "Источник образцов подписан под каждым проигрывателем. Файлы из папки materials/audio — "
        "заранее подготовленные записи или синтезированная речь; если файла нет, образец озвучивает "
        "встроенный синтез речи вашего компьютера. Синтезированная речь — не запись носителя языка. "
        "Во время работы приложение к сети не обращается."
    )


# --- Запись голоса ------------------------------------------------------------
def recorder(participant_id: int, item_id: str, stage: str, key: str) -> dict | None:
    """Запись с микрофона (или загрузка WAV) с сохранением файла и ссылки в SQLite."""
    try:
        audio = st.audio_input("Запишите своё произношение", key=f"{key}_mic", label_visibility="collapsed")
    except Exception as exc:  # микрофон/компонент недоступен
        audio = None
        st.warning(f"Запись с микрофона недоступна в этом окружении: {exc}")
    with st.expander("Нет микрофона? Загрузите WAV-файл"):
        upload = st.file_uploader("Файл записи (WAV)", type=["wav"], key=f"{key}_file")
    for tag, source in (("mic", audio), ("file", upload)):
        if source is None:
            continue
        data = source.getvalue()
        digest = hashlib.sha1(data).hexdigest()
        if st.session_state.get(f"{key}_{tag}_saved") != digest:
            db.save_recording(participant_id, item_id, stage, data)
            st.session_state[f"{key}_{tag}_saved"] = digest
            st.rerun()  # обновить счётчики прогресса на странице
    rec = db.get_recording(participant_id, item_id, stage)
    if rec:
        st.markdown(chip("Запись сохранена", "green") + f'<span class="al-note">{esc(rec["created_at"].replace("T", " "))}</span>',
                    unsafe_allow_html=True)
        st.audio(rec["abs_path"].read_bytes(), format="audio/wav")
    else:
        st.markdown(chip("Записи пока нет", "grey"), unsafe_allow_html=True)
    return rec


# --- Экспериментальный анализ тона --------------------------------------------
TONE_DISCLAIMER = (
    "Экспериментально. Локальный расчёт контура высоты голоса (автокорреляция, без нейросетей); "
    "сравнивается только форма мелодического контура с идеализированным эталоном. "
    "Результат зависит от качества записи, не заменяет экспертную оценку и в статистику не входит."
)


def tone_chart(result: pitch.ToneResult, expected_tone: int) -> go.Figure:
    x = [round(i * 100 / (pitch.N_POINTS - 1)) for i in range(pitch.N_POINTS)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=pitch.template(expected_tone), mode="lines", name="Эталонный контур",
                             line=dict(color=VIOLET, width=3, dash="dash")))
    fig.add_trace(go.Scatter(x=x, y=result.contour, mode="lines+markers", name="Запись",
                             line=dict(color=BLUE, width=3), marker=dict(size=5)))
    fig.update_layout(
        height=280, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        xaxis=dict(title="Время, % длительности слога", gridcolor="#F3F4F6"),
        yaxis=dict(title="Высота, полутоны от среднего", gridcolor="#F3F4F6", zerolinecolor="#E5E7EB"),
    )
    return fig


def tone_block(wav_path, expected_tone: int, key: str) -> None:
    """Блок анализа тона для сохранённой записи."""
    result = pitch.analyze_wav(wav_path)
    st.markdown(chip("экспериментально", "amber") + "<b>Контур тона</b>", unsafe_allow_html=True)
    if not result.ok:
        st.info(f"Анализ не выполнен: {result.message}")
    else:
        st.plotly_chart(tone_chart(result, expected_tone), width="stretch", config=PLOT_CONFIG, key=key)
        sim = result.similarity[expected_tone]
        st.markdown(
            f"Сходство формы контура с эталоном **{pitch.TONE_NAMES[expected_tone]}**: **{sim} %**. "
            f"Ближе всего по форме: {pitch.TONE_NAMES[result.best_tone]}. "
            f"Средняя высота голоса: {result.mean_f0:.0f} Гц."
        )
    st.caption(TONE_DISCLAIMER)


# --- Карточка задания ---------------------------------------------------------
def item_card(item: dict) -> None:
    lang = item["language"]
    head = chip(item["phenomenon_title"], "blue" if lang == "en" else "violet")
    if lang == "zh":
        body = (f'<div class="al-hanzi">{esc(item["hanzi"])}</div>'
                f'<div class="al-pinyin">{esc(item["pinyin"])}</div>'
                f'<div class="al-ipa">{esc(item.get("ipa", ""))}</div>')
    else:
        body = (f'<div class="al-word">{esc(item["text"])}</div>'
                f'<div class="al-ipa">{esc(item["ipa"])}</div>')
    gloss = f'<div class="al-gloss">{esc(item.get("gloss", ""))}</div>'
    st.markdown(f'<div class="al-card {lang}">{head}{body}{gloss}</div>', unsafe_allow_html=True)


# --- Диагностика (первичная и повторная) --------------------------------------
def _shift(key: str, delta: int, total: int) -> None:
    st.session_state[key] = min(max(_as_index(st.session_state.get(key), total) + delta, 0), total - 1)


def _as_index(value, total: int) -> int:
    """Номер задания из состояния сессии; всё, что не является номером, считаем нулём."""
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return min(max(value, 0), total - 1)


def _picked(idx_key: str, widget_key: str, total: int) -> None:
    value = st.session_state.get(widget_key)
    # После сохранения записи подпись задания получает отметку, и браузер может прислать
    # старую подпись строкой вместо номера. Такое значение игнорируем.
    if isinstance(value, int) and not isinstance(value, bool):
        st.session_state[idx_key] = _as_index(value, total)


def render_diagnostics(lang: str, stage: str, person: dict) -> None:
    """Пошаговый фонетический тест: образец, транскрипция, запись, сохранение."""
    items = materials.items(lang)
    total = len(items)
    pid = person["id"]
    done = db.recorded_items(pid, stage) & {it["id"] for it in items}

    st.progress(len(done) / total, text=f"Записано заданий: {len(done)} из {total}")
    # Номер задания хранится отдельно от виджета: значение самого списка зависит от подписей.
    idx_key = f"diag_pos_{lang}_{stage}_{pid}"
    widget_key = f"diag_pick_{lang}_{stage}_{pid}"
    if idx_key not in st.session_state:  # начинаем с первого незаписанного задания
        todo = [i for i, it in enumerate(items) if it["id"] not in done]
        st.session_state[idx_key] = todo[0] if todo else 0
    idx = _as_index(st.session_state[idx_key], total)
    st.session_state[idx_key] = idx
    st.session_state[widget_key] = idx

    nav = st.columns([1, 4, 1])
    nav[0].button("← Назад", key=f"{idx_key}_prev", on_click=_shift, args=(idx_key, -1, total),
                  width="stretch")
    nav[1].selectbox(
        "Задание", list(range(total)), key=widget_key, label_visibility="collapsed",
        format_func=lambda i: f"{i + 1}. {materials.item_label(items[i])}"
                              f"{'  ✓' if items[i]['id'] in done else ''}",
        on_change=_picked, args=(idx_key, widget_key, total),
    )
    nav[2].button("Далее →", key=f"{idx_key}_next", on_click=_shift, args=(idx_key, 1, total),
                  width="stretch")

    item = items[idx]
    left, right = st.columns([5, 6], gap="large")
    with left:
        item_card(item)
        st.caption(materials.phenomenon(item["phenomenon"])["description"])
    with right:
        st.markdown("**1. Прослушайте образец**")
        sample_player(item["id"], materials.item_tts_text(item), lang)
        st.markdown("**2. Запишите своё произношение**")
        recorder(pid, item["id"], stage, key=f"rec_{stage}_{pid}_{item['id']}")

    st.divider()
    sample_source_note()
    st.caption(
        "На этом шаге автоматическая оценка произношения не выполняется: запись сохраняется "
        "и передаётся преподавателю для экспертной оценки по шкале 0–5."
    )
    if len(done) == total:
        st.success("Все задания записаны. Следующий шаг — экспертная оценка преподавателем.")
