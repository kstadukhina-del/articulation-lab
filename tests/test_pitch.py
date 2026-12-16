import io
import wave

import numpy as np
import pytest

from articulation_lab import pitch

SR = 16000


def synth(levels, dur=0.45, base=180.0):
    """Гласноподобный сигнал с заданным контуром высоты (уровни 1–5 шкалы тонов)."""
    n = int(SR * dur)
    lv = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(levels)), levels)
    f0 = base * 2 ** ((lv - 3) * pitch.SEMITONES_PER_LEVEL / 12)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    sig = sum(np.sin(k * phase) / k for k in range(1, 6))
    env = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.02 * SR))
    silence = np.zeros(int(0.1 * SR))
    return np.concatenate([silence, 0.3 * sig * env, silence])


def to_wav(signal, width=2):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(width)
        wf.setframerate(SR)
        wf.writeframes((np.clip(signal, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def test_f0_of_steady_tone():
    f0 = pitch.f0_track(synth([3, 3], base=200.0), SR)
    voiced = f0[~np.isnan(f0)]
    assert len(voiced) > 20
    assert np.median(voiced) == pytest.approx(200.0, rel=0.03)


@pytest.mark.parametrize("base", [120.0, 220.0])
@pytest.mark.parametrize("tone", [1, 2, 3, 4])
def test_tone_recognised_from_synthetic_contour(tone, base):
    result = pitch.analyze_signal(synth(pitch._TONE_LEVELS[tone], base=base), SR)
    assert result.ok
    assert result.best_tone == tone
    assert result.similarity[tone] >= 70
    assert len(result.contour) == pitch.N_POINTS


def test_wav_roundtrip():
    result = pitch.analyze_wav(to_wav(synth(pitch._TONE_LEVELS[4])))
    assert result.ok and result.best_tone == 4


def test_silence_and_noise_are_not_scored():
    assert not pitch.analyze_wav(to_wav(np.zeros(SR))).ok
    rng = np.random.default_rng(0)
    assert not pitch.analyze_signal(rng.normal(0, 0.1, SR), SR).ok


def test_broken_file_reported_not_raised():
    result = pitch.analyze_wav(b"this is not a wav file")
    assert not result.ok and "WAV" in result.message


def test_templates_are_centered():
    for tone in (1, 2, 3, 4):
        assert abs(pitch.template(tone).mean()) < 1e-9
    assert np.ptp(pitch.template(1)) == 0
    assert pitch.template(2)[-1] > pitch.template(2)[0]
    assert pitch.template(4)[-1] < pitch.template(4)[0]
