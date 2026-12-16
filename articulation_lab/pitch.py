"""ЭКСПЕРИМЕНТАЛЬНЫЙ анализ тона: контур высоты голоса (F0) и сравнение с эталонным контуром.

Локальная обработка сигнала на NumPy, без нейросетей и внешних сервисов.
Метод: покадровая автокорреляция -> F0 -> полутоны относительно среднего -> сравнение
формы контура с идеализированными контурами четырёх тонов путунхуа (55, 35, 214, 51).

Ограничения (их нужно понимать при интерпретации):
* оценивается только форма мелодического контура одного изолированного слога;
* согласные, придыхание, качество гласного и нейтральный тон не анализируются;
* шум, шёпот, скрипучий голос и очень короткие записи дают ненадёжный результат;
* результат не заменяет экспертную оценку и в статистику исследования не попадает.
"""
from __future__ import annotations

import io
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

N_POINTS = 20          # число точек нормализованного контура
SEMITONES_PER_LEVEL = 3.0   # одна ступень пятиуровневой шкалы ≈ 3 полутона
FMIN, FMAX = 70.0, 500.0

# Идеализированные контуры по шкале Чжао Юаньжэня (уровни 1–5), опорные точки
_TONE_LEVELS = {
    1: [5, 5, 5],
    2: [3, 3.6, 5],
    3: [2, 1, 1.4, 4],
    4: [5, 3.5, 1],
}
TONE_NAMES = {
    1: "1-й тон (высокий ровный, 55)",
    2: "2-й тон (восходящий, 35)",
    3: "3-й тон (нисходяще-восходящий, 214)",
    4: "4-й тон (нисходящий, 51)",
}


@dataclass
class ToneResult:
    ok: bool
    message: str = ""
    contour: np.ndarray = field(default_factory=lambda: np.array([]))  # полутоны, центрированы
    distances: dict = field(default_factory=dict)      # тон -> RMSE в полутонах
    similarity: dict = field(default_factory=dict)     # тон -> 0..100
    best_tone: int | None = None
    mean_f0: float | None = None


def read_wav(source) -> tuple[np.ndarray, int]:
    """Читает PCM WAV (путь, bytes или file-like) -> моно-сигнал float в [-1, 1] и частоту."""
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    elif isinstance(source, Path):
        source = str(source)
    with wave.open(source, "rb") as wf:
        sr = wf.getframerate()
        width = wf.getsampwidth()
        channels = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    if width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        val = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        val = np.where(val >= 1 << 23, val - (1 << 24), val)
        data = val.astype(np.float64) / float(1 << 23)
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float64) / float(1 << 31)
    else:
        raise ValueError(f"Неподдерживаемая разрядность WAV: {width * 8} бит")
    if channels > 1:
        data = data[: len(data) // channels * channels].reshape(-1, channels).mean(axis=1)
    return data, sr


def f0_track(signal: np.ndarray, sr: int, frame_ms: float = 40.0, hop_ms: float = 10.0) -> np.ndarray:
    """Покадровая оценка F0 автокорреляцией. Невокализованные кадры — NaN."""
    signal = np.asarray(signal, dtype=np.float64)
    signal = signal - signal.mean() if len(signal) else signal
    frame = int(sr * frame_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    lag_min = max(2, int(sr / FMAX))
    lag_max = int(sr / FMIN)
    if len(signal) < frame or lag_max >= frame:
        return np.array([])
    peak = np.max(np.abs(signal)) or 1.0
    energy_floor = (0.05 * peak) ** 2
    window = np.hanning(frame)
    # автокорреляция самого окна — для компенсации его затухания
    win_ac = np.correlate(window, window, mode="full")[frame - 1:]
    win_ac = win_ac / win_ac[0]
    out = []
    for start in range(0, len(signal) - frame + 1, hop):
        chunk = signal[start:start + frame]
        if np.mean(chunk ** 2) < energy_floor:
            out.append(np.nan)
            continue
        chunk = chunk * window
        spec = np.fft.rfft(chunk, 2 * frame)
        ac = np.fft.irfft(np.abs(spec) ** 2)[:frame]
        if ac[0] <= 0:
            out.append(np.nan)
            continue
        ac = ac / ac[0] / np.maximum(win_ac, 1e-3)
        segment = ac[lag_min:lag_max + 1]
        top = float(segment.max())
        if top < 0.5:
            out.append(np.nan)
            continue
        # берём самый короткий лаг среди почти максимальных — защита от октавных ошибок вниз
        candidates = np.where(segment >= 0.9 * top)[0]
        lag = int(candidates[0])
        while lag + 1 < len(segment) and segment[lag + 1] > segment[lag]:
            lag += 1
        lag += lag_min
        # параболическое уточнение пика
        if 1 <= lag < frame - 1:
            a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
            denom = a - 2 * b + c
            shift = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
        else:
            shift = 0.0
        out.append(sr / (lag + shift))
    return np.array(out)


def _clean(f0: np.ndarray) -> np.ndarray:
    """Оставляет самый длинный вокализованный участок и сглаживает выбросы медианой."""
    voiced = ~np.isnan(f0)
    best, best_len, start = (0, 0), 0, None
    gap = 0
    for i, v in enumerate(list(voiced) + [False, False, False]):
        if v:
            if start is None:
                start = i
            gap = 0
        elif start is not None:
            gap += 1
            if gap > 2:  # допускаем разрывы до 2 кадров
                end = i - gap + 1
                if end - start > best_len:
                    best, best_len = (start, end), end - start
                start, gap = None, 0
    seg = f0[best[0]:best[1]]
    seg = seg[~np.isnan(seg)]
    if len(seg) >= 5:
        padded = np.pad(seg, 2, mode="edge")
        seg = np.array([np.median(padded[i:i + 5]) for i in range(len(seg))])
    return seg


def template(tone: int, n: int = N_POINTS) -> np.ndarray:
    """Эталонный контур тона в полутонах, центрированный по среднему."""
    levels = np.array(_TONE_LEVELS[tone], dtype=float)
    x = np.linspace(0, 1, len(levels))
    contour = np.interp(np.linspace(0, 1, n), x, levels) * SEMITONES_PER_LEVEL
    return contour - contour.mean()


def analyze_signal(signal: np.ndarray, sr: int) -> ToneResult:
    f0 = f0_track(signal, sr)
    seg = _clean(f0) if len(f0) else np.array([])
    if len(seg) < 8:
        return ToneResult(False, "Не удалось выделить устойчивый голосовой участок "
                                 "(слишком короткая или тихая запись, шум).")
    semis = 12.0 * np.log2(seg / np.mean(seg))
    contour = np.interp(np.linspace(0, 1, N_POINTS), np.linspace(0, 1, len(semis)), semis)
    contour = contour - contour.mean()
    distances, similarity = {}, {}
    for tone in _TONE_LEVELS:
        rmse = float(np.sqrt(np.mean((contour - template(tone)) ** 2)))
        distances[tone] = rmse
        similarity[tone] = round(max(0.0, 1.0 - rmse / 6.0) * 100)
    best = min(distances, key=distances.get)
    return ToneResult(True, "", contour, distances, similarity, best, float(np.mean(seg)))


def analyze_wav(source) -> ToneResult:
    """Анализ WAV-файла. Ошибки чтения возвращаются как ToneResult(ok=False)."""
    try:
        signal, sr = read_wav(source)
    except Exception as exc:  # повреждённый или не-PCM файл
        return ToneResult(False, f"Не удалось прочитать WAV-файл: {exc}")
    if len(signal) < sr * 0.15:
        return ToneResult(False, "Запись слишком короткая для анализа.")
    return analyze_signal(signal, sr)
