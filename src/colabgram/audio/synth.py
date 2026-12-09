"""Original procedural background music (numpy only, no samples).

Everything here is synthesized from scratch: soft detuned pads whose brightness breathes
with a slow LFO, piano-like plucks built from decaying additive partials, a quiet sine bass,
a Schroeder-style reverb and a stereo delay. Chord progressions are generic diatonic
movements and melodies are drawn at random from chord tones by a seeded generator, so the
music is original and deterministic per ``(preset, seed)``. It deliberately does not imitate
any existing composer or theme.
"""

from __future__ import annotations

import wave
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..primitives import ScriptError

SAMPLE_RATE = 44100
MAX_SECONDS = 3600.0

# Chord qualities as semitone intervals above the chord root.
_QUALITIES = {
    "maj7": (0, 4, 7, 11),
    "maj9": (0, 4, 7, 11, 14),
    "add9": (0, 4, 7, 14),
    "m7": (0, 3, 7, 10),
    "m9": (0, 3, 7, 10, 14),
    "sus2": (0, 2, 7, 14),
    "sus4": (0, 5, 7, 12),
    "6add9": (0, 4, 9, 14),
}


@dataclass(frozen=True)
class Preset:
    name: str
    description: str
    key: int  # MIDI note of the tonic, pad register
    progression: tuple[tuple[int, str], ...]  # (root offset in semitones, quality)
    chord_seconds: float
    bpm: float
    pluck_density: float  # probability of a pluck per beat
    brightness: float  # pad harmonic roll-off (higher = brighter)
    pluck_level: float
    reverb: float  # wet amount


PRESETS: dict[str, Preset] = {
    p.name: p
    for p in (
        Preset(
            "ambient",
            "warm, slow-moving pads with sparse bell-like notes; calm and spacious",
            50,
            ((0, "maj9"), (-3, "m9"), (5, "maj7"), (7, "sus2")),
            8.0, 60, 0.30, 2.2, 0.30, 0.45,
        ),
        Preset(
            "curious",
            "minor-key, gently questioning arpeggios over soft pads; for explanations",
            57,
            ((0, "m9"), (-4, "maj7"), (3, "add9"), (-2, "sus2")),
            6.0, 76, 0.55, 2.0, 0.34, 0.40,
        ),
        Preset(
            "uplifting",
            "bright major colours, a little more movement; for reveals and conclusions",
            48,
            ((5, "maj7"), (0, "add9"), (7, "sus4"), (-3, "m7")),
            5.0, 88, 0.55, 2.6, 0.32, 0.38,
        ),
        Preset(
            "focus",
            "dark, minimal and steady; a low drone with rare notes that stays out of the way",
            52,
            ((0, "m9"), (0, "m9"), (-4, "maj7"), (5, "m7")),
            10.0, 64, 0.16, 1.6, 0.26, 0.50,
        ),
    )
}


def _midi_hz(note: float) -> float:
    return 440.0 * 2.0 ** ((note - 69.0) / 12.0)


def _check(preset: str, seconds: float) -> Preset:
    if preset not in PRESETS:
        raise ScriptError(
            f"unknown music preset '{preset}'; valid presets: {', '.join(sorted(PRESETS))}"
        )
    if (
        isinstance(seconds, bool)
        or not isinstance(seconds, (int, float))
        or not 0 < seconds <= MAX_SECONDS
    ):
        raise ScriptError(f"seconds must be a number > 0 and <= {MAX_SECONDS:g}")
    return PRESETS[preset]


# -- voices --------------------------------------------------------------------
_PAD_DECIMATION = 4  # pads hold nothing above 5 kHz, so they are built at 11.025 kHz


def _upsample(x: np.ndarray, factor: int) -> np.ndarray:
    """Band-limited (spectral zero-padding) upsampling by an integer factor."""
    m = len(x)
    spec = np.fft.rfft(x, axis=0)
    full = np.zeros((m * factor // 2 + 1, x.shape[1]), dtype=complex)
    full[: len(spec)] = spec
    return np.fft.irfft(full, n=m * factor, axis=0) * factor


def _smooth(x: int) -> int:
    """Smallest 2^a*3^b*5^c >= x, so FFTs over the buffer stay fast."""
    best = 1 << max(0, (x - 1).bit_length())
    f5 = 1
    while f5 < best:
        f35 = f5
        while f35 < best:
            f = f35
            while f < x:
                f *= 2
            best = min(best, f)
            f35 *= 3
        f5 *= 5
    return best


def _pad(p: Preset, n: int, rng: np.random.Generator) -> np.ndarray:
    m = -(-n // _PAD_DECIMATION)
    return _upsample(_pad_low(p, m, rng, SAMPLE_RATE // _PAD_DECIMATION), _PAD_DECIMATION)[:n]


def _pad_low(p: Preset, n: int, rng: np.random.Generator, sr: int) -> np.ndarray:
    """Detuned band-limited saws plus a sine, brightness swept by a slow LFO."""
    out = np.zeros((n, 2))
    seg = int(p.chord_seconds * sr)
    xfade = int(min(2.0, p.chord_seconds / 3) * sr)
    voices = ((-8.0, 0.15), (0.0, 0.5), (8.0, 0.85))  # (cents detune, pan)
    lfo_rate = 1.0 / rng.uniform(9.0, 14.0)
    lfo_phase = rng.uniform(0, 2 * np.pi)
    index = 0
    start = 0
    while start - xfade < n:
        root, quality = p.progression[index % len(p.progression)]
        a, b = max(0, start - xfade), min(n, start + seg + xfade)
        length = b - a
        if length <= 0:
            break
        t = np.arange(a, b) / sr
        env = np.ones(length)
        ramp = min(2 * xfade, length // 2)
        if ramp > 0:
            curve = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, ramp))
            if a > 0:
                env[:ramp] = curve
            env[-ramp:] *= curve[::-1]
        bright = p.brightness * (1.0 + 0.35 * np.sin(2 * np.pi * lfo_rate * t + lfo_phase))
        weights = [env * np.exp(-(k - 1) / bright) / k for k in range(1, 7)]
        base = p.key + ((root + 5) % 12) - 5
        notes = [base + iv for iv in _QUALITIES[quality]]
        for note in notes:
            f0 = _midi_hz(note)
            for cents, pan in voices:
                f = f0 * 2.0 ** (cents / 1200.0)
                phase = rng.uniform(0, 2 * np.pi)
                wave_ = np.zeros(length)
                for k in range(1, 7):
                    if f * k > 5000:
                        break
                    wave_ += np.sin(2 * np.pi * f * k * t + phase * k) * weights[k - 1]
                out[a:b, 0] += wave_ * (1 - pan)
                out[a:b, 1] += wave_ * pan
            sine = np.sin(2 * np.pi * f0 * t + rng.uniform(0, 2 * np.pi)) * env
            out[a:b] += sine[:, None] * 0.25
        index += 1
        start += seg
    return out / (len(voices) * 4.0)


def _bass(p: Preset, n: int, rng: np.random.Generator) -> np.ndarray:
    sr = SAMPLE_RATE
    out = np.zeros(n)
    seg = int(p.chord_seconds * sr)
    for i, start in enumerate(range(0, n, seg)):
        root, _ = p.progression[i % len(p.progression)]
        f = _midi_hz(p.key - 12 + ((root + 5) % 12) - 5)
        length = min(seg, n - start)
        t = np.arange(length) / sr
        env = np.minimum(1.0, t / 0.8) * np.minimum(1.0, (length / sr - t) / 0.8)
        out[start : start + length] += (
            np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)
        ) * np.clip(env, 0, 1)
    return np.stack([out, out], axis=1) * 0.2


def _plucks(p: Preset, n: int, rng: np.random.Generator) -> np.ndarray:
    """Soft piano-like notes: inharmonic additive partials, higher ones decay faster."""
    sr = SAMPLE_RATE
    out = np.zeros((n, 2))
    beat = 60.0 / p.bpm
    note_len = int(3.5 * sr)
    t = np.arange(note_len) / sr
    attack = 1.0 - np.exp(-t / 0.006)
    walk = 2
    step = 0
    time = beat * rng.integers(1, 3)
    while time < n / sr:
        strong = step % 4 == 0
        if rng.random() < (p.pluck_density * (1.4 if strong else 0.8)):
            chord_i = int(time / p.chord_seconds) % len(p.progression)
            root, quality = p.progression[chord_i]
            base = p.key + 12 + ((root + 5) % 12) - 5
            tones = [base + iv for iv in _QUALITIES[quality]] + [
                base + 12 + iv for iv in _QUALITIES[quality][:2]
            ]
            walk = int(np.clip(walk + rng.integers(-2, 3), 0, len(tones) - 1))
            f0 = _midi_hz(tones[walk])
            velocity = rng.uniform(0.45, 0.9) * (1.0 if strong else 0.8)
            tone = np.zeros(note_len)
            for k in range(1, 8):
                fk = f0 * k * np.sqrt(1 + 0.0004 * k * k)
                if fk > 6000:
                    break
                tone += (
                    np.sin(2 * np.pi * fk * t + rng.uniform(0, 2 * np.pi))
                    * np.exp(-t * (0.9 + 0.8 * k))
                    / k**1.6
                )
            tone *= attack * velocity
            s = int(time * sr)
            e = min(n, s + note_len)
            pan = rng.uniform(0.3, 0.7)
            out[s:e, 0] += tone[: e - s] * (1 - pan)
            out[s:e, 1] += tone[: e - s] * pan
        step += 1
        time += beat * (2 if rng.random() < 0.25 else 1)
    return out


# -- effects -------------------------------------------------------------------
def _comb(x: np.ndarray, delay: int, gain: float) -> np.ndarray:
    """y[n] = x[n] + gain * y[n - delay], vectorized one delay-block at a time."""
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += gain * y[s - delay : e - delay]
    return y


def _allpass(x: np.ndarray, delay: int, gain: float) -> np.ndarray:
    v = -gain * x
    v[delay:] += x[:-delay]
    return _comb(v, delay, gain)


def _reverb(x: np.ndarray) -> np.ndarray:
    wet = np.zeros_like(x)
    for ch, spread in ((0, 0), (1, 23)):
        mono = x[:, ch]
        acc = np.zeros(len(mono))
        for d in (1557, 1617, 1491, 1422, 1277, 1356):
            acc += _comb(mono, d + spread, 0.82)
        for d in (556, 441, 341):
            acc = _allpass(acc, d + spread, 0.5)
        wet[:, ch] = acc / 6.0
    return wet


def _delay(x: np.ndarray, beat: float) -> np.ndarray:
    out = np.zeros_like(x)
    out[:, 0] = _comb(x[:, 0], int(beat * 0.75 * SAMPLE_RATE), 0.35)
    out[:, 1] = _comb(x[:, 1], int(beat * 1.0 * SAMPLE_RATE), 0.35)
    return out


def _tone_shape(x: np.ndarray) -> np.ndarray:
    """Smooth high-pass at ~35 Hz and warm low-pass above ~5 kHz, done in the spectrum."""
    spec = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1.0 / SAMPLE_RATE)
    gain = 1.0 / (1.0 + (f / 5500.0) ** 4) * (1.0 / (1.0 + (35.0 / np.maximum(f, 1e-3)) ** 4))
    return np.fft.irfft(spec * gain[:, None], n=len(x), axis=0)


def _fades(x: np.ndarray, fade: float) -> np.ndarray:
    n = len(x)
    length = int(min(max(fade, 0.01) * SAMPLE_RATE, n // 2))
    if length >= 2:
        curve = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, length))
        x[:length] *= curve[:, None]
        x[-length:] *= curve[::-1, None]
    else:
        x[:] = 0.0
    return x


def synthesize(preset: str, seconds: float, seed: int = 0, fade: float = 2.0) -> np.ndarray:
    """Return ``(round(seconds * 44100), 2)`` float32 stereo samples in [-1, 1]."""
    p = _check(preset, seconds)
    n = max(1, int(round(seconds * SAMPLE_RATE)))
    rng = np.random.default_rng([int(seed), zlib.crc32(p.name.encode())])
    tail = int(1.5 * SAMPLE_RATE)  # render past the end so the reverb is already full
    total = _PAD_DECIMATION * _smooth(-(-(n + tail) // _PAD_DECIMATION))
    pad = _pad(p, total, rng)
    plucks = _plucks(p, total, rng)
    dry = pad * 0.55 + _bass(p, total, rng) * 0.6 + plucks * p.pluck_level
    mix = dry + _reverb(dry) * p.reverb + _delay(plucks * p.pluck_level, 60.0 / p.bpm) * 0.25
    mix = _tone_shape(mix)[:n]
    rms = float(np.sqrt(np.mean(mix**2))) or 1.0
    mix *= 0.16 / rms
    mix = 0.95 * np.tanh(mix / 0.95)  # soft limiter: peak stays below 0.95
    return _fades(mix, fade).astype(np.float32)


def write_wav(path: str | Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    """Write float stereo samples as 16-bit PCM WAV (stdlib ``wave``)."""
    path = Path(path)
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    pcm = np.round(np.clip(data, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(pcm.shape[1])
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return path
