#!/usr/bin/env python3
"""Generate warm, soulful, tactile audio assets for 'Al otro lado del Sofa'.

Produces:
  - assets/audio/bgm/bgm_hub.ogg
  - assets/audio/bgm/bgm_explore.ogg
  - assets/audio/bgm/bgm_boss.ogg
  - assets/audio/bgm/bgm_finale_warm.ogg
  - assets/audio/sfx/*.wav (19 handcrafted foley & gameplay cues, 44.1 kHz, 16-bit PCM)

BGM uses Google GenAI Lyria 4 (when available and GEMINI_API_KEY is set), mastered
into seamless stereo Ogg Vorbis loops at -17 LUFS / -1.5 dBTP via ffmpeg.
If Lyria 4 is unavailable or --bgm-mode synth is passed, a warm polyphonic
physical-modeling synthesizer (music box, felt piano, celesta, pizzicato, marimba,
soft chamber strings, gentle distant rain) creates the 4 BGM loops instead.

All 19 SFX are synthesized via layered physical modeling, modal resonance,
Karplus-Strong plucks, filtered craft-material noise (paper, cardboard, vinyl,
glass, wood, wire), and a subtle warm-room convolution reverb.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal

REPO_ROOT = Path(__file__).resolve().parents[1]
BGM_DIR = REPO_ROOT / "assets" / "audio" / "bgm"
SFX_DIR = REPO_ROOT / "assets" / "audio" / "sfx"

SR_SFX = 44100
SR_BGM = 48000

TARGET_LUFS = -17.0
TARGET_TP = -1.5
TARGET_LRA = 9.0

BGM_SPECS: Dict[str, dict] = {
    "bgm_hub": {
        "prompt": (
            "Instrumental only, zero vocals, zero lyrics, no choir singing words, "
            "no speech. Cozy nostalgic indie game lullaby loop, about 45 seconds, "
            "steady gentle 76 BPM in F major: intimate wooden music box and warm "
            "close-miked felt piano melody with delicate acoustic harp arpeggios "
            "and very soft distant rain pattering lightly against a bedroom window. "
            "Handcrafted childhood storybook warmth like a wooden toy under a warm "
            "amber desk lamp. Consistent mellow dynamics, no sudden climax, no fade "
            "to silence at the end, smooth loopable musical texture."
        ),
        "crossfade_s": 3.5,
        "max_loop_s": 56.0,
        "target_lufs": -17.2,
    },
    "bgm_explore": {
        "prompt": (
            "Instrumental only, zero vocals, zero lyrics, no speech. Playful "
            "curious miniature adventure loop for a handcrafted paper-diorama "
            "indie game, about 50 seconds, steady buoyant 108 BPM in G major: "
            "bouncy pizzicato strings, warm wooden marimba, sparkling celesta "
            "counter-melody, gentle brushed snare shuffle and soft upright bass. "
            "Whimsical, charming, cozy exploration feel like Yoshi's Crafted World "
            "meets Paper Mario. Consistent playful groove, no harsh synths, no "
            "fade out at the end, seamless loopable arrangement."
        ),
        "crossfade_s": 3.0,
        "max_loop_s": 58.0,
        "target_lufs": -17.0,
    },
    "bgm_boss": {
        "prompt": (
            "Instrumental only, zero vocals, zero lyrics, no speech. Whimsical "
            "theatrical mischievous boss waltz in 3/4 time for a cozy storybook "
            "game, about 50 seconds, steady bouncy 144 BPM in D minor / D harmonic "
            "minor: playful bassoon and staccato woodwinds, warm muted brass "
            "oom-pah-pah, crisp pizzicato strings, quirky xylophone runs, "
            "glockenspiel accents, light timpani and playful tambourine. Charming "
            "mischief like Luigi's Mansion and Paper Mario bosses, NOT scary, NOT "
            "heavy metal, NOT distorted. Consistent energy, smooth loopable ending "
            "without silence or fade out."
        ),
        "crossfade_s": 2.8,
        "max_loop_s": 58.0,
        "target_lufs": -16.6,
    },
    "bgm_finale_warm": {
        "prompt": (
            "Instrumental only, zero vocals, zero lyrics, no speech. Emotional "
            "bittersweet warm storybook finale and credits theme, about 55 seconds, "
            "tender 72 BPM in C major: starts with an intimate delicate solitary "
            "music box motif, then gently blooms into warm felt piano, glowing "
            "chamber string ensemble swells, soft harp glissandos and gentle "
            "distant wind chimes. Deeply nostalgic, comforting, like hugging a "
            "childhood sweater by a glowing window. Warm acoustic mix, never harsh "
            "or overly loud, smooth resolved tail that loops gently without silence."
        ),
        "crossfade_s": 4.0,
        "max_loop_s": 64.0,
        "target_lufs": -17.0,
    },
}

SFX_EXPECTED = [
    "sfx_jump.wav",
    "sfx_land.wav",
    "sfx_attack.wav",
    "sfx_lamp_on.wav",
    "sfx_lamp_off.wav",
    "sfx_flap_fold.wav",
    "sfx_sticker_pop.wav",
    "sfx_bounce.wav",
    "sfx_pinta_trail.wav",
    "sfx_clip_tether.wav",
    "sfx_borrador_roll.wav",
    "sfx_lupa_beam.wav",
    "sfx_enemy_stun.wav",
    "sfx_enemy_calm.wav",
    "sfx_player_hurt.wav",
    "sfx_paper_revive.wav",
    "sfx_page_turn.wav",
    "sfx_victory_chime.wav",
    "sfx_dialogue_blip.wav",
]


# ---------------------------------------------------------------------------
# DSP Utility Primitives
# ---------------------------------------------------------------------------

def _note_hz(note: str) -> float:
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
             "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
    m = re.fullmatch(r"([A-G][#b]?)(-?\d)", note.strip())
    if not m:
        raise ValueError(f"Invalid note: {note}")
    semis = (int(m.group(2)) + 1) * 12 + names[m.group(1)]
    return 440.0 * (2.0 ** ((semis - 69) / 12.0))


def _ensure_stereo(x: np.ndarray) -> np.ndarray:
    if x.ndim == 1:
        return np.stack([x, x], axis=1)
    return x


def _pan(mono: np.ndarray, pan: float) -> np.ndarray:
    """Equal-power pan in [-1, 1]."""
    p = float(np.clip(pan, -1.0, 1.0))
    angle = (p + 1.0) * (math.pi / 4.0)
    return np.stack([mono * math.cos(angle), mono * math.sin(angle)], axis=1)


def _mix_at(buf: np.ndarray, clip: np.ndarray, start_s: float, sr: int, gain: float = 1.0) -> None:
    i0 = int(round(start_s * sr))
    if i0 >= len(buf):
        return
    if i0 < 0:
        clip = clip[-i0:]
        i0 = 0
    n = min(len(clip), len(buf) - i0)
    if n <= 0:
        return
    if buf.ndim == 2 and clip.ndim == 1:
        buf[i0:i0 + n, 0] += clip[:n] * gain
        buf[i0:i0 + n, 1] += clip[:n] * gain
    else:
        buf[i0:i0 + n] += clip[:n] * gain


def _pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n)
    # Voss-McCartney approximation via 1/sqrt(f) FFT shaping (super smooth)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0)
    scale = np.ones_like(freqs)
    nz = freqs > 0
    scale[nz] = 1.0 / np.sqrt(freqs[nz])
    scale[0] = 0.0
    pink = np.fft.irfft(spec * scale, n=n)
    m = np.max(np.abs(pink))
    return pink / m if m > 1e-9 else pink


def _butter(kind: str, cutoff, sr: int, order: int = 3):
    nyq = 0.5 * sr
    if isinstance(cutoff, (tuple, list)):
        wn = [max(10.0, min(nyq * 0.96, c)) / nyq for c in cutoff]
    else:
        wn = max(10.0, min(nyq * 0.96, cutoff)) / nyq
    return signal.butter(order, wn, btype=kind, output="sos")


def _filter(x: np.ndarray, kind: str, cutoff, sr: int, order: int = 3) -> np.ndarray:
    sos = _butter(kind, cutoff, sr, order=order)
    return signal.sosfilt(sos, x, axis=0)


def _swept_bandpass(x: np.ndarray, f_start: float, f_end: float, q: float, sr: int,
                    f_mid: Optional[float] = None) -> np.ndarray:
    """Smooth time-varying state-variable bandpass filter for paper/brush whooshes."""
    n = len(x)
    t = np.linspace(0.0, 1.0, n, endpoint=False)
    if f_mid is not None:
        # Smooth quadratic curve start -> mid -> end
        f_env = (1 - t) ** 2 * f_start + 2 * (1 - t) * t * f_mid + t ** 2 * f_end
    else:
        f_env = f_start * ((f_end / max(f_start, 1.0)) ** t)
    f_env = np.clip(f_env, 40.0, sr * 0.42)
    damp = 1.0 / max(q, 0.4)
    y = np.zeros(n, dtype=np.float64)
    low = 0.0
    band = 0.0
    # Chamberlin SVF with clamped frequency for guaranteed stability
    for i in range(n):
        f = 2.0 * math.sin(math.pi * min(f_env[i], sr * 0.22) / sr)
        low += f * band
        high = x[i] - low - damp * band
        band += f * high
        y[i] = band
    return y


def _make_room_ir(sr: int, decay_s: float = 0.42, brightness: float = 0.55,
                  stereo: bool = True, seed: int = 7) -> np.ndarray:
    """Small cozy wooden-bedroom impulse response."""
    rng = np.random.default_rng(seed)
    n = max(128, int(decay_s * sr))
    t = np.arange(n) / sr
    env = np.exp(-t / (decay_s * 0.24)) * (1.0 - np.exp(-t / 0.0045))
    channels = 2 if stereo else 1
    ir_list = []
    for ch in range(channels):
        noise = rng.standard_normal(n) * env
        # Cozy early reflections (wooden walls, desk surface, bookshelf)
        for d_ms, g in ((7.2 + ch * 1.4, 0.52), (14.5 + ch * 2.1, 0.34),
                        (23.8 + ch * 1.1, 0.22), (38.0 + ch * 3.0, 0.14),
                        (56.0 + ch * 2.5, 0.08)):
            idx = int(d_ms * 0.001 * sr)
            if idx < n:
                noise[idx] += g * (1.0 if ch == 0 else -0.85)
        cutoff = 2400.0 + 5200.0 * brightness
        ir = _filter(noise, "lowpass", cutoff, sr, order=2)
        ir = _filter(ir, "highpass", 110.0, sr, order=1)
        norm = np.sqrt(np.sum(ir ** 2)) + 1e-9
        ir_list.append(ir / norm)
    return np.stack(ir_list, axis=1) if stereo else ir_list[0]


def _apply_reverb(x: np.ndarray, ir: np.ndarray, wet: float = 0.20,
                  keep_len: bool = True) -> np.ndarray:
    n_orig = len(x)
    if x.ndim == 1 and ir.ndim == 1:
        y = signal.fftconvolve(x, ir, mode="full")
        if keep_len:
            y = y[:n_orig]
        out = x * (1.0 - wet) + y[:len(x)] * wet
        return out
    xs = _ensure_stereo(x)
    irs = _ensure_stereo(ir)
    out_len = n_orig if keep_len else n_orig + len(irs) - 1
    wet_buf = np.zeros((out_len, 2), dtype=np.float64)
    for ch in range(2):
        conv = signal.fftconvolve(xs[:, ch], irs[:, ch], mode="full")
        wet_buf[:, ch] = conv[:out_len]
    dry_buf = np.zeros((out_len, 2), dtype=np.float64)
    dry_buf[:n_orig] = xs
    return dry_buf * (1.0 - wet) + wet_buf * wet


def _soft_fade(x: np.ndarray, fade_in_s: float = 0.003, fade_out_s: float = 0.015,
               sr: int = SR_SFX) -> np.ndarray:
    y = x.copy()
    n = len(y)
    fi = min(int(fade_in_s * sr), n // 4)
    fo = min(int(fade_out_s * sr), n // 2)
    if fi > 1:
        w = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, fi))
        y[:fi] *= w[:, None] if y.ndim == 2 else w
    if fo > 1:
        w = 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, fo))
        y[-fo:] *= w[:, None] if y.ndim == 2 else w
    return y


def _master_sfx(x: np.ndarray, peak_db: float = -2.2, sr: int = SR_SFX,
                max_len_s: float = 1.19, warmth_lp: float = 13500.0) -> np.ndarray:
    y = np.asarray(x, dtype=np.float64)
    y = y - np.mean(y, axis=0, keepdims=True)  # remove DC
    y = _filter(y, "highpass", 42.0, sr, order=2)
    if warmth_lp < sr * 0.45:
        y = _filter(y, "lowpass", warmth_lp, sr, order=2)
    max_n = int(round(max_len_s * sr))
    if len(y) > max_n:
        y = y[:max_n]
    y = _soft_fade(y, fade_in_s=0.0025, fade_out_s=0.025, sr=sr)
    # Gentle warm analog tape saturation before peak normalization
    rms = float(np.sqrt(np.mean(y ** 2)))
    if rms > 1e-9:
        y = np.tanh(y / (rms * 4.5 + 1e-9)) * (rms * 4.5)
    peak = float(np.max(np.abs(y)))
    if peak > 1e-9:
        target_lin = 10.0 ** (peak_db / 20.0)
        y = y * (target_lin / peak)
    return y


def _write_wav(path: Path, data: np.ndarray, sr: int = SR_SFX) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(data, -1.0, 1.0)
    pcm = np.round(arr * 32767.0).astype("<i2")
    nch = 1 if arr.ndim == 1 else arr.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Instrument Building Blocks (used for SFX & fallback BGM)
# ---------------------------------------------------------------------------

def _music_box_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0,
                    warmth: float = 0.65) -> np.ndarray:
    """Delicate metallic-wooden music box tine with subtle sympathetic partials."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    # Slight wooden box pluck onset + metallic tine overtones
    env_main = (1.0 - np.exp(-t / 0.0028)) * np.exp(-t / (0.55 + 0.35 * (440.0 / max(freq, 120.0))))
    y = np.sin(2 * math.pi * freq * t) * env_main
    # Authentic music-box tine shimmer (tiny detuned second tine & weak 2nd/3rd/5th)
    y += 0.24 * np.sin(2 * math.pi * (freq * 2.002) * t + 0.3) * np.exp(-t / 0.22) * (1.0 - np.exp(-t / 0.002))
    y += 0.14 * (1.1 - warmth * 0.5) * np.sin(2 * math.pi * (freq * 3.01) * t + 0.9) * np.exp(-t / 0.11)
    y += 0.08 * (1.1 - warmth * 0.6) * np.sin(2 * math.pi * (freq * 5.95) * t) * np.exp(-t / 0.045)
    # Subtle woody tine click at pluck moment
    click = np.sin(2 * math.pi * 1650.0 * t) * np.exp(-t / 0.0025) * 0.06
    return (y + click) * vel


def _felt_piano_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0,
                     rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """Warm close-miked felt piano note (soft hammer thump + warm harmonics)."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    decay = 1.15 * ((261.63 / max(freq, 65.0)) ** 0.38)
    atk = 1.0 - np.exp(-t / 0.014)
    y = np.zeros(n, dtype=np.float64)
    amps = [1.0, 0.42, 0.19, 0.08, 0.035]
    for k, a in enumerate(amps, start=1):
        # Subtle piano string inharmonicity
        fk = freq * k * math.sqrt(1.0 + 0.00028 * k * k)
        if fk > sr * 0.42:
            break
        detune = 1.0 + (0.0012 if k % 2 == 0 else -0.0008)
        d = decay / (1.0 + 0.65 * (k - 1))
        y += a * (0.6 * np.sin(2 * math.pi * fk * t) + 0.4 * np.sin(2 * math.pi * fk * detune * t)) * np.exp(-t / d) * atk
    # Soft felt hammer thump
    if rng is not None:
        th = _filter(rng.standard_normal(n) * np.exp(-t / 0.018), "bandpass", (120.0, 680.0), sr, order=2)
        y += th * 0.22
    y = _filter(y, "lowpass", min(sr * 0.4, 950.0 + freq * 2.8), sr, order=2)
    return y * vel


def _glockenspiel_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0) -> np.ndarray:
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    atk = 1.0 - np.exp(-t / 0.0018)
    y = np.sin(2 * math.pi * freq * t) * np.exp(-t / 0.68) * atk
    y += 0.22 * np.sin(2 * math.pi * freq * 2.756 * t) * np.exp(-t / 0.14) * atk
    y += 0.08 * np.sin(2 * math.pi * freq * 5.404 * t) * np.exp(-t / 0.06) * atk
    return y * vel


def _marimba_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0,
                  vib_hz: float = 0.0, vib_depth: float = 0.0) -> np.ndarray:
    """Warm rosewood marimba/xylophone bar with tuned 4th harmonic."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    if vib_hz > 0.0 and vib_depth > 0.0:
        phase = 2 * math.pi * freq * t + (vib_depth * freq / vib_hz) * (1.0 - np.cos(2 * math.pi * vib_hz * t))
        phase4 = 2 * math.pi * (freq * 3.98) * t + (vib_depth * freq * 3.98 / vib_hz) * (1.0 - np.cos(2 * math.pi * vib_hz * t))
    else:
        phase = 2 * math.pi * freq * t
        phase4 = 2 * math.pi * (freq * 3.98) * t
    atk = 1.0 - np.exp(-t / 0.0032)
    tau = max(0.065, 0.24 * (320.0 / max(freq, 100.0)) ** 0.38)
    y = np.sin(phase) * np.exp(-t / tau) * atk
    y += 0.28 * np.sin(phase4) * np.exp(-t / (tau * 0.22)) * atk
    y += 0.08 * np.sin(2 * math.pi * (freq * 9.2) * t) * np.exp(-t / 0.012)
    return y * vel


def _harp_pluck(freq: float, dur_s: float, sr: int, vel: float = 1.0,
                rng: Optional[np.random.Generator] = None, damping: float = 0.9965) -> np.ndarray:
    """Warm Karplus-Strong acoustic harp/nylon string pluck."""
    if rng is None:
        rng = np.random.default_rng(11)
    n = int(dur_s * sr)
    delay = max(2, int(round(sr / max(freq, 40.0))))
    burst = rng.standard_normal(delay)
    burst = _filter(burst, "lowpass", min(sr * 0.4, 2600.0 + freq * 1.4), sr, order=2)
    burst -= np.mean(burst)
    out = np.zeros(n, dtype=np.float64)
    buf = burst.copy()
    idx = 0
    prev = 0.0
    for i in range(n):
        cur = buf[idx]
        out[i] = cur
        nxt = damping * 0.5 * (cur + prev)
        buf[idx] = nxt
        prev = cur
        idx = (idx + 1) % delay
    out = _filter(out, "lowpass", min(sr * 0.4, 4200.0), sr, order=1)
    out *= (1.0 - np.exp(-np.arange(n) / (0.0025 * sr)))
    return out * vel


def _warm_pad_chord(freqs: List[float], dur_s: float, sr: int, attack_s: float = 0.45,
                    release_s: float = 0.75) -> np.ndarray:
    """Soft chamber-string ensemble chord with subtle bow vibrato."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    env = np.ones(n, dtype=np.float64)
    na = min(int(attack_s * sr), n // 2)
    nr = min(int(release_s * sr), n // 2)
    if na > 1:
        env[:na] = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, na))
    if nr > 1:
        env[-nr:] *= 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, nr))
    stereo = np.zeros((n, 2), dtype=np.float64)
    for i, f in enumerate(freqs):
        pan = -0.55 + (1.10 * i / max(1, len(freqs) - 1)) if len(freqs) > 1 else 0.0
        vib = 0.0028 * np.sin(2 * math.pi * (4.6 + 0.35 * i) * t + i)
        phase = 2 * math.pi * f * (t + np.cumsum(vib) / sr)
        voice = (0.68 * np.sin(phase)
                 + 0.22 * np.sin(2 * phase + 0.4)
                 + 0.09 * np.sin(3 * phase + 1.1))
        stereo += _pan(voice, pan)
    stereo /= max(1.0, len(freqs) * 0.65)
    stereo = _filter(stereo, "lowpass", 1850.0, sr, order=2)
    return stereo * env[:, None]


def _pizz_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0,
               rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """Warm plucked string pizzicato (violin/cello)."""
    return _harp_pluck(freq, dur_s, sr, vel=vel, rng=rng, damping=0.986)


def _woodwind_tone(freq: float, dur_s: float, sr: int, vel: float = 1.0,
                   rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """Playful rounded bassoon/clarinet staccato tone."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    atk = 1.0 - np.exp(-t / 0.014)
    rel = np.exp(-t / max(0.06, dur_s * 0.42))
    y = (0.72 * np.sin(2 * math.pi * freq * t)
         + 0.24 * np.sin(2 * math.pi * 2 * freq * t + 0.2)
         + 0.16 * np.sin(2 * math.pi * 3 * freq * t + 0.7)
         + 0.05 * np.sin(2 * math.pi * 4 * freq * t))
    if rng is not None:
        breath = _filter(rng.standard_normal(n), "bandpass", (freq * 1.4, min(sr * 0.4, freq * 3.8)), sr, order=2)
        y += breath * 0.06
    return _filter(y, "lowpass", min(sr * 0.4, freq * 4.5 + 320.0), sr, order=2) * atk * rel * vel


# ---------------------------------------------------------------------------
# 19 Tactile Craft Foley & Gameplay SFX
# ---------------------------------------------------------------------------

def build_sfx_all(sfx_dir: Path) -> List[Path]:
    sfx_dir.mkdir(parents=True, exist_ok=True)
    ir_mono = _make_room_ir(SR_SFX, decay_s=0.30, brightness=0.52, stereo=False, seed=101)
    ir_stereo = _make_room_ir(SR_SFX, decay_s=0.45, brightness=0.62, stereo=True, seed=202)
    ir_hall = _make_room_ir(SR_SFX, decay_s=0.62, brightness=0.72, stereo=True, seed=303)
    written: List[Path] = []

    def save(name: str, arr: np.ndarray, peak_db: float = -2.2, max_len_s: float = 1.19,
             warmth_lp: float = 13500.0) -> None:
        p = sfx_dir / name
        mastered = _master_sfx(arr, peak_db=peak_db, max_len_s=max_len_s, warmth_lp=warmth_lp)
        _write_wav(p, mastered, SR_SFX)
        written.append(p)

    # 1. sfx_jump.wav (~0.24s, mono): soft paper-hop whoosh + light wooden tap
    rng = np.random.default_rng(1)
    dur = 0.24
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    whoosh_src = _pink_noise(n, rng)
    whoosh = _swept_bandpass(whoosh_src, 360.0, 1550.0, q=1.8, sr=SR_SFX, f_mid=980.0)
    whoosh *= np.sin(np.clip(t / 0.20, 0, 1) * math.pi) ** 1.3
    # Light hollow wooden tap at takeoff
    tap = (np.sin(2 * math.pi * 210.0 * t) * np.exp(-t / 0.022)
           + 0.45 * np.sin(2 * math.pi * 430.0 * t) * np.exp(-t / 0.014)
           + 0.20 * np.sin(2 * math.pi * 820.0 * t) * np.exp(-t / 0.008))
    # Subtle soft playful upward hop tone
    f_hop = 215.0 * (2.0 ** (1.1 * (t / dur) ** 0.7))
    hop = np.sin(2 * math.pi * np.cumsum(f_hop) / SR_SFX) * np.exp(-t / 0.075) * (1.0 - np.exp(-t / 0.008))
    x = 0.55 * whoosh + 0.42 * tap + 0.22 * hop
    save("sfx_jump.wav", _apply_reverb(x, ir_mono, wet=0.14), peak_db=-3.0)

    # 2. sfx_land.wav (~0.22s, mono): gentle cardboard thump
    rng = np.random.default_rng(2)
    dur = 0.22
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    f_thump = 72.0 + 75.0 * np.exp(-t / 0.018)
    thump = np.sin(2 * math.pi * np.cumsum(f_thump) / SR_SFX) * np.exp(-t / 0.048) * (1.0 - np.exp(-t / 0.002))
    box_res = 0.42 * np.sin(2 * math.pi * 235.0 * t) * np.exp(-t / 0.032)
    pap = _filter(_pink_noise(n, rng), "bandpass", (380.0, 2100.0), SR_SFX, order=2)
    pap *= np.exp(-t / 0.022) * (1.0 - np.exp(-t / 0.0015))
    x = 0.65 * thump + 0.35 * box_res + 0.40 * pap
    save("sfx_land.wav", _apply_reverb(x, ir_mono, wet=0.16), peak_db=-2.8, warmth_lp=6500.0)

    # 3. sfx_attack.wav (~0.26s, mono): crisp watercolor brush swish + soft pop
    rng = np.random.default_rng(3)
    dur = 0.26
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    swish = _swept_bandpass(rng.standard_normal(n), 820.0, 1250.0, q=1.5, sr=SR_SFX, f_mid=3600.0)
    swish *= np.sin(np.clip(t / 0.21, 0, 1) * math.pi) ** 1.4
    # Bristle wet flick droplets
    drop_t = np.maximum(0.0, t - 0.045)
    f_drop = 460.0 + 420.0 * np.clip(drop_t / 0.06, 0, 1)
    pop = np.sin(2 * math.pi * np.cumsum(f_drop) / SR_SFX) * np.exp(-drop_t / 0.025) * (t >= 0.045)
    pop += 0.28 * np.sin(2 * math.pi * 1240.0 * drop_t) * np.exp(-drop_t / 0.015) * (t >= 0.045)
    x = 0.72 * swish + 0.30 * pop
    save("sfx_attack.wav", _apply_reverb(x, ir_mono, wet=0.18), peak_db=-2.5)

    # 4. sfx_lamp_on.wav (~0.98s, stereo): vintage desk-switch click + warm glowing major chord chime!
    rng = np.random.default_rng(4)
    dur = 0.98
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    # Mechanical spring switch double-click (0ms & 26ms)
    for dt_ms, pitch, g in ((0.0, 2100.0, 0.55), (24.0, 620.0, 0.75), (26.0, 3200.0, 0.52)):
        ln = int(0.045 * SR_SFX)
        tt = np.arange(ln) / SR_SFX
        clk = np.sin(2 * math.pi * pitch * tt) * np.exp(-tt / 0.0045)
        clk += 0.5 * _filter(rng.standard_normal(ln), "bandpass", (900.0, 5200.0), SR_SFX, order=2) * np.exp(-tt / 0.006)
        _mix_at(buf, _pan(clk, 0.0), dt_ms * 0.001, SR_SFX, gain=g)
    # Warm glowing Fmaj9 music-box + felt warmth bloom
    chord = [("F4", -0.35, 0.032, 0.42), ("A4", -0.15, 0.050, 0.38),
             ("C5", 0.08, 0.068, 0.40), ("E5", 0.25, 0.086, 0.32),
             ("G5", 0.42, 0.104, 0.26), ("C6", 0.18, 0.125, 0.20)]
    for note, pan, onset, vel in chord:
        tone = _music_box_tone(_note_hz(note), 0.85, SR_SFX, vel=vel, warmth=0.72)
        _mix_at(buf, _pan(tone, pan), onset, SR_SFX)
    glow = _warm_pad_chord([_note_hz("F3"), _note_hz("C4"), _note_hz("A4")], 0.82, SR_SFX, attack_s=0.09, release_s=0.45)
    _mix_at(buf, glow, 0.04, SR_SFX, gain=0.22)
    save("sfx_lamp_on.wav", _apply_reverb(buf, ir_hall, wet=0.28), peak_db=-2.0)

    # 5. sfx_lamp_off.wav (~0.58s, stereo): soft click + airy puff + gentle descending sigh
    rng = np.random.default_rng(5)
    dur = 0.58
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    # Gentle toggle click
    ln = int(0.035 * SR_SFX)
    tt = np.arange(ln) / SR_SFX
    clk = (np.sin(2 * math.pi * 490.0 * tt) * np.exp(-tt / 0.006)
           + 0.4 * _filter(rng.standard_normal(ln), "bandpass", (700.0, 2900.0), SR_SFX, order=2) * np.exp(-tt / 0.004))
    _mix_at(buf, _pan(clk, 0.0), 0.0, SR_SFX, gain=0.55)
    # Warm puff cooling downward
    n_puff = int(0.32 * SR_SFX)
    tp = np.arange(n_puff) / SR_SFX
    puff = _swept_bandpass(_pink_noise(n_puff, rng), 1350.0, 270.0, q=1.1, sr=SR_SFX)
    puff *= np.sin(np.clip(tp / 0.30, 0, 1) * math.pi) ** 1.2 * np.exp(-tp / 0.16)
    _mix_at(buf, _pan(puff, 0.0), 0.018, SR_SFX, gain=0.58)
    # Tender descending music-box sigh C5 -> G4 -> F4
    for note, pan, onset, vel in [("C5", 0.18, 0.04, 0.34), ("G4", -0.05, 0.14, 0.30), ("F4", -0.22, 0.25, 0.26)]:
        _mix_at(buf, _pan(_music_box_tone(_note_hz(note), 0.32, SR_SFX, vel=vel, warmth=0.85), pan), onset, SR_SFX)
    save("sfx_lamp_off.wav", _apply_reverb(buf, ir_stereo, wet=0.25), peak_db=-3.0, warmth_lp=8500.0)

    # 6. sfx_flap_fold.wav (~0.36s, mono): corrugated cardboard crease & soft slap
    rng = np.random.default_rng(6)
    dur = 0.36
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    # Corrugated flute micro-crackle envelope (rhythmic crease teeth)
    crease_env = np.sin(np.clip(t / 0.22, 0, 1) * math.pi) ** 1.1
    flutes = 0.45 + 0.55 * np.maximum(0.0, np.sin(2 * math.pi * 42.0 * t + 0.4 * rng.standard_normal(1)[0]))
    crease = _swept_bandpass(rng.standard_normal(n), 680.0, 2250.0, q=1.35, sr=SR_SFX, f_mid=1750.0)
    crease *= crease_env * flutes
    # Crisp cardboard slap at t = 0.20s
    ts = np.maximum(0.0, t - 0.19)
    mask = (t >= 0.19).astype(np.float64)
    slap_body = (np.sin(2 * math.pi * 168.0 * ts) * np.exp(-ts / 0.028)
                 + 0.45 * np.sin(2 * math.pi * 365.0 * ts) * np.exp(-ts / 0.017)) * mask
    slap_pap = _filter(_pink_noise(n, rng), "bandpass", (520.0, 3200.0), SR_SFX, order=2) * np.exp(-ts / 0.016) * mask
    x = 0.62 * crease + 0.55 * slap_body + 0.45 * slap_pap
    save("sfx_flap_fold.wav", _apply_reverb(x, ir_mono, wet=0.18), peak_db=-2.2, warmth_lp=9000.0)

    # 7. sfx_sticker_pop.wav (~0.52s, stereo): cheerful vinyl peel + stamp pop + sparkle chime
    rng = np.random.default_rng(7)
    dur = 0.52
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    # Vinyl peel zip
    np_len = int(0.11 * SR_SFX)
    peel = _swept_bandpass(rng.standard_normal(np_len), 1900.0, 5600.0, q=2.4, sr=SR_SFX)
    tp = np.arange(np_len) / SR_SFX
    peel *= np.sin(np.clip(tp / 0.105, 0, 1) * math.pi)
    _mix_at(buf, _pan(peel, -0.18), 0.0, SR_SFX, gain=0.40)
    # Cheerful rounded suction pop at 0.095s
    nl = int(0.13 * SR_SFX)
    tl = np.arange(nl) / SR_SFX
    f_pop = 190.0 * (2.0 ** (1.75 * np.clip(tl / 0.065, 0, 1) ** 0.55))
    pop = np.sin(2 * math.pi * np.cumsum(f_pop) / SR_SFX) * np.exp(-tl / 0.036) * (1.0 - np.exp(-tl / 0.002))
    _mix_at(buf, _pan(pop, 0.0), 0.092, SR_SFX, gain=0.72)
    # Bright vinyl sparkle chime
    for note, pan, onset, vel in [("C6", -0.32, 0.12, 0.34), ("G6", 0.30, 0.165, 0.28), ("E6", 0.05, 0.205, 0.30)]:
        _mix_at(buf, _pan(_glockenspiel_tone(_note_hz(note), 0.32, SR_SFX, vel=vel), pan), onset, SR_SFX)
    save("sfx_sticker_pop.wav", _apply_reverb(buf, ir_stereo, wet=0.22), peak_db=-2.2)

    # 8. sfx_bounce.wav (~0.58s, stereo): joyful springy boing + twinkling star overtone
    dur = 0.58
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    nb = int(0.42 * SR_SFX)
    tb = np.arange(nb) / SR_SFX
    # Elastic spring pitch bounce with damped oscillation
    f_boing = 340.0 + 185.0 * np.exp(-tb / 0.15) * np.sin(2 * math.pi * 13.5 * tb - 0.6)
    f_boing += 140.0 * (1.0 - np.exp(-tb / 0.04))
    phase = 2 * math.pi * np.cumsum(f_boing) / SR_SFX
    boing = (np.sin(phase) + 0.32 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase))
    boing *= np.exp(-tb / 0.14) * (1.0 - np.exp(-tb / 0.003))
    _mix_at(buf, _pan(boing, 0.0), 0.0, SR_SFX, gain=0.68)
    for note, pan, onset, vel in [("A5", -0.35, 0.04, 0.24), ("E6", 0.28, 0.10, 0.26), ("A6", 0.05, 0.16, 0.22)]:
        _mix_at(buf, _pan(_glockenspiel_tone(_note_hz(note), 0.42, SR_SFX, vel=vel), pan), onset, SR_SFX)
    save("sfx_bounce.wav", _apply_reverb(buf, ir_stereo, wet=0.24), peak_db=-2.0)

    # 9. sfx_pinta_trail.wav (~0.48s, stereo): wet watercolor brush stroke shimmer
    rng = np.random.default_rng(9)
    dur = 0.48
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    # Stereo silky dual brush texture
    l_src = _swept_bandpass(_pink_noise(n, rng), 950.0, 1550.0, q=1.8, sr=SR_SFX, f_mid=2900.0)
    r_src = _swept_bandpass(_pink_noise(n, rng), 1150.0, 1380.0, q=1.8, sr=SR_SFX, f_mid=2650.0)
    env = np.sin(np.clip(t / 0.42, 0, 1) * math.pi) ** 1.15
    ripple = 0.78 + 0.22 * np.sin(2 * math.pi * 16.0 * t)
    buf[:, 0] += l_src * env * ripple * 0.62
    buf[:, 1] += r_src * env * ripple * 0.62
    # Delicate watery harmonic shimmer bells
    for note, pan, onset, vel in [("F5", -0.45, 0.05, 0.16), ("A5", -0.10, 0.11, 0.17),
                                  ("C6", 0.22, 0.18, 0.18), ("D6", 0.46, 0.24, 0.15)]:
        _mix_at(buf, _pan(_music_box_tone(_note_hz(note), 0.24, SR_SFX, vel=vel, warmth=0.6), pan), onset, SR_SFX)
    save("sfx_pinta_trail.wav", _apply_reverb(buf, ir_stereo, wet=0.28), peak_db=-3.2)

    # 10. sfx_clip_tether.wav (~0.38s, mono): bright metallic paperclip twang + zip
    rng = np.random.default_rng(10)
    dur = 0.38
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    # Stiff wire modal twang with subtle elastic pitch bend
    f_wire = 525.0 + 115.0 * np.exp(-t / 0.038) * np.sin(2 * math.pi * 24.0 * t)
    ph = 2 * math.pi * np.cumsum(f_wire) / SR_SFX
    twang = (np.sin(ph) * np.exp(-t / 0.14)
             + 0.38 * np.sin(ph * 2.756) * np.exp(-t / 0.075)
             + 0.22 * np.sin(ph * 5.404) * np.exp(-t / 0.032))
    twang *= (1.0 - np.exp(-t / 0.0012))
    # Metallic zip glide
    nz = int(0.18 * SR_SFX)
    tz = np.arange(nz) / SR_SFX
    zip_s = _swept_bandpass(rng.standard_normal(nz), 1300.0, 4400.0, q=3.2, sr=SR_SFX)
    zip_s *= np.sin(np.clip(tz / 0.17, 0, 1) * math.pi)
    x = 0.58 * twang
    _mix_at(x, zip_s, 0.02, SR_SFX, gain=0.44)
    save("sfx_clip_tether.wav", _apply_reverb(x, ir_mono, wet=0.18), peak_db=-2.5)

    # 11. sfx_borrador_roll.wav (~0.45s, mono): soft rubbery whoosh-scrub
    rng = np.random.default_rng(11)
    dur = 0.45
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    scrub_mod = 0.42 + 0.58 * np.abs(np.sin(2 * math.pi * 5.8 * t))
    env = np.sin(np.clip(t / 0.42, 0, 1) * math.pi) ** 0.85
    scrub = _swept_bandpass(_pink_noise(n, rng), 300.0, 620.0, q=1.5, sr=SR_SFX, f_mid=1080.0)
    scrub *= scrub_mod * env
    # Soft rubbery elastic roll wobble
    f_rub = 128.0 + 38.0 * np.sin(2 * math.pi * 6.5 * t)
    rub = np.sin(2 * math.pi * np.cumsum(f_rub) / SR_SFX) * env * scrub_mod * 0.25
    x = 0.72 * scrub + rub
    save("sfx_borrador_roll.wav", _apply_reverb(x, ir_mono, wet=0.15), peak_db=-2.8, warmth_lp=5800.0)

    # 12. sfx_lupa_beam.wav (~0.76s, stereo): warm glass prism shimmer
    dur = 0.76
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    env = (1.0 - np.exp(-t / 0.09)) * np.exp(-np.maximum(0.0, t - 0.16) / 0.24)
    buf = np.zeros((n, 2), dtype=np.float64)
    glass_notes = [("C5", -0.45, 0.26), ("G5", -0.18, 0.28), ("D6", 0.18, 0.22),
                   ("E6", 0.42, 0.20), ("B6", 0.02, 0.11)]
    for idx, (note, pan, vel) in enumerate(glass_notes):
        f = _note_hz(note)
        beat = 1.0 + 0.0024 * math.sin(idx + 1)
        g_wave = (0.62 * np.sin(2 * math.pi * f * t + idx)
                  + 0.38 * np.sin(2 * math.pi * f * beat * t + idx * 0.6))
        shimmer = 0.78 + 0.22 * np.sin(2 * math.pi * (4.2 + idx * 0.9) * t)
        buf += _pan(g_wave * shimmer * vel, pan)
    buf *= env[:, None]
    save("sfx_lupa_beam.wav", _apply_reverb(buf, ir_hall, wet=0.35), peak_db=-3.0)

    # 13. sfx_enemy_stun.wav (~0.62s, stereo): playful dizzy xylophone wobble
    dur = 0.62
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    seq = [("G5", 0.00, -0.30, 0.38), ("E5", 0.078, 0.25, 0.36),
           ("F#5", 0.155, -0.20, 0.35), ("D5", 0.235, 0.28, 0.34),
           ("E5", 0.315, -0.15, 0.31), ("C5", 0.400, 0.10, 0.29)]
    for note, onset, pan, vel in seq:
        bar = _marimba_tone(_note_hz(note), 0.24, SR_SFX, vel=vel, vib_hz=9.5, vib_depth=0.014)
        _mix_at(buf, _pan(bar, pan), onset, SR_SFX)
    save("sfx_enemy_stun.wav", _apply_reverb(buf, ir_stereo, wet=0.22), peak_db=-2.2)

    # 14. sfx_enemy_calm.wav (~1.12s, stereo): magical sparkling harp/glockenspiel arpeggio
    rng = np.random.default_rng(14)
    dur = 1.12
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    arp = [("F4", 0.00, -0.50, 0.34), ("A4", 0.055, -0.34, 0.32),
           ("C5", 0.110, -0.18, 0.34), ("F5", 0.165, 0.00, 0.36),
           ("G5", 0.225, 0.18, 0.32), ("A5", 0.285, 0.34, 0.35),
           ("C6", 0.350, 0.48, 0.34)]
    for note, onset, pan, vel in arp:
        pl = _harp_pluck(_note_hz(note), 0.72, SR_SFX, vel=vel, rng=rng, damping=0.9968)
        _mix_at(buf, _pan(pl, pan), onset, SR_SFX)
    # Crowning glockenspiel starlight
    for note, onset, pan, vel in [("E6", 0.39, -0.25, 0.22), ("F6", 0.46, 0.28, 0.26), ("A6", 0.54, 0.04, 0.20)]:
        _mix_at(buf, _pan(_glockenspiel_tone(_note_hz(note), 0.56, SR_SFX, vel=vel), pan), onset, SR_SFX)
    save("sfx_enemy_calm.wav", _apply_reverb(buf, ir_hall, wet=0.34), peak_db=-2.0)

    # 15. sfx_player_hurt.wav (~0.34s, mono): crisp paper crumple fold sound
    rng = np.random.default_rng(15)
    dur = 0.34
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    crumple = np.zeros(n, dtype=np.float64)
    # 4 crisp staggered crinkle snaps
    for onset, fc_lo, fc_hi, width, g in ((0.00, 1100, 4800, 0.032, 0.80),
                                          (0.055, 850, 3900, 0.028, 0.72),
                                          (0.115, 1300, 5200, 0.025, 0.55),
                                          (0.175, 700, 3200, 0.035, 0.45)):
        dt = np.maximum(0.0, t - onset)
        m = (t >= onset).astype(np.float64)
        burst = _filter(rng.standard_normal(n), "bandpass", (fc_lo, fc_hi), SR_SFX, order=2)
        crumple += burst * np.exp(-dt / width) * (1.0 - np.exp(-dt / 0.0018)) * m * g
    # Soft muted downward paper sigh/thud
    f_th = 165.0 - 55.0 * np.clip(t / 0.24, 0, 1)
    thud = np.sin(2 * math.pi * np.cumsum(f_th) / SR_SFX) * np.exp(-t / 0.075) * (1.0 - np.exp(-t / 0.004))
    x = 0.68 * crumple + 0.38 * thud
    save("sfx_player_hurt.wav", _apply_reverb(x, ir_mono, wet=0.14), peak_db=-2.2, warmth_lp=10000.0)

    # 16. sfx_paper_revive.wav (~0.96s, stereo): unfolding paper rustle + joyful warm chime
    rng = np.random.default_rng(16)
    dur = 0.96
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    nr = int(0.42 * SR_SFX)
    tr = np.arange(nr) / SR_SFX
    rustle_l = _swept_bandpass(_pink_noise(nr, rng), 580.0, 2900.0, q=1.35, sr=SR_SFX, f_mid=1850.0)
    rustle_r = _swept_bandpass(_pink_noise(nr, rng), 650.0, 3150.0, q=1.35, sr=SR_SFX, f_mid=2050.0)
    renv = np.sin(np.clip(tr / 0.39, 0, 1) * math.pi) ** 1.05
    buf[:nr, 0] += rustle_l * renv * 0.55
    buf[:nr, 1] += rustle_r * renv * 0.55
    # Joyful warm Cmaj9 harp/music-box unfolding bloom
    for note, onset, pan, vel in [("C4", 0.08, -0.40, 0.26), ("G4", 0.14, -0.22, 0.28),
                                  ("B4", 0.20, -0.04, 0.26), ("D5", 0.26, 0.14, 0.28),
                                  ("E5", 0.32, 0.30, 0.30), ("G5", 0.39, 0.44, 0.30)]:
        _mix_at(buf, _pan(_music_box_tone(_note_hz(note), 0.55, SR_SFX, vel=vel, warmth=0.68), pan), onset, SR_SFX)
    pad = _warm_pad_chord([_note_hz("C4"), _note_hz("E4"), _note_hz("G4")], 0.72, SR_SFX, attack_s=0.14, release_s=0.35)
    _mix_at(buf, pad, 0.16, SR_SFX, gain=0.22)
    save("sfx_paper_revive.wav", _apply_reverb(buf, ir_hall, wet=0.30), peak_db=-2.2)

    # 17. sfx_page_turn.wav (~0.42s, mono): authentic storybook page turn rustle
    rng = np.random.default_rng(17)
    dur = 0.42
    n = int(dur * SR_SFX)
    t = np.arange(n) / SR_SFX
    # Phase 1: gentle page lift (0 - 0.12s)
    lift = _filter(_pink_noise(n, rng), "bandpass", (900.0, 3400.0), SR_SFX, order=2)
    lift *= np.exp(-((t - 0.065) / 0.038) ** 2) * 0.42
    # Phase 2: airy swoop arc (0.08 - 0.30s)
    swoop = _swept_bandpass(rng.standard_normal(n), 1300.0, 1050.0, q=1.25, sr=SR_SFX, f_mid=3700.0)
    swoop *= np.exp(-((t - 0.195) / 0.068) ** 2) * 0.68
    # Phase 3: soft settling pat (0.29 - 0.38s)
    pat_t = np.maximum(0.0, t - 0.305)
    pat_m = (t >= 0.305).astype(np.float64)
    pat = (_filter(_pink_noise(n, rng), "bandpass", (280.0, 1400.0), SR_SFX, order=2) * np.exp(-pat_t / 0.022)
           + 0.35 * np.sin(2 * math.pi * 155.0 * pat_t) * np.exp(-pat_t / 0.020)) * pat_m * 0.48
    x = lift + swoop + pat
    save("sfx_page_turn.wav", _apply_reverb(x, ir_mono, wet=0.14), peak_db=-3.0, warmth_lp=9500.0)

    # 18. sfx_victory_chime.wav (~1.16s, stereo): warm nostalgic 5-note music-box victory cadence
    rng = np.random.default_rng(18)
    dur = 1.16
    buf = np.zeros((int(dur * SR_SFX), 2), dtype=np.float64)
    # Warm felt-piano fifth underpinning F3 + C4
    _mix_at(buf, _pan(_felt_piano_tone(_note_hz("F3"), 1.05, SR_SFX, vel=0.28, rng=rng), -0.25), 0.02, SR_SFX)
    _mix_at(buf, _pan(_felt_piano_tone(_note_hz("C4"), 1.02, SR_SFX, vel=0.24, rng=rng), 0.25), 0.05, SR_SFX)
    # 5-note music-box cadence: F5 - G5 - A5 - C6 - F6
    cadence = [("F5", 0.02, -0.30, 0.38), ("G5", 0.14, -0.10, 0.36),
               ("A5", 0.26, 0.12, 0.39), ("C6", 0.39, 0.28, 0.42),
               ("F6", 0.54, 0.00, 0.46)]
    for note, onset, pan, vel in cadence:
        t_left = max(0.25, dur - onset - 0.02)
        tone = _music_box_tone(_note_hz(note), t_left, SR_SFX, vel=vel, warmth=0.64)
        _mix_at(buf, _pan(tone, pan), onset, SR_SFX)
    # Soft octave glock shimmer on the final F6
    _mix_at(buf, _pan(_glockenspiel_tone(_note_hz("F6"), 0.58, SR_SFX, vel=0.18), 0.20), 0.55, SR_SFX)
    _mix_at(buf, _pan(_glockenspiel_tone(_note_hz("A5"), 0.58, SR_SFX, vel=0.16), -0.28), 0.55, SR_SFX)
    save("sfx_victory_chime.wav", _apply_reverb(buf, ir_hall, wet=0.30), peak_db=-1.8)

    # 19. sfx_dialogue_blip.wav (~0.11s, mono): soft warm wooden-marimba voice blip
    dur = 0.11
    bar = _marimba_tone(_note_hz("G4"), dur, SR_SFX, vel=0.85)
    # Tiny rounded felt mallet warmth
    t = np.arange(len(bar)) / SR_SFX
    felt = np.sin(2 * math.pi * 240.0 * t) * np.exp(-t / 0.012) * 0.12
    save("sfx_dialogue_blip.wav", _apply_reverb(bar + felt, ir_mono, wet=0.12), peak_db=-6.5, warmth_lp=5200.0)

    return written


# ---------------------------------------------------------------------------
# Polyphonic Fallback BGM Synthesizer (warm music-box, felt piano, waltz, finale)
# ---------------------------------------------------------------------------

def _make_rain_bed(dur_s: float, sr: int, level: float = 0.032, seed: int = 99) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * sr))
    l = _filter(_pink_noise(n, rng), "bandpass", (320.0, 4200.0), sr, order=2)
    r = _filter(_pink_noise(n, rng), "bandpass", (340.0, 4500.0), sr, order=2)
    # Gentle window-rain droplet shimmer modulation
    t = np.arange(n) / sr
    mod_l = 0.86 + 0.14 * np.sin(2 * math.pi * 0.22 * t)
    mod_r = 0.86 + 0.14 * np.sin(2 * math.pi * 0.27 * t + 1.3)
    bed = np.stack([l * mod_l, r * mod_r], axis=1)
    # Crossfade head/tail so the rain itself loops seamlessly
    xf = int(min(2.0 * sr, n * 0.1))
    a = np.linspace(0, math.pi / 2, xf)[:, None]
    tail = bed[-xf:].copy()
    bed[:xf] = bed[:xf] * np.sin(a) + tail * np.cos(a)
    rms = np.sqrt(np.mean(bed ** 2)) + 1e-9
    return bed * (level / rms)


def _synth_bgm_hub(sr: int = SR_BGM) -> np.ndarray:
    """Cozy felt-piano & music-box lullaby in F major, 76 BPM, 16 bars (~50.5s)."""
    rng = np.random.default_rng(1001)
    bpm = 76.0
    beat = 60.0 / bpm
    bars = 16
    bar_s = 4.0 * beat
    dur_s = bars * bar_s
    tail_s = 3.5
    buf = np.zeros((int(round((dur_s + tail_s) * sr)), 2), dtype=np.float64)

    chords = [
        ("F3", ["F3", "A3", "C4", "E4"]), ("C3", ["E3", "G3", "C4", "D4"]),
        ("D3", ["D3", "F3", "A3", "C4"]), ("Bb2", ["D3", "F3", "Bb3", "C4"]),
        ("F3", ["F3", "A3", "C4", "G4"]), ("A2", ["E3", "A3", "C4", "G4"]),
        ("Bb2", ["D3", "F3", "A3", "C4"]), ("C3", ["E3", "G3", "Bb3", "D4"]),
    ] * 2
    melody = [
        [(0, "A5", 1.5), (1.5, "G5", 0.5), (2.0, "F5", 2.0)],
        [(0, "G5", 1.5), (1.5, "E5", 0.5), (2.0, "C5", 2.0)],
        [(0, "F5", 1.0), (1.0, "A5", 1.0), (2.0, "G5", 1.0), (3.0, "F5", 1.0)],
        [(0, "D5", 2.0), (2.0, "C5", 2.0)],
        [(0, "A5", 1.0), (1.0, "C6", 1.0), (2.0, "Bb5", 1.0), (3.0, "A5", 1.0)],
        [(0, "G5", 1.5), (1.5, "E5", 0.5), (2.0, "A5", 2.0)],
        [(0, "F5", 1.0), (1.0, "G5", 1.0), (2.0, "A5", 1.0), (3.0, "D5", 1.0)],
        [(0, "E5", 1.5), (1.5, "G5", 0.5), (2.0, "C5", 2.0)],
    ]
    melody = melody + [
        [(0, "C6", 1.5), (1.5, "A5", 0.5), (2.0, "F5", 1.0), (3.0, "G5", 1.0)],
        [(0, "G5", 2.0), (2.0, "D5", 1.0), (3.0, "E5", 1.0)],
        [(0, "F5", 1.0), (1.0, "A5", 1.0), (2.0, "D6", 1.0), (3.0, "C6", 1.0)],
        [(0, "Bb5", 2.0), (2.0, "A5", 1.0), (3.0, "F5", 1.0)],
        [(0, "A5", 1.5), (1.5, "G5", 0.5), (2.0, "F5", 1.0), (3.0, "C5", 1.0)],
        [(0, "E5", 1.5), (1.5, "G5", 0.5), (2.0, "A5", 1.0), (3.0, "G5", 1.0)],
        [(0, "F5", 1.0), (1.0, "D5", 1.0), (2.0, "A5", 1.0), (3.0, "G5", 1.0)],
        [(0, "E5", 2.0), (2.0, "C5", 2.0)],
    ]

    for b in range(bars):
        t0 = b * bar_s
        bass, arp = chords[b]
        # Warm felt piano bass + gentle rolled voicing
        _mix_at(buf, _pan(_felt_piano_tone(_note_hz(bass), bar_s * 1.15, sr, vel=0.34, rng=rng), -0.32), t0, sr)
        for idx, nname in enumerate(arp):
            _mix_at(buf, _pan(_felt_piano_tone(_note_hz(nname), beat * 2.1, sr, vel=0.16, rng=rng), -0.2 + 0.14 * idx),
                    t0 + idx * (beat * 0.5) + 0.015, sr)
            _mix_at(buf, _pan(_harp_pluck(_note_hz(nname) * 2.0, beat * 1.8, sr, vel=0.075, rng=rng, damping=0.9965),
                              0.28 - 0.16 * idx), t0 + (idx + 4) * (beat * 0.5), sr)
        # Music-box lullaby melody
        for offset, nname, d_beats in melody[b]:
            _mix_at(buf, _pan(_music_box_tone(_note_hz(nname), d_beats * beat + 0.85, sr, vel=0.22, warmth=0.68),
                              0.15 * math.sin(b + offset)), t0 + offset * beat, sr)

    ir = _make_room_ir(sr, decay_s=0.85, brightness=0.58, stereo=True, seed=401)
    buf = _apply_reverb(buf, ir, wet=0.30, keep_len=True)
    # Fold tail cleanly back onto head for exact loop wrap
    n_loop = int(round(dur_s * sr))
    buf[:len(buf) - n_loop] += buf[n_loop:]
    loop = buf[:n_loop]
    loop += _make_rain_bed(dur_s, sr, level=0.024, seed=901)[:n_loop]
    return loop


def _synth_bgm_explore(sr: int = SR_BGM) -> np.ndarray:
    """Playful pizzicato/marimba/celesta adventure loop in G major, 108 BPM, 16 bars (~35.6s).
    Features an A section (curious tiptoe) and B section (sunny storybook bridge),
    gentle 8th-note swing feel, warm upright bass, flute/celesta counter-melody, and
    soft wooden percussion."""
    rng = np.random.default_rng(1002)
    bpm = 108.0
    beat = 60.0 / bpm
    bars = 16
    bar_s = 4.0 * beat
    dur_s = bars * bar_s
    tail_s = 3.0
    buf = np.zeros((int(round((dur_s + tail_s) * sr)), 2), dtype=np.float64)

    def swing_t(off: float) -> float:
        # Subtle warm human swing on off-beat eighth notes
        frac = off - math.floor(off)
        sw = 0.055 if abs(frac - 0.5) < 0.08 else 0.0
        jitter = float(rng.uniform(-0.008, 0.008))
        return max(0.0, (off + sw) * beat + jitter)

    chords = [
        # A section: playful tiptoe around the desk
        ("G2", ["G3", "B3", "D4", "F#4"]), ("D2", ["F#3", "A3", "D4", "E4"]),
        ("E2", ["G3", "B3", "D4", "F#4"]), ("C3", ["G3", "B3", "C4", "E4"]),
        ("A2", ["G3", "C4", "E4"]),        ("D3", ["F#3", "A3", "C4", "E4"]),
        ("G2", ["G3", "B3", "D4"]),        ("D3", ["F#3", "A3", "C4"]),
        # B section: sunny discovery over the cardboard bridges
        ("C3", ["E3", "G3", "B3", "D4"]),  ("B2", ["D3", "F#3", "A3", "D4"]),
        ("A2", ["E3", "G3", "C4", "E4"]),  ("G2", ["D3", "G3", "B3", "F#4"]),
        ("C3", ["E3", "G3", "B3", "E4"]),  ("G2", ["D3", "G3", "B3", "D4"]),
        ("A2", ["E3", "G3", "C4"]),        ("D3", ["F#3", "A3", "C4", "E4"]),
    ]
    marimba_riffs = [
        # A section
        [(0, "B4", 0.9), (0.5, "D5", 0.7), (1, "G5", 1.0), (2, "F#5", 0.8), (2.5, "D5", 0.7), (3, "B4", 0.9)],
        [(0, "A4", 0.85), (0.5, "D5", 0.75), (1, "F#5", 1.0), (2, "E5", 0.85), (3, "D5", 0.7)],
        [(0, "G4", 0.9), (0.5, "B4", 0.7), (1, "E5", 1.0), (2, "D5", 0.85), (2.5, "B4", 0.65), (3, "G4", 0.8)],
        [(0, "E4", 0.85), (0.5, "G4", 0.75), (1, "C5", 0.95), (2, "D5", 0.85), (3, "E5", 0.9)],
        [(0, "C5", 0.9), (0.5, "A4", 0.7), (1, "E5", 1.0), (2, "D5", 0.8), (3, "C5", 0.75)],
        [(0, "D5", 0.85), (0.5, "C5", 0.65), (1, "A4", 0.9), (2, "F#4", 0.75), (3, "A4", 0.85)],
        [(0, "B4", 0.9), (0.5, "D5", 0.7), (1, "G5", 1.05), (2, "A5", 0.9), (3, "G5", 0.8)],
        [(0, "F#5", 0.9), (1, "E5", 0.8), (2, "D5", 0.75), (3, "C5", 0.7)],
        # B section
        [(0, "E5", 1.0), (1, "G5", 0.85), (1.5, "A5", 0.7), (2, "B5", 1.0), (3, "G5", 0.8)],
        [(0, "F#5", 0.95), (1, "D5", 0.8), (2, "A5", 0.95), (3, "F#5", 0.75)],
        [(0, "E5", 0.9), (0.5, "C5", 0.7), (1, "G5", 1.0), (2, "E5", 0.8), (3, "D5", 0.75)],
        [(0, "B4", 0.95), (1, "D5", 0.8), (2, "G5", 0.95), (3, "F#5", 0.8)],
        [(0, "E5", 0.9), (1, "G5", 0.85), (2, "C6", 1.0), (3, "B5", 0.8)],
        [(0, "A5", 0.9), (0.5, "G5", 0.7), (1, "D5", 0.9), (2, "G5", 0.85), (3, "B4", 0.75)],
        [(0, "C5", 0.95), (1, "E5", 0.85), (2, "A5", 0.9), (3, "G5", 0.75)],
        [(0, "F#5", 0.95), (1, "D5", 0.8), (2, "C5", 0.75), (3, "A4", 0.8)],
    ]
    for b in range(bars):
        t0 = b * bar_s
        bass, vo = chords[b]
        in_b = b >= 8
        # Warm upright-bass plucked fundamental + gentle woody octave
        bf = _note_hz(bass)
        _mix_at(buf, _pan(_felt_piano_tone(bf, beat * 1.6, sr, vel=0.22, rng=rng), -0.15), t0, sr)
        _mix_at(buf, _pan(_pizz_tone(bf * 2.0, beat * 1.1, sr, vel=0.30, rng=rng), -0.18), t0, sr)
        fifth_f = bf * 2.0 * 1.498
        _mix_at(buf, _pan(_pizz_tone(fifth_f, beat * 0.9, sr, vel=0.22, rng=rng), -0.12), t0 + swing_t(2.0), sr)
        # Soft felt-piano warm chord pad in B section for lush contrast
        if in_b:
            _mix_at(buf, _warm_pad_chord([_note_hz(n) for n in vo[:3]], bar_s * 1.08, sr, attack_s=0.35, release_s=0.55),
                    t0, sr, gain=0.11)
        # Syncopated light harp/pizzicato accompaniment (varied dynamics!)
        for off, dv in ((1.0, 0.11), (2.5, 0.085), (3.0, 0.105)):
            for idx, nname in enumerate(vo):
                _mix_at(buf, _pan(_harp_pluck(_note_hz(nname), beat * 0.95, sr, vel=dv * (0.85 + 0.15 * (idx % 2)),
                                              rng=rng, damping=0.992), -0.45 + 0.28 * idx),
                        t0 + swing_t(off) + idx * 0.016, sr)
        # Humanized wooden marimba melody
        for off, nname, vel_mul in marimba_riffs[b]:
            t_note = t0 + swing_t(off)
            pan = 0.24 if not in_b else 0.18 * math.sin(b + off)
            _mix_at(buf, _pan(_marimba_tone(_note_hz(nname), beat * 0.92, sr, vel=0.21 * vel_mul), pan), t_note, sr)
            # Soft music-box / celesta double on key melody beats
            if off in (0, 2) or (in_b and off == 1):
                _mix_at(buf, _pan(_music_box_tone(_note_hz(nname) * (2.0 if not in_b else 1.0),
                                                  beat * 1.35, sr, vel=0.075 if not in_b else 0.12, warmth=0.68),
                                  -0.32), t_note, sr)
        # Gentle toy-woodblock / brushed shaker groove
        for e in range(8):
            off = e * 0.5
            sl = int(0.052 * sr)
            sh = _filter(rng.standard_normal(sl), "bandpass", (3400.0, 7800.0), sr, order=2)
            sh *= np.exp(-np.arange(sl) / (0.014 * sr)) * (0.026 if e % 2 == 0 else 0.014)
            _mix_at(buf, _pan(sh, 0.32 if e % 2 == 0 else -0.32), t0 + swing_t(off), sr)
        if b % 2 == 1:
            # Tiny playful woodblock pickup on beat 3.5
            _mix_at(buf, _pan(_marimba_tone(_note_hz("D6"), 0.09, sr, vel=0.06), 0.38), t0 + swing_t(3.5), sr)

    ir = _make_room_ir(sr, decay_s=0.68, brightness=0.64, stereo=True, seed=402)
    buf = _apply_reverb(buf, ir, wet=0.28, keep_len=True)
    n_loop = int(round(dur_s * sr))
    buf[:len(buf) - n_loop] += buf[n_loop:]
    return buf[:n_loop]


def _synth_bgm_boss(sr: int = SR_BGM) -> np.ndarray:
    """Whimsical theatrical mischievous boss waltz (3/4), D minor, 144 BPM, 24 bars (~30s).
    Rich bassoon/muted-horn oom-pah-pah, theatrical clarinet counter-melody, quirky
    xylophone runs, playful timpani rolls, tambourine, and dynamic A/B/C phrasing."""
    rng = np.random.default_rng(1003)
    bpm = 144.0
    beat = 60.0 / bpm
    bars = 24
    bar_s = 3.0 * beat
    dur_s = bars * bar_s
    tail_s = 2.8
    buf = np.zeros((int(round((dur_s + tail_s) * sr)), 2), dtype=np.float64)

    def _timpani(freq: float, dur: float, vel: float = 0.35) -> np.ndarray:
        n = int(dur * sr)
        tt = np.arange(n) / sr
        f_env = freq * (1.0 + 0.09 * np.exp(-tt / 0.032))
        y = np.sin(2 * math.pi * np.cumsum(f_env) / sr) * np.exp(-tt / 0.19) * (1.0 - np.exp(-tt / 0.004))
        y += 0.25 * np.sin(2 * math.pi * freq * 1.50 * tt) * np.exp(-tt / 0.09)
        return y * vel

    prog = [
        # A (8 bars): sneaky introduction waltz
        ("D2", ["D3", "F3", "A3"]),  ("D2", ["D3", "F3", "A3"]),
        ("Bb1", ["D3", "F3", "Bb3"]), ("A1", ["C#3", "E3", "A3"]),
        ("G2", ["Bb3", "D4", "G4"]), ("D2", ["A3", "D4", "F4"]),
        ("E2", ["G3", "Bb3", "D4"]), ("A2", ["C#3", "E3", "G3"]),
        # B (8 bars): mischievous King Clothespin strut
        ("Bb1", ["D3", "F3", "Bb3"]), ("C2", ["E3", "G3", "C4"]),
        ("F2", ["F3", "A3", "C4"]),   ("A1", ["C#3", "E3", "A3"]),
        ("D2", ["F3", "A3", "D4"]),   ("G2", ["Bb3", "D4", "G4"]),
        ("E2", ["G3", "Bb3", "D4"]),  ("A2", ["C#3", "E3", "G3"]),
        # C (8 bars): grand whimsical finale turn back into loop
        ("D2", ["D3", "F3", "A3"]),  ("C2", ["E3", "G3", "Bb3"]),
        ("Bb1", ["D3", "F3", "Bb3"]), ("A1", ["C#3", "E3", "A3"]),
        ("G2", ["Bb3", "D4", "G4"]), ("D2", ["F3", "A3", "D4"]),
        ("E2", ["G3", "Bb3", "D4"]), ("A2", ["C#3", "E3", "G3"]),
    ]
    waltz_mel = [
        # A
        [(0, "D5", 1.0), (1, "A4", 0.75), (2, "F5", 0.9)],
        [(0, "E5", 0.95), (1, "D5", 0.8), (2, "C#5", 0.9)],
        [(0, "D5", 1.0), (1, "Bb4", 0.75), (2, "G5", 0.95)],
        [(0, "E5", 1.0), (1.5, "D5", 0.65), (2, "A4", 0.85)],
        [(0, "Bb4", 0.9), (1, "D5", 0.85), (2, "G5", 1.0)],
        [(0, "F5", 0.95), (1, "E5", 0.8), (2, "D5", 0.85)],
        [(0, "E5", 0.9), (1, "D5", 0.8), (2, "Bb4", 0.85)],
        [(0, "C#5", 0.9), (1, "E5", 0.85), (2, "A5", 1.0)],
        # B (playful dramatic strut)
        [(0, "Bb5", 1.0), (1, "A5", 0.75), (2, "G5", 0.85)],
        [(0, "G5", 0.9), (1, "F5", 0.75), (2, "E5", 0.9)],
        [(0, "F5", 1.0), (1, "A5", 0.85), (2, "C6", 0.95)],
        [(0, "A5", 1.0), (2, "E5", 0.8)],
        [(0, "F5", 0.95), (0.5, "G5", 0.6), (1, "A5", 0.9), (2, "D5", 0.85)],
        [(0, "G5", 0.95), (1, "F5", 0.8), (2, "D5", 0.85)],
        [(0, "E5", 0.9), (1, "G5", 0.85), (2, "Bb5", 0.95)],
        [(0, "A5", 1.0), (1, "G5", 0.75), (2, "E5", 0.8)],
        # C (full theatrical waltz!)
        [(0, "D5", 1.05), (1, "F5", 0.85), (2, "A5", 1.0)],
        [(0, "G5", 0.95), (1, "E5", 0.8), (2, "C5", 0.85)],
        [(0, "F5", 1.0), (1, "D5", 0.8), (2, "Bb4", 0.85)],
        [(0, "A4", 0.9), (1, "C#5", 0.85), (2, "E5", 0.95)],
        [(0, "G5", 1.0), (1, "Bb5", 0.85), (2, "G5", 0.8)],
        [(0, "F5", 0.95), (1, "E5", 0.8), (2, "D5", 0.85)],
        [(0, "Bb4", 0.9), (1, "D5", 0.85), (2, "E5", 0.9)],
        [(0, "A5", 1.0), (1, "E5", 0.8), (2, "C#5", 0.75)],
    ]
    for b in range(bars):
        t0 = b * bar_s
        bass, triad = prog[b]
        sect = b // 8
        bf = _note_hz(bass) * 2.0
        # Warm bouncy bassoon + muted horn downbeat
        _mix_at(buf, _pan(_woodwind_tone(bf, beat * 0.95, sr, vel=0.34, rng=rng), -0.26), t0, sr)
        if b % 2 == 0 or sect == 2:
            _mix_at(buf, _pan(_timpani(bf, beat * 1.1, vel=0.22 if sect < 2 else 0.28), -0.05), t0, sr)
        # Warm waltz harmonic swell in B & C sections (replaces boxy repetition!)
        if sect >= 1:
            pad_f = [_note_hz(n) for n in triad]
            _mix_at(buf, _warm_pad_chord(pad_f, bar_s * 1.02, sr, attack_s=0.14, release_s=0.28),
                    t0, sr, gain=0.12 if sect == 1 else 0.17)
        for off, gv in ((1.0, 0.13), (2.0, 0.105)):
            for idx, nname in enumerate(triad):
                _mix_at(buf, _pan(_harp_pluck(_note_hz(nname), beat * 0.62, sr, vel=gv, rng=rng, damping=0.989),
                                  -0.42 + 0.30 * idx), t0 + off * beat, sr)
            # Playful light tambourine chick
            sl = int(0.055 * sr)
            tamb = _filter(rng.standard_normal(sl), "bandpass", (4200.0, 9200.0), sr, order=2)
            tamb *= np.exp(-np.arange(sl) / (0.016 * sr)) * (0.036 if off == 1.0 else 0.024)
            _mix_at(buf, _pan(tamb, 0.42), t0 + off * beat, sr)
        # Theatrical xylophone + clarinet/woodwind theme
        for off, nname, vm in waltz_mel[b]:
            tt = t0 + off * beat + float(rng.uniform(-0.005, 0.005))
            _mix_at(buf, _pan(_marimba_tone(_note_hz(nname), beat * 0.78, sr, vel=0.22 * vm), 0.26), tt, sr)
            if sect == 1 or (sect == 2 and off != 1):
                _mix_at(buf, _pan(_woodwind_tone(_note_hz(nname) * 0.5, beat * 0.9, sr, vel=0.16 * vm, rng=rng), -0.22),
                        tt, sr)
            if sect == 2 and off == 0:
                _mix_at(buf, _pan(_glockenspiel_tone(_note_hz(nname) * 2.0, beat * 1.15, sr, vel=0.095), 0.36),
                        tt, sr)
        # Playful chromatic timpani pickup roll into new sections (bars 7, 15, 23)
        if b in (7, 15, 23):
            for k in range(4):
                _mix_at(buf, _pan(_timpani(_note_hz("A2"), 0.25, vel=0.09 + 0.045 * k), 0.0),
                        t0 + (2.0 + k * 0.25) * beat, sr)

    ir = _make_room_ir(sr, decay_s=0.66, brightness=0.65, stereo=True, seed=403)
    buf = _apply_reverb(buf, ir, wet=0.28, keep_len=True)
    n_loop = int(round(dur_s * sr))
    buf[:len(buf) - n_loop] += buf[n_loop:]
    return buf[:n_loop]


def _synth_bgm_finale_warm(sr: int = SR_BGM) -> np.ndarray:
    """Emotional music-box swelling into warm glowing strings & chimes, C major, 72 BPM (~53.3s)."""
    rng = np.random.default_rng(1004)
    bpm = 72.0
    beat = 60.0 / bpm
    bars = 16
    bar_s = 4.0 * beat
    dur_s = bars * bar_s
    tail_s = 4.0
    buf = np.zeros((int(round((dur_s + tail_s) * sr)), 2), dtype=np.float64)

    chords = [
        ["C3", "G3", "B3", "E4"], ["A2", "E3", "G3", "C4"],
        ["F2", "C3", "E3", "A3"], ["G2", "D3", "F3", "B3"],
    ] * 4
    mel = [
        [(0, "E5", 2.0), (2, "G5", 2.0)], [(0, "A5", 1.5), (1.5, "G5", 0.5), (2, "E5", 2.0)],
        [(0, "F5", 2.0), (2, "A5", 1.0), (3, "C6", 1.0)], [(0, "B5", 2.0), (2, "G5", 2.0)],
    ] * 4
    for b in range(bars):
        t0 = b * bar_s
        swell = 0.25 + 0.75 * math.sin(math.pi * min(1.0, (b + 1) / 14.0))
        ch = chords[b]
        # Solo music box opens, joined by felt piano + swelling chamber strings
        for off, nname, d_beats in mel[b]:
            _mix_at(buf, _pan(_music_box_tone(_note_hz(nname), d_beats * beat + 1.0, sr, vel=0.25, warmth=0.65),
                              0.20 * math.cos(b + off)), t0 + off * beat, sr)
        if b >= 2:
            for idx, nname in enumerate(ch):
                _mix_at(buf, _pan(_felt_piano_tone(_note_hz(nname), beat * 3.0, sr, vel=0.14 + 0.08 * swell, rng=rng),
                                  -0.35 + 0.22 * idx), t0 + idx * 0.45 * beat, sr)
        if b >= 4:
            freqs = [_note_hz(nname) * (2.0 if i == 3 else 1.0) for i, nname in enumerate(ch)]
            pad = _warm_pad_chord(freqs, bar_s * 1.15, sr, attack_s=0.6, release_s=0.8)
            _mix_at(buf, pad, t0, sr, gain=0.28 * swell)
        if b in (7, 11, 15):
            for idx, nname in enumerate(["C6", "E6", "G6", "B6"]):
                _mix_at(buf, _pan(_glockenspiel_tone(_note_hz(nname), 1.4, sr, vel=0.11 * swell), -0.4 + 0.26 * idx),
                        t0 + 2.5 * beat + idx * 0.14, sr)

    ir = _make_room_ir(sr, decay_s=1.15, brightness=0.62, stereo=True, seed=404)
    buf = _apply_reverb(buf, ir, wet=0.36, keep_len=True)
    n_loop = int(round(dur_s * sr))
    buf[:len(buf) - n_loop] += buf[n_loop:]
    return buf[:n_loop]


SYNTH_BGM_FUNCS: Dict[str, Callable[[], np.ndarray]] = {
    "bgm_hub": _synth_bgm_hub,
    "bgm_explore": _synth_bgm_explore,
    "bgm_boss": _synth_bgm_boss,
    "bgm_finale_warm": _synth_bgm_finale_warm,
}


# ---------------------------------------------------------------------------
# Lyria 4 Generation + Seamless Loop Mastering via ffmpeg
# ---------------------------------------------------------------------------

def _generate_lyria_wav(name: str, prompt: str, out_wav: Path, timeout_s: float = 180.0) -> Tuple[bool, str]:
    from google import genai
    from google.genai import types

    if not os.environ.get("GEMINI_API_KEY"):
        return False, "GEMINI_API_KEY not set"
    t0 = time.time()
    client = genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=int(timeout_s * 1000)))
    inter = client.interactions.create(
        model="lyria-4",
        input=prompt,
        response_format={"type": "audio", "mime_type": "audio/wav"},
    )
    outputs = getattr(inter, "outputs", None) or []
    for o in outputs:
        data = getattr(o, "data", None)
        if data:
            raw = base64.b64decode(data) if isinstance(data, str) else bytes(data)
            if len(raw) > 8192:
                out_wav.parent.mkdir(parents=True, exist_ok=True)
                out_wav.write_bytes(raw)
                return True, f"lyria-4 ({time.time() - t0:.1f}s, {len(raw) // 1024} KB)"
    return False, f"lyria-4 returned no audio data (status={getattr(inter, 'status', None)})"


def _decode_to_float_stereo(path: Path, sr: int = SR_BGM) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(sr), "pipe:1",
    ]
    res = subprocess.run(cmd, check=True, capture_output=True)
    arr = np.frombuffer(res.stdout, dtype=np.float32).astype(np.float64)
    return arr.reshape((-1, 2))


def _make_seamless_loop(stereo: np.ndarray, sr: int = SR_BGM, crossfade_s: float = 3.2,
                        max_loop_s: float = 60.0) -> np.ndarray:
    """Trim leading/trailing silence, pick a steady musical span, and equal-power crossfade."""
    mono = np.mean(stereo, axis=1)
    win = max(1, int(0.05 * sr))
    n_win = len(mono) // win
    if n_win < 20:
        return stereo
    rms = np.sqrt(np.mean(mono[:n_win * win].reshape(n_win, win) ** 2, axis=1))
    peak_rms = float(np.max(rms)) if len(rms) else 0.0
    thresh = max(peak_rms * 0.08, 1e-4)
    active = np.where(rms > thresh)[0]
    if len(active) > 8:
        i0 = max(0, int(active[0] * win))
        i1 = min(len(stereo), int((active[-1] + 1) * win))
        trimmed = stereo[i0:i1]
    else:
        trimmed = stereo

    # Limit overly long tracks (e.g., if Lyria returns a 2-minute song) to a steady musical middle
    max_n = int(max_loop_s * sr)
    if len(trimmed) > max_n + int(crossfade_s * sr):
        # Skip intro fade-in slightly (up to 6s) while keeping a full engaging span
        start = min(int(4.0 * sr), len(trimmed) - (max_n + int(crossfade_s * sr)))
        trimmed = trimmed[start:start + max_n + int(crossfade_s * sr)]

    xf = int(min(crossfade_s * sr, len(trimmed) * 0.20))
    if xf < int(0.2 * sr):
        return trimmed
    # Equal-power crossfade: tail fades out (cos) while head fades in (sin)
    a = np.linspace(0.0, math.pi * 0.5, xf)[:, None]
    head = trimmed[:xf]
    body = trimmed[xf:-xf]
    tail = trimmed[-xf:]
    seam = tail * np.cos(a) + head * np.sin(a)
    looped = np.vstack([seam, body])
    return looped


def _master_to_ogg(stereo: np.ndarray, out_ogg: Path, sr: int = SR_BGM,
                   target_lufs: float = TARGET_LUFS, target_tp: float = TARGET_TP) -> dict:
    """Two-pass EBU R128 loudness normalization + libvorbis encode."""
    out_ogg.parent.mkdir(parents=True, exist_ok=True)
    # Peak pre-limit slightly so intermediate float/PCM WAV never clips
    arr = np.asarray(stereo, dtype=np.float64)
    arr = arr - np.mean(arr, axis=0, keepdims=True)
    pk = float(np.max(np.abs(arr)))
    if pk > 0.98:
        arr = arr * (0.95 / pk)

    with tempfile.TemporaryDirectory() as td:
        tmp_wav = Path(td) / "pre.wav"
        _write_wav(tmp_wav, arr, sr=sr)

        # Pass 1: measure loudness
        p1 = subprocess.run([
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(tmp_wav),
            "-af", f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={TARGET_LRA}:print_format=json",
            "-f", "null", "-",
        ], capture_output=True, text=True, check=True)
        m = re.search(r"\{[\s\S]*?\}", p1.stderr)
        af = f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={TARGET_LRA}"
        if m:
            stats = json.loads(m.group(0))
            af = (
                f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={TARGET_LRA}"
                f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
                f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
                f":offset={stats['target_offset']}:linear=true:print_format=summary"
            )

        # Pass 2: encode stereo Ogg Vorbis cleanly
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(tmp_wav),
            "-af", af,
            "-ar", str(sr), "-ac", "2",
            "-c:a", "libvorbis", "-q:a", "6",
            str(out_ogg),
        ], check=True)
    return measure_file(out_ogg)


# ---------------------------------------------------------------------------
# Verification & Metering
# ---------------------------------------------------------------------------

def measure_file(path: Path) -> dict:
    # Decode error check + float PCM stats
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels,duration",
        "-of", "json", str(path),
    ], capture_output=True, text=True, check=True)
    stream = json.loads(probe.stdout)["streams"][0]

    pcm_res = subprocess.run([
        "ffmpeg", "-v", "error", "-i", str(path),
        "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1",
    ], capture_output=True, check=True)
    samples = np.frombuffer(pcm_res.stdout, dtype=np.float32).astype(np.float64)
    if len(samples) == 0:
        raise RuntimeError(f"Empty decoded audio: {path}")
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak_db = 20.0 * math.log10(max(peak, 1e-12))
    rms_db = 20.0 * math.log10(max(rms, 1e-12))

    # Measure BS.1770 LUFS + true peak via ebur128
    ebur = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-",
    ], capture_output=True, text=True, check=True)
    i_match = re.search(r"I:\s*(-?\d+\.?\d*)\s*LUFS", ebur.stderr)
    tp_match = re.search(r"Peak:\s*(-?\d+\.?\d*)\s*dBFS", ebur.stderr)
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "codec": stream.get("codec_name"),
        "sr": int(stream.get("sample_rate", 0)),
        "ch": int(stream.get("channels", 0)),
        "dur": round(float(stream.get("duration", 0.0)), 3),
        "rms_db": round(rms_db, 2),
        "peak_db": round(peak_db, 2),
        "lufs": float(i_match.group(1)) if i_match else None,
        "true_peak_db": float(tp_match.group(1)) if tp_match else None,
    }


def verify_all() -> bool:
    ok = True
    print("\n=== BGM VERIFICATION ===")
    for name in BGM_SPECS:
        p = BGM_DIR / f"{name}.ogg"
        if not p.exists():
            print(f"MISSING: {p}")
            ok = False
            continue
        m = measure_file(p)
        bad = []
        if m["bytes"] < 20_000:
            bad.append("too_small")
        if m["dur"] < 15.0:
            bad.append(f"short_dur({m['dur']})")
        if m["ch"] != 2:
            bad.append(f"ch({m['ch']})")
        if m["rms_db"] < -36.0:
            bad.append(f"quiet_rms({m['rms_db']})")
        if m["peak_db"] > -0.1:
            bad.append(f"clipping_peak({m['peak_db']})")
        if m["lufs"] is not None and not (-19.0 <= m["lufs"] <= -15.0):
            bad.append(f"lufs_range({m['lufs']})")
        status = "OK" if not bad else "FAIL:" + ",".join(bad)
        if bad:
            ok = False
        print(f"  {status:12s} {m['file']:22s} dur={m['dur']:6.2f}s {m['sr']}Hz ch={m['ch']} "
              f"rms={m['rms_db']:6.2f}dB pk={m['peak_db']:6.2f}dB I={m['lufs']}LUFS TP={m['true_peak_db']}dB {m['bytes'] // 1024}KB")

    print("\n=== SFX VERIFICATION ===")
    for fname in SFX_EXPECTED:
        p = SFX_DIR / fname
        if not p.exists():
            print(f"MISSING: {p}")
            ok = False
            continue
        m = measure_file(p)
        bad = []
        if not (0.08 <= m["dur"] <= 1.21):
            bad.append(f"dur_range({m['dur']})")
        if m["rms_db"] < -38.0:
            bad.append(f"quiet_rms({m['rms_db']})")
        if m["peak_db"] > -0.2:
            bad.append(f"clipping_peak({m['peak_db']})")
        if m["sr"] != SR_SFX:
            bad.append(f"sr({m['sr']})")
        status = "OK" if not bad else "FAIL:" + ",".join(bad)
        if bad:
            ok = False
        print(f"  {status:12s} {m['file']:22s} dur={m['dur']:5.3f}s {m['sr']}Hz ch={m['ch']} "
              f"rms={m['rms_db']:6.2f}dB pk={m['peak_db']:6.2f}dB {m['bytes'] // 1024}KB")
    return ok


def build_bgm(bgm_mode: str, raw_dir: Path) -> Dict[str, str]:
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    sources: Dict[str, str] = {}

    def process_one(name: str, spec: dict) -> Tuple[str, str]:
        raw_wav = raw_dir / f"{name}_raw.wav"
        out_ogg = BGM_DIR / f"{name}.ogg"
        used = "synth"
        stereo = None

        if bgm_mode in ("auto", "lyria"):
            if raw_wav.exists() and raw_wav.stat().st_size > 16384:
                used = f"lyria-4-cached ({raw_wav.stat().st_size // 1024} KB)"
            else:
                try:
                    ok, note = _generate_lyria_wav(name, spec["prompt"], raw_wav)
                    if ok:
                        used = note
                    elif bgm_mode == "lyria":
                        raise RuntimeError(f"Lyria failed for {name}: {note}")
                    else:
                        print(f"[warn] {name}: {note} -> falling back to warm polyphonic synth", flush=True)
                except Exception as exc:
                    if bgm_mode == "lyria":
                        raise
                    print(f"[warn] {name}: {type(exc).__name__}: {exc} -> falling back to warm polyphonic synth", flush=True)

            if raw_wav.exists() and raw_wav.stat().st_size > 16384:
                decoded = _decode_to_float_stereo(raw_wav, sr=SR_BGM)
                stereo = _make_seamless_loop(decoded, sr=SR_BGM,
                                             crossfade_s=spec["crossfade_s"],
                                             max_loop_s=spec["max_loop_s"])

        if stereo is None:
            stereo = SYNTH_BGM_FUNCS[name](sr=SR_BGM)
            used = "polyphonic-numpy-scipy-synth"

        stats = _master_to_ogg(stereo, out_ogg, sr=SR_BGM,
                               target_lufs=spec["target_lufs"], target_tp=TARGET_TP)
        print(f"[bgm] {name}.ogg <- {used} | dur={stats['dur']}s I={stats['lufs']}LUFS TP={stats['true_peak_db']}dB", flush=True)
        return name, used

    # Run Lyria calls concurrently for speed
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(process_one, name, spec) for name, spec in BGM_SPECS.items()]
        for fut in concurrent.futures.as_completed(futs):
            k, v = fut.result()
            sources[k] = v
    return sources


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate audio assets for Al otro lado del Sofa")
    parser.add_argument("--bgm-mode", choices=("auto", "lyria", "synth", "skip"), default="auto")
    parser.add_argument("--sfx", choices=("build", "skip"), default="build")
    parser.add_argument("--raw-dir", type=Path, default=Path(tempfile.gettempdir()) / "al_otro_lado_audio_raw")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    if args.verify_only:
        return 0 if verify_all() else 1

    if args.sfx == "build":
        print("Synthesizing 19 tactile craft SFX...", flush=True)
        paths = build_sfx_all(SFX_DIR)
        print(f"Wrote {len(paths)} SFX WAV files to {SFX_DIR}", flush=True)

    if args.bgm_mode != "skip":
        print(f"Generating 4 BGM loops (mode={args.bgm_mode})...", flush=True)
        sources = build_bgm(args.bgm_mode, args.raw_dir)
        print("BGM sources:", json.dumps(sources, indent=2), flush=True)

    ok = verify_all()
    if not ok:
        print("\nVERIFICATION FAILED!", file=sys.stderr)
        return 1
    print("\nALL AUDIO ASSETS PASSED VERIFICATION!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
