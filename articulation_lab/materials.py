"""Загрузка фонетических материалов из папки materials/."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import config

_FILES = {"en": "english.json", "zh": "chinese.json"}
_AUDIO_EXT = (".wav", ".mp3", ".m4a", ".ogg")


def _read(name: str):
    with open(config.MATERIALS_DIR / name, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def language(lang: str) -> dict:
    return _read(_FILES[lang])


@lru_cache(maxsize=None)
def phenomena(lang: str | None = None) -> list[dict]:
    """Список явлений; каждому добавлено поле language."""
    langs = [lang] if lang else list(_FILES)
    out = []
    for code in langs:
        for ph in language(code)["phenomena"]:
            out.append({**ph, "language": code})
    return out


@lru_cache(maxsize=None)
def phenomenon(phenomenon_id: str) -> dict:
    for ph in phenomena():
        if ph["id"] == phenomenon_id:
            return ph
    raise KeyError(phenomenon_id)


@lru_cache(maxsize=None)
def items(lang: str) -> list[dict]:
    """Плоский список диагностических заданий языка."""
    out = []
    for ph in phenomena(lang):
        for item in ph["items"]:
            out.append({**item, "phenomenon": ph["id"], "phenomenon_title": ph["title"], "language": lang})
    return out


@lru_cache(maxsize=None)
def exercises(lang: str | None = None) -> list[dict]:
    data = _read("exercises.json")
    return [ex for ex in data if lang is None or ex["language"] == lang]


@lru_cache(maxsize=None)
def exercise(exercise_id: str) -> dict:
    for ex in exercises():
        if ex["id"] == exercise_id:
            return ex
    raise KeyError(exercise_id)


def exercises_for(phenomenon_id: str) -> list[dict]:
    return [ex for ex in exercises() if ex["phenomenon"] == phenomenon_id]


def tts_lang(lang: str) -> str:
    return language(lang)["tts_lang"]


def item_label(item: dict) -> str:
    """Короткая подпись задания: слово или «иероглиф пиньинь»."""
    if "hanzi" in item:
        return f"{item['hanzi']} {item['pinyin']}"
    return item.get("text") or item.get("label", item["id"])


def item_tts_text(item: dict) -> str:
    return item.get("tts") or item.get("hanzi") or item.get("text") or item.get("label", "")


def phenomenon_titles() -> dict[str, str]:
    return {ph["id"]: ph["title"] for ph in phenomena()}


def phenomenon_short() -> dict[str, str]:
    return {ph["id"]: ph["short"] for ph in phenomena()}


def phenomenon_language() -> dict[str, str]:
    return {ph["id"]: ph["language"] for ph in phenomena()}


def dictor_audio(item_id: str) -> Path | None:
    """Файл записи диктора для задания, если он положен в materials/audio/."""
    for ext in _AUDIO_EXT:
        path = config.DICTOR_AUDIO_DIR / f"{item_id}{ext}"
        if path.exists():
            return path
    return None


def audio_source(item_id: str) -> str | None:
    """Подпись источника файла-образца из materials/audio/sources.json, если она задана."""
    path = config.DICTOR_AUDIO_DIR / "sources.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    label = data.get(item_id) if isinstance(data, dict) else None
    return label if isinstance(label, str) and label.strip() else None
