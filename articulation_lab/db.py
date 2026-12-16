"""Хранилище SQLite: участники, записи, экспертные оценки, прогресс упражнений."""
from __future__ import annotations

import re
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS participants (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    grp         TEXT NOT NULL CHECK (grp IN ('anglophile', 'sinologist')),
    level_en    TEXT NOT NULL,
    level_zh    TEXT NOT NULL,
    is_demo     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recordings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    participant_id  INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
    item_id         TEXT NOT NULL,
    stage           TEXT NOT NULL CHECK (stage IN ('pre', 'post', 'training')),
    path            TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    UNIQUE (participant_id, item_id, stage)
);
CREATE TABLE IF NOT EXISTS ratings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    participant_id  INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
    phenomenon_id   TEXT NOT NULL,
    stage           TEXT NOT NULL CHECK (stage IN ('pre', 'post')),
    criterion       TEXT NOT NULL,
    score           INTEGER NOT NULL CHECK (score BETWEEN 0 AND 5),
    comment         TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    UNIQUE (participant_id, phenomenon_id, stage, criterion)
);
CREATE TABLE IF NOT EXISTS exercise_progress (
    participant_id  INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
    exercise_id     TEXT NOT NULL,
    done            INTEGER NOT NULL DEFAULT 0,
    repeats         INTEGER NOT NULL DEFAULT 0,
    updated_at      TEXT NOT NULL,
    PRIMARY KEY (participant_id, exercise_id)
);
"""

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect():
    conn = sqlite3.connect(config.db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def valid_code(code: str) -> bool:
    return bool(CODE_RE.match(code or ""))


# --- Участники ----------------------------------------------------------------
def save_participant(code: str, grp: str, level_en: str, level_zh: str, is_demo: bool = False) -> int:
    """Создаёт участника или обновляет профиль с тем же кодом. Возвращает id."""
    code = (code or "").strip()
    if not valid_code(code):
        raise ValueError("Код участника: 3–20 символов, латинские буквы, цифры, дефис, подчёркивание.")
    if grp not in config.GROUPS:
        raise ValueError(f"Неизвестная группа: {grp}")
    with connect() as conn:
        conn.execute(
            """INSERT INTO participants (code, grp, level_en, level_zh, is_demo, created_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(code) DO UPDATE SET grp = excluded.grp,
                   level_en = excluded.level_en, level_zh = excluded.level_zh""",
            (code, grp, level_en, level_zh, int(is_demo), _now()),
        )
        row = conn.execute("SELECT id FROM participants WHERE code = ?", (code,)).fetchone()
        return int(row["id"])


def get_participant(participant_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM participants WHERE id = ?", (participant_id,)).fetchone()
        return dict(row) if row else None


def get_participant_by_code(code: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM participants WHERE code = ?", (code.strip(),)).fetchone()
        return dict(row) if row else None


def participants_df(demo: bool | None = None) -> pd.DataFrame:
    """demo=None — все; True — только демонстрационные; False — только реальные."""
    query = "SELECT * FROM participants"
    params: tuple = ()
    if demo is not None:
        query += " WHERE is_demo = ?"
        params = (int(demo),)
    with connect() as conn:
        return pd.read_sql_query(query + " ORDER BY code", conn, params=params)


def delete_participant(participant_id: int) -> None:
    person = get_participant(participant_id)
    if not person:
        return
    with connect() as conn:
        conn.execute("DELETE FROM participants WHERE id = ?", (participant_id,))
    folder = config.recordings_dir() / person["code"]
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


def delete_demo() -> int:
    with connect() as conn:
        cur = conn.execute("DELETE FROM participants WHERE is_demo = 1")
        return cur.rowcount


# --- Записи -------------------------------------------------------------------
def save_recording(participant_id: int, item_id: str, stage: str, data: bytes) -> Path:
    """Сохраняет WAV-файл и ссылку на него. Повторная запись заменяет прежнюю."""
    person = get_participant(participant_id)
    if not person:
        raise ValueError("Участник не найден")
    folder = config.recordings_dir() / person["code"]
    folder.mkdir(parents=True, exist_ok=True)
    safe_item = re.sub(r"[^A-Za-z0-9_-]", "_", item_id)
    path = folder / f"{stage}_{safe_item}.wav"
    path.write_bytes(data)
    rel = path.relative_to(config.data_dir()).as_posix()
    with connect() as conn:
        conn.execute(
            """INSERT INTO recordings (participant_id, item_id, stage, path, created_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(participant_id, item_id, stage)
               DO UPDATE SET path = excluded.path, created_at = excluded.created_at""",
            (participant_id, item_id, stage, rel, _now()),
        )
    return path


def get_recording(participant_id: int, item_id: str, stage: str) -> dict | None:
    """Возвращает запись с абсолютным путём (abs_path) либо None, если файла нет."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM recordings WHERE participant_id = ? AND item_id = ? AND stage = ?",
            (participant_id, item_id, stage),
        ).fetchone()
    if not row:
        return None
    rec = dict(row)
    rec["abs_path"] = config.data_dir() / rec["path"]
    return rec if rec["abs_path"].exists() else None


def recorded_items(participant_id: int, stage: str) -> set[str]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT item_id FROM recordings WHERE participant_id = ? AND stage = ?",
            (participant_id, stage),
        ).fetchall()
    return {r["item_id"] for r in rows}


def recordings_df() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query("SELECT * FROM recordings", conn)


# --- Экспертные оценки --------------------------------------------------------
def save_ratings(participant_id: int, phenomenon_id: str, stage: str,
                 scores: dict[str, int], comment: str = "") -> None:
    if stage not in config.STAGES:
        raise ValueError(f"Неизвестный этап: {stage}")
    for criterion, score in scores.items():
        if criterion not in config.CRITERIA:
            raise ValueError(f"Неизвестный критерий: {criterion}")
        if not (config.SCORE_MIN <= int(score) <= config.SCORE_MAX):
            raise ValueError("Оценка должна быть в диапазоне 0–5")
    with connect() as conn:
        for criterion, score in scores.items():
            conn.execute(
                """INSERT INTO ratings (participant_id, phenomenon_id, stage, criterion, score, comment, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(participant_id, phenomenon_id, stage, criterion)
                   DO UPDATE SET score = excluded.score, comment = excluded.comment,
                                 created_at = excluded.created_at""",
                (participant_id, phenomenon_id, stage, criterion, int(score), comment.strip(), _now()),
            )


def get_ratings(participant_id: int, phenomenon_id: str, stage: str) -> dict:
    """{'scores': {criterion: score}, 'comment': str}"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT criterion, score, comment FROM ratings "
            "WHERE participant_id = ? AND phenomenon_id = ? AND stage = ?",
            (participant_id, phenomenon_id, stage),
        ).fetchall()
    return {
        "scores": {r["criterion"]: r["score"] for r in rows},
        "comment": rows[0]["comment"] if rows else "",
    }


def ratings_df(demo: bool | None = None) -> pd.DataFrame:
    """Оценки в «длинном» виде вместе с профилем участника."""
    query = """SELECT r.participant_id, p.code, p.grp, p.level_en, p.level_zh, p.is_demo,
                      r.phenomenon_id, r.stage, r.criterion, r.score, r.comment, r.created_at
               FROM ratings r JOIN participants p ON p.id = r.participant_id"""
    params: tuple = ()
    if demo is not None:
        query += " WHERE p.is_demo = ?"
        params = (int(demo),)
    with connect() as conn:
        return pd.read_sql_query(query, conn, params=params)


# --- Прогресс упражнений ------------------------------------------------------
def get_progress(participant_id: int) -> dict[str, dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM exercise_progress WHERE participant_id = ?", (participant_id,)
        ).fetchall()
    return {r["exercise_id"]: dict(r) for r in rows}


def _ensure_progress(conn, participant_id: int, exercise_id: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO exercise_progress (participant_id, exercise_id, updated_at) VALUES (?, ?, ?)",
        (participant_id, exercise_id, _now()),
    )


def set_exercise_done(participant_id: int, exercise_id: str, done: bool) -> None:
    with connect() as conn:
        _ensure_progress(conn, participant_id, exercise_id)
        conn.execute(
            "UPDATE exercise_progress SET done = ?, updated_at = ? WHERE participant_id = ? AND exercise_id = ?",
            (int(done), _now(), participant_id, exercise_id),
        )


def add_exercise_repeat(participant_id: int, exercise_id: str) -> int:
    with connect() as conn:
        _ensure_progress(conn, participant_id, exercise_id)
        conn.execute(
            "UPDATE exercise_progress SET repeats = repeats + 1, updated_at = ? "
            "WHERE participant_id = ? AND exercise_id = ?",
            (_now(), participant_id, exercise_id),
        )
        row = conn.execute(
            "SELECT repeats FROM exercise_progress WHERE participant_id = ? AND exercise_id = ?",
            (participant_id, exercise_id),
        ).fetchone()
        return int(row["repeats"])
