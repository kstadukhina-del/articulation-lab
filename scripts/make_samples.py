"""Разовая подготовка образцов произношения через облачный синтез речи ElevenLabs.

Приложению этот скрипт не нужен: оно только проигрывает готовые файлы из materials/audio/.
Скрипт отправляет в ElevenLabs тексты заданий (слова из materials/*.json) и ничего больше.

Ключ берётся из переменной окружения ELEVENLABS_API_KEY или из файла .env в корне проекта
(строка ELEVENLABS_API_KEY=...). Файл .env в репозиторий не попадает.

Запуск:
    python scripts/make_samples.py --voices            # показать доступные голоса
    python scripts/make_samples.py --en-voice ID --zh-voice ID
    python scripts/make_samples.py --exercises --skip-test-items --en-voice ID --zh-voice ID
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from articulation_lab import config, materials  # noqa: E402

API = "https://api.elevenlabs.io/v1"
LANG_CODE = {"en": "en", "zh": "zh"}


def api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    env_file = ROOT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "ELEVENLABS_API_KEY":
                key = value.strip().strip('"').strip("'")
    if not key:
        sys.exit("Не найден ключ: задайте ELEVENLABS_API_KEY или создайте файл .env")
    return key


def call(method: str, path: str, key: str, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("xi-api-key", key)
    req.add_header("User-Agent", "sample-maker/1.0")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"HTTP {err.code}: {detail}") from None


def list_voices(key: str) -> None:
    voices = json.loads(call("GET", "/voices", key)).get("voices", [])
    for v in voices:
        labels = v.get("labels") or {}
        print(v["voice_id"], "|", v.get("name"), "|", v.get("category"), "|",
              labels.get("language"), labels.get("accent"), labels.get("gender"))


def synthesize(key: str, text: str, voice: str, model: str, lang: str, fmt: str) -> bytes:
    body = {"text": text, "model_id": model, "language_code": LANG_CODE[lang],
            "voice_settings": {"stability": 0.75, "similarity_boost": 0.75, "speed": 0.9}}
    return call("POST", f"/text-to-speech/{voice}?output_format={fmt}", key, body)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--en-voice")
    ap.add_argument("--zh-voice")
    ap.add_argument("--en-voice-name", default="")
    ap.add_argument("--zh-voice-name", default="")
    ap.add_argument("--model", default="eleven_flash_v2_5")
    ap.add_argument("--en-model", help="модель для английского; по умолчанию --model")
    ap.add_argument("--zh-model", help="модель для китайского; по умолчанию --model")
    ap.add_argument("--exercises", action="store_true", help="озвучить упражнения тренажёра")
    ap.add_argument("--skip-test-items", action="store_true", help="не трогать задания теста")
    ap.add_argument("--format", default="mp3_44100_128")
    ap.add_argument("--only", nargs="*", help="идентификаторы заданий; по умолчанию все")
    ap.add_argument("--force", action="store_true", help="перезаписать существующие файлы")
    args = ap.parse_args()
    key = api_key()
    if args.voices:
        list_voices(key)
        return
    args.models = {"en": args.en_model or args.model, "zh": args.zh_model or args.model}

    out = config.DICTOR_AUDIO_DIR
    out.mkdir(parents=True, exist_ok=True)
    sources_path = out / "sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.exists() else {}
    ext = ".mp3" if args.format.startswith("mp3") else ".pcm"
    for lang, voice, voice_name in (("en", args.en_voice, args.en_voice_name),
                                    ("zh", args.zh_voice, args.zh_voice_name)):
        if not voice or args.skip_test_items:
            continue
        model = args.models[lang]
        for item in materials.items(lang):
            if args.only and item["id"] not in args.only:
                continue
            target = out / f"{item['id']}{ext}"
            if target.exists() and not args.force:
                continue
            audio = synthesize(key, materials.item_tts_text(item), voice, model, lang, args.format)
            target.write_bytes(audio)
            name = f", голос {voice_name}" if voice_name else ""
            sources[item["id"]] = (f"синтезированная речь ElevenLabs (модель {model}{name}), "
                                   "не запись носителя языка")
            print(item["id"], len(audio))
            time.sleep(0.4)
    if args.exercises:  # упражнения тренажёра: совпадающие слова берём из уже готовых образцов теста
        ready = {(lang, materials.item_tts_text(it)): it["id"]
                 for lang in ("en", "zh") for it in materials.items(lang)}
        voices = {"en": (args.en_voice, args.en_voice_name), "zh": (args.zh_voice, args.zh_voice_name)}
        for ex in materials.exercises():
            lang = ex["language"]
            voice, voice_name = voices[lang]
            for item in ex["items"]:
                if args.only and item["id"] not in args.only:
                    continue
                target = out / f"{item['id']}{ext}"
                if target.exists() and not args.force:
                    continue
                twin = ready.get((lang, item["tts"]))
                twin_file = out / f"{twin}{ext}" if twin else None
                if twin_file is not None and twin_file.exists() and twin in sources:
                    target.write_bytes(twin_file.read_bytes())
                    sources[item["id"]] = sources[twin]
                    print(item["id"], "=", twin)
                    continue
                if not voice:
                    continue
                audio = synthesize(key, item["tts"], voice, args.models[lang], lang, args.format)
                target.write_bytes(audio)
                name = f", голос {voice_name}" if voice_name else ""
                sources[item["id"]] = (f"синтезированная речь ElevenLabs (модель {args.models[lang]}{name}), "
                                       "не запись носителя языка")
                print(item["id"], len(audio))
                time.sleep(0.4)
    sources_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")


if __name__ == "__main__":
    main()
