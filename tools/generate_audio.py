#!/usr/bin/env python3
"""Procedural dark-atmospheric audio generator & mastering tool.

Synthesizes all 30 audio assets for the 3D Dark-Atmospheric Action-Roguelike:
  - 4 seamless stereo BGM loops (48 kHz Ogg Vorbis, -16.5 to -18.0 LUFS)
  - 26 tactile combat & world SFX (44.1 kHz 16-bit PCM WAV, peaks -1.5 to -5.5 dB)

Uses physical modeling / acoustic DSP (Karplus-Strong plucked strings, bowed
cello formant synthesis, inharmonic metal/glass/bell modes, vowel-formant dark
choir pads, multi-tap stereo cavern reverb with circular loop tail folding) and
masters through ffmpeg 9.1 (BS.1770 loudnorm linear pass + libvorbis / ebur128).

Usage:
  python tools/generate_audio.py              # generate + verify all 30 files
  python tools/generate_audio.py --verify-only
  python tools/generate_audio.py --only bgm_boss_hombre_vacio sfx_pistola
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parent.parent
BGM_DIR = ROOT / "assets" / "audio" / "bgm"
SFX_DIR = ROOT / "assets" / "audio" / "sfx"

BGM_SR = 48000
SFX_SR = 44100


# ---------------------------------------------------------------------------
# Basic DSP utilities
# ---------------------------------------------------------------------------

def note_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def ensure_stereo(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        return np.stack([x, x], axis=1)
    if x.shape[1] == 1:
        return np.repeat(x, 2, axis=1)
    return x


def pan_stereo(mono: np.ndarray, pan: float) -> np.ndarray:
    """Equal-power pan in [-1, 1]."""
    p = float(np.clip(pan, -1.0, 1.0))
    angle = (p + 1.0) * (math.pi / 4.0)
    return np.stack([mono * math.cos(angle), mono * math.sin(angle)], axis=1)


def mix_into(buf: np.ndarray, src: np.ndarray, start_idx: int, gain: float = 1.0,
             wrap: bool = False) -> None:
    """Mix src (stereo [N,2]) into buf ([M,2]) at start_idx, optionally wrapping."""
    src_s = ensure_stereo(src) * gain
    n_src = src_s.shape[0]
    n_buf = buf.shape[0]
    if n_src == 0 or n_buf == 0:
        return
    if not wrap:
        s0 = max(0, start_idx)
        s1 = min(n_buf, start_idx + n_src)
        if s1 > s0:
            buf[s0:s1] += src_s[s0 - start_idx:s1 - start_idx]
        return
    # Circular wrap placement so reverb tails & notes seamlessly cross loop edge
    pos = start_idx % n_buf
    rem = n_src
    src_pos = 0
    while rem > 0:
        chunk = min(rem, n_buf - pos)
        buf[pos:pos + chunk] += src_s[src_pos:src_pos + chunk]
        pos = (pos + chunk) % n_buf
        src_pos += chunk
        rem -= chunk


def fold_tail(buf_with_tail: np.ndarray, loop_len: int) -> np.ndarray:
    """Fold tail beyond loop_len back into the start for seamless looping."""
    out = np.array(buf_with_tail[:loop_len], dtype=np.float64, copy=True)
    tail = buf_with_tail[loop_len:]
    pos = 0
    while pos < tail.shape[0]:
        chunk = min(loop_len, tail.shape[0] - pos)
        out[:chunk] += tail[pos:pos + chunk]
        pos += chunk
    return out


def remove_dc(x: np.ndarray) -> np.ndarray:
    return x - np.mean(x, axis=0, keepdims=True)


def butter_sos(kind: str, cutoff, sr: int, order: int = 4) -> np.ndarray:
    nyq = 0.5 * sr
    if isinstance(cutoff, (tuple, list)):
        wn = [max(10.0, min(nyq * 0.96, c)) / nyq for c in cutoff]
    else:
        wn = max(10.0, min(nyq * 0.96, float(cutoff))) / nyq
    return signal.butter(order, wn, btype=kind, output="sos")


def filt(x: np.ndarray, kind: str, cutoff, sr: int, order: int = 4) -> np.ndarray:
    sos = butter_sos(kind, cutoff, sr, order=order)
    return signal.sosfilt(sos, x, axis=0)


def bandpass_resonator(x: np.ndarray, freq: float, q: float, sr: int) -> np.ndarray:
    nyq = 0.5 * sr
    w0 = max(20.0, min(nyq * 0.95, freq)) / nyq
    b, a = signal.iirpeak(w0, Q=max(0.5, q))
    return signal.lfilter(b, a, x, axis=0)


def soft_sat(x: np.ndarray, drive: float = 1.6) -> np.ndarray:
    """Warm odd-harmonic tube/tape soft clipper."""
    return np.tanh(x * drive) / math.tanh(drive)


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Voss-McCartney / spectral 1/f pink noise."""
    w = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n)
    spec = np.fft.rfft(w)
    scale = np.ones_like(freqs)
    nz = freqs > 0
    scale[nz] = 1.0 / np.sqrt(freqs[nz])
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n)
    std = np.std(out) + 1e-12
    return out / std


def brown_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    w = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n)
    spec = np.fft.rfft(w)
    scale = np.zeros_like(freqs)
    nz = freqs > 0
    scale[nz] = 1.0 / (freqs[nz] + 1e-4)
    # Remove ultra-low DC wander
    scale[freqs < 0.0005] = 0.0
    out = np.fft.irfft(spec * scale, n=n)
    std = np.std(out) + 1e-12
    return out / std


def periodic_pink(n: int, sr: int, rng: np.random.Generator,
                  lo_hz: float = 40.0, hi_hz: float = 8000.0) -> np.ndarray:
    """Strictly periodic band-limited pink noise (exact loop wrap)."""
    w = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    spec = np.fft.rfft(w)
    mask = np.zeros_like(freqs)
    nz = freqs > 0
    mask[nz] = 1.0 / np.sqrt(freqs[nz])
    # Smooth band roll-off
    lo_t = 1.0 / (1.0 + (lo_hz / np.maximum(freqs, 1e-3)) ** 4)
    hi_t = 1.0 / (1.0 + (freqs / hi_hz) ** 4)
    out = np.fft.irfft(spec * mask * lo_t * hi_t, n=n)
    return out / (np.std(out) + 1e-12)


def time_varying_svf(x: np.ndarray, freq_curve: np.ndarray, q: float, sr: int,
                     mode: str = "bp") -> np.ndarray:
    """Lightweight block-interpolated resonant filter for smooth sweeps."""
    n = len(x)
    if n == 0:
        return x
    block = 256
    out = np.zeros(n, dtype=np.float64)
    win = np.hanning(block * 2)
    # Pad edges for smooth overlap-add
    pad = block
    xp = np.pad(x, (pad, pad))
    fp = np.pad(freq_curve, (pad, pad), mode="edge")
    acc = np.zeros(n + 2 * pad, dtype=np.float64)
    norm = np.zeros(n + 2 * pad, dtype=np.float64)
    for start in range(0, n + pad, block):
        end = start + block * 2
        if end > len(xp):
            break
        fc = float(np.clip(np.mean(fp[start:end]), 35.0, sr * 0.44))
        seg = xp[start:end]
        if mode == "lp":
            sos = butter_sos("lowpass", fc, sr, order=2)
            y = signal.sosfiltfilt(sos, seg) if len(seg) > 15 else seg
        elif mode == "hp":
            sos = butter_sos("highpass", fc, sr, order=2)
            y = signal.sosfiltfilt(sos, seg) if len(seg) > 15 else seg
        else:
            bw_lo = max(25.0, fc / (1.0 + 0.5 / max(0.3, q)))
            bw_hi = min(sr * 0.45, fc * (1.0 + 0.5 / max(0.3, q)))
            if bw_hi <= bw_lo + 10.0:
                bw_hi = min(sr * 0.46, bw_lo + 25.0)
            sos = butter_sos("bandpass", (bw_lo, bw_hi), sr, order=2)
            y = signal.sosfilt(sos, seg)
        acc[start:end] += y * win
        norm[start:end] += win
    nz = norm > 1e-6
    acc[nz] /= norm[nz]
    out = acc[pad:pad + n]
    return out


def env_ad(n: int, attack_s: float, decay_s: float, sr: int,
           curve: float = 2.0) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / sr
    att = max(1e-4, attack_s)
    dec = max(1e-4, decay_s)
    a = np.clip(t / att, 0.0, 1.0) ** 0.7
    d = np.exp(-np.maximum(0.0, t - att) / (dec / max(0.4, curve)))
    return a * d


def env_adsr(n: int, att_s: float, dec_s: float, sus_lvl: float, rel_s: float,
             sr: int) -> np.ndarray:
    a = max(1, int(att_s * sr))
    d = max(1, int(dec_s * sr))
    r = max(1, int(rel_s * sr))
    if a + d + r >= n:
        r = max(1, n // 4)
        a = max(1, min(a, n // 3))
        d = max(1, n - a - r)
    sus = max(0, n - a - d - r)
    seg_a = np.linspace(0.0, 1.0, a, endpoint=False) ** 0.85
    seg_d = sus_lvl + (1.0 - sus_lvl) * np.exp(-np.linspace(0.0, 4.5, d))
    seg_s = np.full(sus, sus_lvl)
    seg_r = sus_lvl * (np.linspace(1.0, 0.0, r) ** 1.7)
    env = np.concatenate([seg_a, seg_d, seg_s, seg_r])
    if len(env) < n:
        env = np.pad(env, (0, n - len(env)))
    return env[:n]


def fade_edges(x: np.ndarray, in_ms: float, out_ms: float, sr: int) -> np.ndarray:
    y = x.copy()
    ni = min(y.shape[0] // 4, int(sr * in_ms / 1000.0))
    no = min(y.shape[0] // 2, int(sr * out_ms / 1000.0))
    if ni > 1:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, ni)))
        y[:ni] *= ramp[:, None] if y.ndim == 2 else ramp
    if no > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, no)))
        y[-no:] *= ramp[:, None] if y.ndim == 2 else ramp
    return y


def make_cavern_ir(sr: int, duration_s: float = 2.6, decay_s: float = 1.9,
                   brightness: float = 0.45, predelay_ms: float = 18.0,
                   seed: int = 101) -> np.ndarray:
    """Rich decorrelated stereo cave/cathedral impulse response via shaped noise
    plus distinct stone early reflections."""
    rng = np.random.default_rng(seed)
    n = int(sr * duration_s)
    t = np.arange(n, dtype=np.float64) / sr
    ir = np.zeros((n, 2), dtype=np.float64)

    # Distinct stone early reflections
    reflections = [
        (0.011, 0.42, -0.55), (0.019, 0.36, 0.48), (0.029, 0.28, -0.25),
        (0.041, 0.24, 0.65), (0.056, 0.19, -0.70), (0.074, 0.15, 0.30),
        (0.097, 0.12, -0.40), (0.128, 0.09, 0.52),
    ]
    for delay_s, amp, p in reflections:
        idx = int((delay_s + predelay_ms * 0.001) * sr)
        if idx < n:
            ir[idx] += pan_stereo(np.array([amp]), p)[0]

    # Diffuse late tail with frequency-dependent damping (high freqs decay faster)
    pre = int(predelay_ms * 0.001 * sr)
    tail_n = max(1, n - pre)
    tt = t[:tail_n]
    build = 1.0 - np.exp(-tt / 0.035)
    for ch in range(2):
        raw = rng.standard_normal(tail_n)
        # Split into 3 bands with distinct decay times
        lo = filt(raw, "lowpass", 420.0, sr, order=3) * np.exp(-tt / (decay_s * 1.15))
        mid = filt(raw, "bandpass", (420.0, 2200.0), sr, order=3) * np.exp(-tt / (decay_s * 0.85))
        hi = filt(raw, "bandpass", (2200.0, 6800.0), sr, order=3) * np.exp(-tt / (decay_s * (0.28 + 0.35 * brightness)))
        tail = (lo * 0.72 + mid * 0.58 + hi * (0.20 + 0.35 * brightness)) * build
        ir[pre:, ch] += tail * 0.24

    # High-cut muddy sub below 65 Hz
    ir = filt(ir, "highpass", 65.0, sr, order=2)
    ir = filt(ir, "lowpass", 3600.0 + 4200.0 * brightness, sr, order=2)
    energy = math.sqrt(float(np.mean(np.sum(ir ** 2, axis=0)))) + 1e-12
    ir /= energy * 3.8
    return ir


def apply_reverb_linear(dry: np.ndarray, ir: np.ndarray, wet: float = 0.28) -> np.ndarray:
    dry_s = ensure_stereo(dry)
    out_n = dry_s.shape[0] + ir.shape[0] - 1
    out = np.zeros((out_n, 2), dtype=np.float64)
    out[:dry_s.shape[0]] += dry_s * (1.0 - wet * 0.32)
    for ch in range(2):
        w = signal.fftconvolve(dry_s[:, ch], ir[:, ch], mode="full")
        out[:len(w), ch] += w * wet
    return out


def apply_reverb_loop(dry_loop: np.ndarray, ir: np.ndarray, wet: float = 0.28) -> np.ndarray:
    """Apply reverb with circular wrap-around so the loop boundary is exact."""
    n = dry_loop.shape[0]
    convolved = apply_reverb_linear(dry_loop, ir, wet=wet)
    return fold_tail(convolved, n)


def apply_delay_loop(dry_loop: np.ndarray, delay_s: float, feedback: float,
                     sr: int, wet: float = 0.22, ping_pong: bool = True,
                     hi_cut: float = 2800.0) -> np.ndarray:
    n = dry_loop.shape[0]
    d = max(1, int(delay_s * sr)) % n
    out = np.zeros_like(dry_loop)
    tap = filt(dry_loop, "lowpass", hi_cut, sr, order=2)
    cur = tap.copy()
    gain = feedback
    for i in range(1, 7):
        if gain < 0.04:
            break
        shifted = np.roll(cur, d * i, axis=0)
        if ping_pong and (i % 2 == 1):
            shifted = shifted[:, ::-1]
        out += shifted * gain
        gain *= feedback
        cur = filt(cur, "lowpass", hi_cut * 0.85, sr, order=2)
    return dry_loop + out * wet


# ---------------------------------------------------------------------------
# Acoustic & dark-cinematic instrument models
# ---------------------------------------------------------------------------

def synth_bowed_string(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                       amp: float = 0.5, bright: float = 0.5, vib_hz: float = 5.1,
                       vib_depth: float = 0.0045, att_s: float = 0.14,
                       rel_s: float = 0.25, harmonics: int = 18,
                       cello_body: bool = True) -> np.ndarray:
    """Expressive bowed cello/viola/contrabass synthesis with wood formants & rosin."""
    n = max(16, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # Slight bow pitch scoop + delayed vibrato
    vib_env = np.clip((t - 0.18) / 0.35, 0.0, 1.0)
    drift = 0.0012 * np.sin(2.0 * math.pi * 0.43 * t + rng.uniform(0, 6.28))
    freq_inst = freq * (1.0 - 0.005 * np.exp(-t / 0.06) + drift
                        + vib_depth * vib_env * np.sin(2.0 * math.pi * vib_hz * t + rng.uniform(0, 6.28)))
    phase = 2.0 * math.pi * np.cumsum(freq_inst) / sr

    sig = np.zeros(n, dtype=np.float64)
    nyq = 0.45 * sr
    roll = 1.42 - 0.36 * bright
    for h in range(1, harmonics + 1):
        if freq * h >= nyq:
            break
        # Natural dark Helmholtz bowed string roll-off + wooden shimmer
        h_amp = (1.0 / (h ** roll)) * (0.9 + 0.1 * math.cos(h * 0.7))
        if h == 1:
            h_amp *= 1.35
        elif h == 2:
            h_amp *= 1.08
        sig += h_amp * np.sin(h * phase + rng.uniform(0, 0.35))

    # Subtle bow rosin noise modulated by amplitude envelope
    rosin = filt(rng.standard_normal(n), "bandpass", (950.0, 2600.0 + 1100.0 * bright), sr, order=2)
    env = env_adsr(n, att_s, min(0.25, dur_s * 0.25), 0.78, rel_s, sr)
    sig = sig * 0.44 + rosin * (0.055 + 0.035 * bright)
    sig *= env

    if cello_body:
        # Cello/bass wooden air + top-plate body resonances
        scale = 1.0 if freq >= 100.0 else 0.72
        b1 = bandpass_resonator(sig, 118.0 * scale, 2.0, sr) * 0.78
        b2 = bandpass_resonator(sig, 224.0 * scale, 2.6, sr) * 0.65
        b3 = bandpass_resonator(sig, 465.0, 2.3, sr) * 0.42
        b4 = bandpass_resonator(sig, 980.0, 1.8, sr) * (0.14 + 0.14 * bright)
        sig = sig * 0.45 + b1 + b2 + b3 + b4

    sig = filt(sig, "lowpass", 950.0 + 1850.0 * bright, sr, order=3)
    sig = soft_sat(sig, 1.25)
    return sig * amp


def synth_string_section(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                         amp: float = 0.5, bright: float = 0.42, att_s: float = 0.09,
                         rel_s: float = 0.22, spread: float = 0.55) -> np.ndarray:
    """Lush 3-voice stereo bowed cello/viola ensemble (zero thin synth buzz)."""
    out = np.zeros((max(16, int(dur_s * sr)), 2), dtype=np.float64)
    voices = [(-8.5, -spread, 4.9), (0.0, 0.0, 5.2), (8.5, spread, 5.5)]
    for cents, p, vib in voices:
        det = 2.0 ** (cents / 1200.0)
        v = synth_bowed_string(freq * det, dur_s, sr, rng, amp=amp * 0.42, bright=bright,
                               vib_hz=vib, vib_depth=0.0055, att_s=att_s, rel_s=rel_s,
                               harmonics=14)
        out += pan_stereo(v, p)
    return out


def synth_celesta(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                  amp: float = 0.45, music_box: bool = False) -> np.ndarray:
    """Antique celesta / haunting music-box tine with twin detuned tines & felt hammer."""
    n = max(16, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    if music_box:
        partials = [(1.0, 1.0, 1.9), (2.756, 0.38, 0.55), (5.404, 0.16, 0.22), (8.93, 0.06, 0.09)]
        detune = 1.0032
        click_band = (2600.0, 7200.0)
        click_amp = 0.18
    else:
        partials = [(1.0, 1.0, 2.3), (2.002, 0.24, 1.1), (3.008, 0.14, 0.65),
                    (4.12, 0.09, 0.35), (6.05, 0.04, 0.14)]
        detune = 1.0018
        click_band = (1400.0, 4800.0)
        click_amp = 0.11

    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)
    for ratio, p_amp, dec in partials:
        f = freq * ratio
        if f >= sr * 0.45:
            continue
        e = np.exp(-t / max(0.03, dec))
        ph = rng.uniform(0, 6.28)
        sig_l += p_amp * np.sin(2.0 * math.pi * f * t + ph) * e
        sig_r += p_amp * np.sin(2.0 * math.pi * (f * detune) * t + ph + 0.35) * e

    att = np.clip(t / 0.004, 0.0, 1.0)
    click = filt(rng.standard_normal(n), "bandpass", click_band, sr, order=2) * np.exp(-t / 0.009) * click_amp
    out = np.stack([(sig_l * att + click), (sig_r * att + click * 0.9)], axis=1)
    return out * amp * 0.55


def synth_plucked_string(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                         amp: float = 0.5, damping: float = 0.9965,
                         warmth: float = 0.62, pick_pos: float = 0.22) -> np.ndarray:
    """Extended Karplus-Strong plucked dark acoustic lute/guitar string."""
    n = max(64, int(dur_s * sr))
    period = max(4.0, sr / max(30.0, freq))
    p_int = int(math.floor(period))
    frac = period - p_int

    # Plucked excitation with comb-filtered pick position & warm lowpass
    exc_len = p_int + 2
    exc = pink_noise(exc_len, rng) * 0.6 + rng.standard_normal(exc_len) * 0.4
    exc = filt(exc, "lowpass", 1800.0 + 3600.0 * (1.0 - warmth), sr, order=2)
    pick_shift = max(1, int(exc_len * pick_pos))
    exc_comb = exc - 0.72 * np.roll(exc, pick_shift)
    exc_comb /= np.max(np.abs(exc_comb)) + 1e-9

    buf = np.zeros(n + p_int + 4, dtype=np.float64)
    buf[:exc_len] = exc_comb
    lp_a = float(np.clip(0.28 + 0.52 * warmth, 0.15, 0.85))
    prev = 0.0
    for i in range(exc_len, len(buf)):
        # Fractional delay linear interp for accurate tuning
        s0 = buf[i - p_int]
        s1 = buf[i - p_int - 1]
        val = (1.0 - frac) * s0 + frac * s1
        filtered = (1.0 - lp_a) * val + lp_a * prev
        prev = filtered
        buf[i] = filtered * damping

    sig = buf[:n]
    # Acoustic wooden body resonance
    body = (bandpass_resonator(sig, 112.0, 2.5, sr) * 0.45
            + bandpass_resonator(sig, 245.0, 2.2, sr) * 0.35
            + bandpass_resonator(sig, 510.0, 1.8, sr) * 0.2)
    sig = sig * 0.72 + body
    sig = fade_edges(sig, 1.5, 40.0, sr)
    return sig * amp


def synth_taiko_drum(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                     amp: float = 0.75, hardness: float = 0.55) -> np.ndarray:
    """Deep subterranean taiko / frame drum with pitch drop & skin overtones."""
    n = max(32, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # Classic membrane pitch drop
    f_curve = freq * (1.0 + (0.65 + 0.55 * hardness) * np.exp(-t / 0.042))
    phase = 2.0 * math.pi * np.cumsum(f_curve) / sr
    body = np.sin(phase) * np.exp(-t / max(0.08, dur_s * 0.42))
    # Drumhead inharmonic modes (circular membrane ratios)
    m1 = np.sin(1.593 * phase) * np.exp(-t / max(0.05, dur_s * 0.20)) * 0.28
    m2 = np.sin(2.136 * phase) * np.exp(-t / max(0.03, dur_s * 0.13)) * 0.14
    # Stick/palm leather slap
    slap = filt(rng.standard_normal(n), "bandpass", (220.0 + 400 * hardness, 1800.0 + 2600 * hardness), sr, order=2)
    slap *= np.exp(-t / (0.014 + 0.015 * (1.0 - hardness))) * (0.28 + 0.38 * hardness)
    sig = (body + m1 + m2 + slap) * np.clip(t / 0.0025, 0.0, 1.0)
    sig = soft_sat(sig, 1.45)
    return sig * amp


def synth_metal_shaker(dur_s: float, sr: int, rng: np.random.Generator,
                       amp: float = 0.18, freq_lo: float = 4200.0,
                       freq_hi: float = 10500.0) -> np.ndarray:
    n = max(16, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    nz = filt(rng.standard_normal(n), "bandpass", (freq_lo, freq_hi), sr, order=3)
    env = np.clip(t / 0.003, 0.0, 1.0) * np.exp(-t / (dur_s * 0.28))
    return nz * env * amp


def synth_dark_choir(freqs: list[float], dur_s: float, sr: int, rng: np.random.Generator,
                     amp: float = 0.45, vowel: str = "oo", att_s: float = 0.8,
                     rel_s: float = 1.0) -> np.ndarray:
    """Eerie dark ensemble choir pad using detuned harmonics + vowel formants."""
    n = max(64, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    formants = {
        "oo": [(310.0, 6.0, 1.0), (760.0, 5.0, 0.52), (2350.0, 6.5, 0.16)],
        "ah": [(650.0, 5.0, 0.9), (1120.0, 5.0, 0.65), (2550.0, 6.0, 0.22)],
        "eh": [(480.0, 5.5, 0.9), (1780.0, 6.0, 0.55), (2580.0, 6.5, 0.20)],
    }[vowel]

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    env = env_adsr(n, att_s, 0.35, 0.82, rel_s, sr)

    for fi, f0 in enumerate(freqs):
        # 4 voices per chord tone for lush eerie chorusing
        for vi, cents in enumerate([-13.0, -4.5, 5.0, 14.0]):
            det = 2.0 ** (cents / 1200.0)
            vib = 1.0 + 0.0045 * np.sin(2.0 * math.pi * (4.1 + 0.4 * vi) * t + rng.uniform(0, 6.28))
            ph = 2.0 * math.pi * np.cumsum(f0 * det * vib) / sr
            voice = np.zeros(n, dtype=np.float64)
            for h in range(1, 18):
                if f0 * h >= sr * 0.42:
                    break
                voice += (1.0 / (h ** 0.85)) * np.sin(h * ph + rng.uniform(0, 6.28))
            breath = filt(rng.standard_normal(n), "bandpass", (320.0, 2200.0), sr, order=2) * 0.055
            raw = voice * 0.18 + breath
            p = -0.75 + 1.5 * ((vi + (fi % 2) * 0.3) / 3.3)
            st = pan_stereo(raw, p)
            left += st[:, 0]
            right += st[:, 1]

    raw_st = np.stack([left, right], axis=1) / max(1, len(freqs))
    out = np.zeros_like(raw_st)
    for f_hz, q, g in formants:
        out += bandpass_resonator(raw_st, f_hz, q, sr) * g
    # Tiny sub fundamental glue for authority
    out += filt(raw_st, "lowpass", 260.0, sr, order=2) * 0.25
    out = filt(out, "lowpass", 3400.0, sr, order=2)
    return out * env[:, None] * amp


def synth_crystal_chime(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                        amp: float = 0.28) -> np.ndarray:
    """Eerie cave crystal ping using FM/inharmonic glass bell partials."""
    n = max(16, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    ratios = [(1.0, 1.0, 1.35), (2.41, 0.36, 0.72), (3.92, 0.22, 0.38), (5.73, 0.10, 0.16)]
    l = np.zeros(n)
    r = np.zeros(n)
    for ratio, a, d in ratios:
        f = freq * ratio
        if f >= sr * 0.46:
            continue
        e = np.exp(-t / d)
        ph = rng.uniform(0, 6.28)
        l += a * np.sin(2.0 * math.pi * f * t + ph) * e
        r += a * np.sin(2.0 * math.pi * f * 1.0022 * t + ph + 0.5) * e
    att = np.clip(t / 0.002, 0.0, 1.0)
    return np.stack([l * att, r * att], axis=1) * amp * 0.48


def synth_brass_horn(freq: float, dur_s: float, sr: int, rng: np.random.Generator,
                     amp: float = 0.45, grit: float = 0.6) -> np.ndarray:
    """Ominous low orchestral brass / braam swell."""
    n = max(32, int(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    env = env_adsr(n, min(0.28, dur_s * 0.25), 0.25, 0.76, min(0.45, dur_s * 0.3), sr)
    sig = np.zeros(n, dtype=np.float64)
    for det in [0.996, 1.0, 1.005]:
        ph = 2.0 * math.pi * np.cumsum(np.full(n, freq * det)) / sr
        for h in range(1, 20):
            if freq * h >= sr * 0.42:
                break
            sig += (1.0 / (h ** (0.85 - 0.25 * grit))) * np.sin(h * ph + rng.uniform(0, 0.5))
    fc = 260.0 + (1100.0 + 1600.0 * grit) * (env ** 1.35)
    sig = time_varying_svf(sig * 0.14, fc, q=1.1, sr=sr, mode="lp")
    sig = soft_sat(sig, 1.4 + grit * 0.9)
    return sig * env * amp


# ---------------------------------------------------------------------------
# 4 Seamless Stereo BGM Loops (48 kHz Ogg Vorbis)
# ---------------------------------------------------------------------------

def build_bgm_menu_codex() -> np.ndarray:
    """Haunting minor-key celesta/music-box over dark bowed cello drone & cavern wind.
    Key: D minor (harmonic/Phrygian touches), 72 BPM, 16 bars = 53.333 s."""
    sr = BGM_SR
    rng = np.random.default_rng(1001)
    bpm = 72.0
    beat = 60.0 / bpm
    bar = 4.0 * beat
    n_bars = 16
    loop_len = int(round(n_bars * bar * sr))
    buf = np.zeros((loop_len, 2), dtype=np.float64)

    # 1. Distant cavern wind (strictly periodic pink noise modulated by slow sine cycles)
    t_loop = np.arange(loop_len, dtype=np.float64) / sr
    for ch, f_base, ph0 in [(0, 290.0, 0.0), (1, 330.0, 1.7)]:
        w = periodic_pink(loop_len, sr, rng, lo_hz=85.0, hi_hz=2600.0)
        # Integer cycles over loop_len guarantee exact seamless wrap!
        lfo_f = f_base * (1.0 + 0.34 * np.sin(2.0 * math.pi * 2.0 * t_loop / (n_bars * bar) + ph0)
                          + 0.14 * np.sin(2.0 * math.pi * 5.0 * t_loop / (n_bars * bar)))
        lfo_a = 0.65 + 0.35 * np.sin(2.0 * math.pi * 3.0 * t_loop / (n_bars * bar) + ph0)
        wind_ch = time_varying_svf(w, lfo_f, q=2.2, sr=sr, mode="bp") * lfo_a
        buf[:, ch] += wind_ch * 0.18

    # 2. Dark bowed cello & contrabass harmonic drone (2-bar phrases, seamless wrap)
    chords = [
        [38, 45, 53],  # Dm
        [34, 41, 50],  # Bb
        [36, 43, 52],  # C/G? -> Eb/Bb feel: let's use Eb for gothic dread!
        [33, 40, 49],  # A7 (harmonic minor pull back to Dm)
        [38, 45, 53],  # Dm
        [31, 38, 50],  # Gm
        [39, 46, 55],  # Eb
        [33, 40, 49],  # A
    ]
    chords[2] = [39, 46, 51]  # Eb (Neapolitan-ish eerie shadow)
    for i, chord in enumerate(chords):
        st_idx = int(round(i * 2.0 * bar * sr))
        dur = 2.0 * bar + 0.9
        # Bass cello root
        bass = synth_bowed_string(note_hz(chord[0] - 12 if chord[0] > 35 else chord[0]),
                                  dur, sr, rng, amp=0.34, bright=0.22, att_s=0.85, rel_s=1.1)
        mix_into(buf, pan_stereo(bass, -0.18), st_idx, wrap=True)
        # Fifth cello
        fifth = synth_bowed_string(note_hz(chord[1]), dur, sr, rng, amp=0.22, bright=0.34,
                                   att_s=1.0, rel_s=1.2, vib_hz=4.7)
        mix_into(buf, pan_stereo(fifth, 0.24), st_idx, wrap=True)
        # Upper viola tension
        top = synth_bowed_string(note_hz(chord[2]), dur, sr, rng, amp=0.14, bright=0.45,
                                 att_s=1.25, rel_s=1.35, vib_hz=5.3)
        mix_into(buf, pan_stereo(top, -0.35 if i % 2 == 0 else 0.35), st_idx, wrap=True)

    # 3. Haunting celesta / antique music-box arpeggio & fragile lullaby melody
    arp_patterns = [
        [62, 65, 69, 74, 72, 69, 65, 64],  # Dm
        [58, 62, 65, 70, 69, 65, 62, 60],  # Bb
        [63, 67, 70, 74, 72, 70, 67, 63],  # Eb
        [61, 64, 69, 73, 72, 69, 64, 61],  # A
        [62, 65, 69, 77, 76, 74, 69, 65],  # Dm high
        [55, 62, 67, 70, 69, 67, 62, 58],  # Gm
        [63, 67, 70, 75, 74, 70, 67, 62],  # Eb
        [61, 64, 67, 73, 70, 69, 64, 61],  # A7b9
    ]
    for i, pat in enumerate(arp_patterns):
        for j, midi in enumerate(pat):
            # Delicate breathing gaps on bars 1-8
            if i < 2 and j in (5, 7):
                continue
            t_s = i * 2.0 * bar + j * (beat * 1.0) + rng.uniform(-0.012, 0.012)
            mb = (i >= 4 and j % 2 == 1)
            vel = 0.25 if j % 4 == 0 else 0.16
            tone = synth_celesta(note_hz(midi + (12 if mb else 0)), 3.2, sr, rng,
                                 amp=vel, music_box=mb)
            mix_into(buf, tone * pan_stereo(np.ones(tone.shape[0]), -0.45 + 0.13 * j),
                     int(round(t_s * sr)), wrap=True)

    # Sparse soaring chronicle melody (bars 5-16)
    melody = [
        (4.0, 74, 0.30, 3.0), (5.0, 77, 0.28, 1.5), (5.5, 76, 0.24, 1.5),
        (6.0, 73, 0.30, 2.5), (7.0, 74, 0.26, 2.5),
        (8.0, 81, 0.24, 2.5), (9.0, 79, 0.25, 2.0), (10.0, 77, 0.28, 2.0),
        (11.0, 75, 0.24, 2.0), (12.0, 74, 0.28, 2.0), (13.0, 73, 0.26, 2.5),
        (14.5, 70, 0.22, 2.0), (15.25, 69, 0.24, 2.5),
    ]
    for b_pos, midi, vel, dur in melody:
        tone = synth_celesta(note_hz(midi), dur + 1.5, sr, rng, amp=vel, music_box=True)
        # Subtle ghostly bowed harmonic halo behind melody peak
        halo = synth_bowed_string(note_hz(midi - 12), dur + 0.8, sr, rng, amp=vel * 0.32,
                                  bright=0.38, att_s=0.45, rel_s=0.8)
        mix_into(buf, tone, int(round(b_pos * bar * sr)), wrap=True)
        mix_into(buf, pan_stereo(halo, 0.2), int(round(b_pos * bar * sr)), wrap=True)

    # 4. Distant clockwork / subterranean heartbeat pulse every 2 bars
    for i in range(n_bars):
        idx = int(round(i * bar * sr))
        if i % 2 == 0:
            thump = synth_taiko_drum(52.0, 0.9, sr, rng, amp=0.19, hardness=0.18)
            mix_into(buf, pan_stereo(thump, 0.0), idx, wrap=True)
        # Faint antique clock tick on beat 3
        tick = filt(rng.standard_normal(int(0.03 * sr)), "bandpass", (2600.0, 5200.0), sr, order=3)
        tick *= np.exp(-np.arange(len(tick)) / (0.005 * sr)) * 0.045
        mix_into(buf, pan_stereo(tick, 0.38 if i % 2 == 0 else -0.38),
                 int(round((i * bar + 2.0 * beat) * sr)), wrap=True)

    # Deep dark cathedral reverb wrapped circularly
    ir = make_cavern_ir(sr, duration_s=3.4, decay_s=2.4, brightness=0.38, predelay_ms=26.0, seed=11)
    out = apply_reverb_loop(buf, ir, wet=0.44)
    out = filt(out, "highpass", 32.0, sr, order=2)
    return remove_dc(out)


def build_bgm_lobby_forge() -> np.ndarray:
    """Warm crackling forge hearth + mellow dark acoustic plucked strings & resonant bass.
    Key: A minor / Dorian, 84 BPM, 16 bars = 45.714 s."""
    sr = BGM_SR
    rng = np.random.default_rng(1002)
    bpm = 84.0
    beat = 60.0 / bpm
    bar = 4.0 * beat
    n_bars = 16
    loop_len = int(round(n_bars * bar * sr))
    buf = np.zeros((loop_len, 2), dtype=np.float64)

    # 1. Warm crackling forge hearth (deep glowing ember rumble + micro crackles)
    t_loop = np.arange(loop_len, dtype=np.float64) / sr
    for ch, ph0 in [(0, 0.0), (1, 2.2)]:
        rumble = periodic_pink(loop_len, sr, rng, lo_hz=45.0, hi_hz=360.0)
        draft = 0.72 + 0.28 * np.sin(2.0 * math.pi * 2.0 * t_loop / (n_bars * bar) + ph0)
        hiss = periodic_pink(loop_len, sr, rng, lo_hz=900.0, hi_hz=4200.0)
        hiss_mod = 0.5 + 0.5 * np.sin(2.0 * math.pi * 4.0 * t_loop / (n_bars * bar) + ph0 * 0.7)
        buf[:, ch] += rumble * draft * 0.20 + hiss * hiss_mod * 0.025

    # Randomized glowing ember crackles
    n_crackles = 120
    for _ in range(n_crackles):
        pos = int(rng.integers(0, loop_len))
        clen = int(rng.uniform(0.004, 0.022) * sr)
        c_nz = filt(rng.standard_normal(clen), "bandpass", (rng.uniform(1800, 3200), rng.uniform(4800, 8800)), sr, order=2)
        c_env = np.exp(-np.arange(clen) / (clen * 0.22))
        c_amp = rng.uniform(0.03, 0.14)
        mix_into(buf, pan_stereo(c_nz * c_env * c_amp, rng.uniform(-0.7, 0.7)), pos, wrap=True)

    # 2. Dark acoustic lute / nylon fingerpicking progression
    prog = [
        [45, 52, 57, 60, 64],  # Am
        [41, 48, 53, 57, 60],  # Fmaj7
        [38, 45, 50, 53, 57],  # Dm
        [40, 47, 52, 56, 59],  # E
        [45, 52, 57, 60, 66],  # Am6 (Dorian amber warmth!)
        [43, 50, 55, 59, 62],  # G
        [41, 48, 53, 57, 64],  # Fmaj7#11/warmth
        [40, 47, 52, 57, 59],  # Esus4
    ]
    # 16 bars: repeat progression with slight upper melodic variation
    arp_order = [0, 2, 3, 2, 4, 2, 3, 1]
    for b_idx in range(n_bars):
        chord = prog[b_idx % len(prog)]
        for step, ci in enumerate(arp_order):
            if b_idx >= 14 and step == 7:
                continue
            midi = chord[ci]
            if b_idx >= 8 and step in (4, 6):
                midi += 12 if midi < 56 else 0
            t_s = b_idx * bar + step * (beat * 0.5) + rng.uniform(-0.008, 0.008)
            vel = 0.28 if step in (0, 4) else 0.18
            pluck = synth_plucked_string(note_hz(midi), 2.4, sr, rng, amp=vel,
                                         damping=0.9960, warmth=0.78, pick_pos=0.28)
            pluck = filt(pluck, "lowpass", 2650.0, sr, order=2)
            mix_into(buf, pan_stereo(pluck, -0.32 + 0.09 * ci), int(round(t_s * sr)), wrap=True)

        # Warm soft upright-style plucked bass on beat 1 (and 3 for movement)
        bass = synth_plucked_string(note_hz(chord[0] - 12 if chord[0] > 42 else chord[0]),
                                    2.8, sr, rng, amp=0.40, damping=0.9972, warmth=0.82)
        mix_into(buf, pan_stereo(bass, -0.08), int(round(b_idx * bar * sr)), wrap=True)
        if b_idx % 2 == 1:
            bass2 = synth_plucked_string(note_hz(chord[1] - 12), 1.8, sr, rng, amp=0.25,
                                         damping=0.9965, warmth=0.80)
            mix_into(buf, pan_stereo(bass2, 0.05), int(round((b_idx * bar + 2.5 * beat) * sr)), wrap=True)

    # 3. Soft warm dark cello sanctuary pad swelling underneath
    pad_chords = [(0, 45, 52), (4, 41, 48), (8, 45, 54), (12, 40, 47)]
    for b_start, m1, m2 in pad_chords:
        dur = 4.0 * bar + 0.8
        s1 = synth_bowed_string(note_hz(m1), dur, sr, rng, amp=0.14, bright=0.18, att_s=1.1, rel_s=1.2)
        s2 = synth_bowed_string(note_hz(m2), dur, sr, rng, amp=0.11, bright=0.24, att_s=1.2, rel_s=1.2)
        mix_into(buf, pan_stereo(s1, -0.35), int(round(b_start * bar * sr)), wrap=True)
        mix_into(buf, pan_stereo(s2, 0.35), int(round(b_start * bar * sr)), wrap=True)

    # 4. Sparse cozy-melancholic bell chime + very soft distant forge anvil tap
    sanctuary_notes = [(1.0, 72), (3.5, 69), (5.0, 76), (7.5, 71),
                       (9.0, 72), (10.5, 74), (12.0, 76), (14.5, 71)]
    for b_pos, midi in sanctuary_notes:
        ch = synth_celesta(note_hz(midi), 2.8, sr, rng, amp=0.16, music_box=False)
        mix_into(buf, ch, int(round(b_pos * bar * sr)), wrap=True)

    # Faint distant smithing tap in the forge alcove (bars 3, 11)
    for b_pos in [3.75, 11.75]:
        anv_n = int(1.1 * sr)
        tt = np.arange(anv_n, dtype=np.float64) / sr
        anv = (np.sin(2 * math.pi * 1140 * tt) * np.exp(-tt / 0.38)
               + 0.4 * np.sin(2 * math.pi * 1890 * tt) * np.exp(-tt / 0.22)
               + 0.2 * np.sin(2 * math.pi * 2760 * tt) * np.exp(-tt / 0.14))
        anv *= np.clip(tt / 0.002, 0.0, 1.0) * 0.045
        mix_into(buf, pan_stereo(anv, -0.62), int(round(b_pos * bar * sr)), wrap=True)

    ir = make_cavern_ir(sr, duration_s=2.4, decay_s=1.55, brightness=0.36, predelay_ms=16.0, seed=22)
    out = apply_reverb_loop(buf, ir, wet=0.34)
    out = filt(out, "highpass", 34.0, sr, order=2)
    return remove_dc(out)


def build_bgm_dungeon_combat() -> np.ndarray:
    """Tense driving subterranean taiko/frame-drum groove, bowed low strings, crystal chimes.
    Key: C minor / Phrygian dominant, 124 BPM, 24 bars = 46.452 s."""
    sr = BGM_SR
    rng = np.random.default_rng(1003)
    bpm = 124.0
    beat = 60.0 / bpm
    bar = 4.0 * beat
    n_bars = 24
    loop_len = int(round(n_bars * bar * sr))
    buf = np.zeros((loop_len, 2), dtype=np.float64)

    # 1. Driving taiko / frame-drum percussion groove
    for b_idx in range(n_bars):
        # Section intensity: A (0-7), B (8-15), C climax (16-23)
        intense = 1.0 if b_idx >= 16 else (0.85 if b_idx >= 8 else 0.72)
        base_t = b_idx * bar
        # Deep taiko hits (beat 0, 1.5, 2.5 in classic roguelike drive)
        hits = [(0.0, 62.0, 0.56, 0.45), (1.5, 72.0, 0.34, 0.65),
                (2.5, 65.0, 0.42, 0.52), (3.5, 86.0, 0.28, 0.72)]
        if b_idx % 4 == 3:
            hits.append((3.0, 74.0, 0.38, 0.68))
            hits.append((3.75, 92.0, 0.32, 0.78))
        for off, freq, vel, hard in hits:
            drum = synth_taiko_drum(freq, 0.62, sr, rng, amp=vel * intense * 1.15, hardness=hard)
            mix_into(buf, pan_stereo(drum, rng.uniform(-0.18, 0.18)),
                     int(round((base_t + off * beat) * sr)), wrap=True)

        # Crisp subterranean hand-drum / metallic chain 16th-note pulse
        for s16 in range(16):
            if s16 % 4 == 0:
                sh_amp = 0.075 * intense
            elif s16 % 2 == 0:
                sh_amp = 0.048 * intense
            else:
                sh_amp = 0.028 * intense if b_idx >= 8 else 0.0
            if sh_amp > 0:
                sh = synth_metal_shaker(0.065, sr, rng, amp=sh_amp,
                                        freq_lo=3600.0 if s16 % 4 == 0 else 5000.0, freq_hi=10800.0)
                mix_into(buf, pan_stereo(sh, -0.35 if s16 % 2 == 0 else 0.35),
                         int(round((base_t + s16 * 0.25 * beat) * sr)), wrap=True)

        # Rim/wood/iron frame-drum accent on beats 1 and 3
        if b_idx >= 4:
            for off in (1.0, 3.0):
                rim = synth_taiko_drum(168.0, 0.24, sr, rng, amp=0.22 * intense, hardness=0.88)
                mix_into(buf, pan_stereo(rim, 0.22 if off == 1.0 else -0.22),
                         int(round((base_t + off * beat) * sr)), wrap=True)

    # 2. Bowed low-string spiccato/marcato 8th-note ostinato (Phrygian grit!)
    riff_a = [36, 36, 43, 36, 39, 36, 37, 36]  # C2, G2, Eb2, Db2
    riff_b = [37, 37, 44, 37, 41, 40, 39, 36]  # Db Phrygian tension
    riff_c = [36, 43, 44, 43, 39, 43, 41, 37]  # Urgent climb
    for b_idx in range(n_bars):
        if b_idx < 8:
            riff = riff_a if (b_idx % 4 != 3) else riff_b
        elif b_idx < 16:
            riff = riff_b if (b_idx % 2 == 1) else riff_a
        else:
            riff = riff_c if (b_idx % 2 == 0) else riff_b
        for e_idx, midi in enumerate(riff):
            accent = 1.15 if e_idx in (0, 3, 6) else 0.78
            bow = synth_bowed_string(note_hz(midi), beat * 0.56, sr, rng,
                                     amp=0.34 * accent, bright=0.38 if b_idx >= 16 else 0.28,
                                     att_s=0.032, rel_s=0.10, vib_depth=0.001, harmonics=14)
            mix_into(buf, pan_stereo(bow, -0.28 + 0.08 * (e_idx % 4)),
                     int(round((b_idx * bar + e_idx * 0.5 * beat) * sr)), wrap=True)

    # 3. Dark horn swells anchoring phrases
    horn_entries = [(0, 36, 3.5), (4, 37, 3.0), (8, 36, 3.5), (12, 43, 2.5),
                    (16, 36, 3.5), (20, 39, 2.5), (22, 37, 2.5)]
    for b_start, midi, beats_dur in horn_entries:
        h = synth_brass_horn(note_hz(midi), beats_dur * beat, sr, rng, amp=0.26, grit=0.45)
        mix_into(buf, pan_stereo(h, 0.0), int(round(b_start * bar * sr)), wrap=True)

    # 4. Eerie mid viola/cello melody (bars 8-23)
    mel_notes = [
        (8.0, 60, 1.5), (8.375, 63, 1.0), (8.75, 64, 1.2), (9.0, 61, 2.0), (9.5, 60, 1.5),
        (10.0, 67, 1.5), (10.5, 64, 1.0), (10.75, 63, 1.0), (11.0, 61, 2.5),
        (12.0, 60, 1.5), (12.5, 67, 1.5), (13.0, 68, 2.0), (13.5, 67, 1.5),
        (14.0, 64, 1.5), (14.5, 63, 1.5), (15.0, 61, 2.5),
        (16.0, 72, 1.5), (16.5, 73, 1.0), (16.75, 72, 1.0), (17.0, 68, 1.5), (17.5, 67, 1.5),
        (18.0, 70, 1.5), (18.5, 68, 1.2), (19.0, 64, 2.0), (19.5, 61, 1.5),
        (20.0, 67, 1.5), (20.5, 68, 1.2), (21.0, 73, 2.0), (21.5, 72, 1.5),
        (22.0, 68, 1.5), (22.5, 64, 1.5), (23.0, 61, 2.0), (23.5, 60, 1.5),
    ]
    for b_pos, midi, dur_b in mel_notes:
        v = synth_string_section(note_hz(midi), dur_b * beat, sr, rng, amp=0.27,
                                 bright=0.38, att_s=0.085, rel_s=0.24, spread=0.45)
        mix_into(buf, v, int(round(b_pos * bar * sr)), wrap=True)

    # 5. Eerie subterranean crystal chimes echoing in ping-pong delay
    chime_buf = np.zeros_like(buf)
    crystal_hits = [
        (0.5, 72), (1.75, 79), (2.25, 75), (3.5, 73),
        (5.25, 80), (6.5, 76), (7.25, 73),
        (9.5, 84), (11.25, 79), (13.75, 85), (15.0, 79),
        (17.25, 84), (19.5, 80), (21.25, 85), (23.25, 79),
    ]
    for b_pos, midi in crystal_hits:
        ch = synth_crystal_chime(note_hz(midi), 2.1, sr, rng, amp=0.17)
        mix_into(chime_buf, ch, int(round(b_pos * bar * sr)), wrap=True)
    chime_del = apply_delay_loop(chime_buf, delay_s=0.75 * beat, feedback=0.42, sr=sr, wet=0.52, ping_pong=True)
    buf += chime_del

    # Subtle ambient cave bed
    bed = periodic_pink(loop_len, sr, rng, lo_hz=90.0, hi_hz=950.0)
    buf += np.stack([bed, np.roll(bed, int(0.03 * sr))], axis=1) * 0.055

    ir = make_cavern_ir(sr, duration_s=2.0, decay_s=1.25, brightness=0.48, predelay_ms=14.0, seed=33)
    out = apply_reverb_loop(buf, ir, wet=0.25)
    out = filt(out, "highpass", 30.0, sr, order=2)
    return remove_dc(out)


def build_bgm_boss_hombre_vacio() -> np.ndarray:
    """Epic ominous boss theme for El Hombre Vacío!
    Key: D minor / Locrian-Phrygian dissonance, 138 BPM, 24 bars = 41.739 s."""
    sr = BGM_SR
    rng = np.random.default_rng(1004)
    bpm = 138.0
    beat = 60.0 / bpm
    bar = 4.0 * beat
    n_bars = 24
    loop_len = int(round(n_bars * bar * sr))
    buf = np.zeros((loop_len, 2), dtype=np.float64)

    # 1. Pounding war percussion + rattling iron anvil strikes
    for b_idx in range(n_bars):
        base_t = b_idx * bar
        climax = 1.08 if b_idx >= 16 else (0.94 if b_idx >= 8 else 0.82)
        # Dramatic half-beat breath right before drop at bar 16
        if b_idx == 15:
            hits = [(0.0, 54.0, 0.72, 0.70), (1.0, 62.0, 0.56, 0.65),
                    (2.0, 50.0, 0.80, 0.75)]
        else:
            hits = [(0.0, 52.0, 0.68, 0.65), (0.75, 68.0, 0.34, 0.80),
                    (1.5, 58.0, 0.52, 0.70), (2.0, 54.0, 0.58, 0.62),
                    (2.75, 74.0, 0.38, 0.82), (3.5, 62.0, 0.48, 0.72)]
            if b_idx >= 8:
                hits.extend([(1.0, 82.0, 0.30, 0.88), (3.0, 82.0, 0.36, 0.90)])
            if b_idx >= 16 and b_idx % 2 == 1:
                hits.extend([(3.25, 92.0, 0.32, 0.85), (3.75, 102.0, 0.40, 0.90)])

        for off, freq, vel, hard in hits:
            drum = synth_taiko_drum(freq, 0.65, sr, rng, amp=vel * climax, hardness=hard)
            mix_into(buf, pan_stereo(drum, rng.uniform(-0.22, 0.22)),
                     int(round((base_t + off * beat) * sr)), wrap=True)

        # Clanking void-chain / anvil strike on bars 8-23
        if b_idx >= 8 and b_idx != 15:
            for off in (1.0, 3.0):
                t_anv = np.arange(int(0.45 * sr), dtype=np.float64) / sr
                clang = (np.sin(2 * math.pi * 622.0 * t_anv) * np.exp(-t_anv / 0.16) * 0.45
                         + np.sin(2 * math.pi * 1185.0 * t_anv) * np.exp(-t_anv / 0.10) * 0.35
                         + filt(rng.standard_normal(len(t_anv)), "bandpass", (1800, 6500), sr, order=2)
                         * np.exp(-t_anv / 0.02) * 0.55)
                mix_into(buf, pan_stereo(clang * 0.22 * climax, 0.52 if off == 1.0 else -0.52),
                         int(round((base_t + off * beat) * sr)), wrap=True)

        # 16th-note iron shaker rush (tightened under heavy taiko & choir)
        if b_idx != 15:
            for s16 in range(16):
                a = (0.082 if s16 % 4 == 0 else (0.052 if s16 % 2 == 0 else 0.032)) * climax
                sh = synth_metal_shaker(0.055, sr, rng, amp=a, freq_lo=3200.0, freq_hi=10500.0)
                mix_into(buf, pan_stereo(sh, -0.45 + 0.9 * (s16 % 2)),
                         int(round((base_t + s16 * 0.25 * beat) * sr)), wrap=True)

    # 2. Aggressive orchestral cello / low brass 8th-note boss ostinato (Locrian/Phrygian D)
    ost_a = [38, 38, 39, 38, 44, 43, 41, 39]  # D-D-Eb-D-Ab-G-F-Eb (tritone menace!)
    ost_b = [38, 38, 37, 38, 41, 40, 39, 37]  # C#-Eb chromatic dread
    for b_idx in range(n_bars):
        if b_idx == 15:
            # Sustained ominous drop chord at bar 15
            br = synth_brass_horn(note_hz(26), 2.5 * beat, sr, rng, amp=0.52, grit=0.72)
            mix_into(buf, pan_stereo(br, 0.0), int(round(b_idx * bar * sr)), wrap=True)
            continue
        pat = ost_b if (b_idx % 4 == 3 or (b_idx >= 16 and b_idx % 2 == 1)) else ost_a
        for e_idx, midi in enumerate(pat):
            acc = 1.18 if e_idx in (0, 4) else 0.85
            # Deep velvety cello-section punch + gritty low brass foundation
            c1 = synth_bowed_string(note_hz(midi), beat * 0.56, sr, rng, amp=0.38 * acc,
                                    bright=0.42 if b_idx >= 8 else 0.30,
                                    att_s=0.028, rel_s=0.09, vib_depth=0.001, harmonics=14)
            c2 = synth_brass_horn(note_hz(midi - 12 if midi >= 38 else midi), beat * 0.50, sr, rng,
                                  amp=0.18 * acc, grit=0.48)
            mix_into(buf, pan_stereo(c1, -0.32 if e_idx % 2 == 0 else 0.32),
                     int(round((b_idx * bar + e_idx * 0.5 * beat) * sr)), wrap=True)
            mix_into(buf, pan_stereo(c2, 0.0),
                     int(round((b_idx * bar + e_idx * 0.5 * beat) * sr)), wrap=True)

    # 3. Haunting dissonant dark choir-pad climax (tritone & minor-second dread!)
    choir_prog = [
        (0,  [50, 56, 62], "oo", 0.44),       # D + Ab tritone
        (4,  [51, 57, 63], "oo", 0.48),       # Eb + A
        (8,  [50, 56, 61, 65], "ah", 0.62),   # D Locrian/minor cluster
        (12, [53, 59, 64], "eh", 0.68),       # F + B tension
        (16, [50, 56, 62, 63], "ah", 0.78),   # FULL El Hombre Vacío climax!
        (20, [49, 55, 61, 65], "ah", 0.74),   # C# dim + F looming back to bar 1
    ]
    for b_start, midis, vowel, vel in choir_prog:
        dur = 4.0 * bar + 0.9
        ch = synth_dark_choir([note_hz(m) for m in midis], dur, sr, rng,
                              amp=vel, vowel=vowel, att_s=0.65, rel_s=0.95)
        mix_into(buf, ch, int(round(b_start * bar * sr)), wrap=True)

    # 4. Screaming/eerie high bowed ponticello harmonic shriek & void sub-drone
    shriek_pts = [(2.0, 80, 2.0), (6.0, 81, 2.0), (10.0, 86, 2.5),
                  (14.0, 87, 1.8), (18.0, 89, 2.5), (22.0, 85, 2.0)]
    for b_pos, midi, dur_b in shriek_pts:
        sh = synth_bowed_string(note_hz(midi), dur_b * bar * 0.4, sr, rng,
                                amp=0.11, bright=0.95, att_s=0.45, rel_s=0.7, vib_hz=5.9)
        sh = filt(sh, "highpass", 650.0, sr, order=2)
        mix_into(buf, pan_stereo(sh, 0.58 if int(b_pos) % 4 == 2 else -0.58),
                 int(round(b_pos * bar * sr)), wrap=True)

    # 5. Deep hollow doom bell marking bars 0, 8, 16
    for b_pos in (0, 8, 16):
        bn = int(3.8 * sr)
        tt = np.arange(bn, dtype=np.float64) / sr
        f0 = note_hz(38)  # D2
        bell = np.zeros(bn)
        for ratio, a, d in [(0.5, 0.65, 2.6), (1.0, 0.9, 2.2), (1.183, 0.55, 1.5),
                            (1.506, 0.42, 1.2), (2.0, 0.35, 1.0), (2.76, 0.22, 0.65)]:
            bell += a * np.sin(2 * math.pi * f0 * ratio * tt) * np.exp(-tt / d)
        bell *= np.clip(tt / 0.004, 0.0, 1.0) * 0.38
        mix_into(buf, pan_stereo(bell, 0.0), int(round(b_pos * bar * sr)), wrap=True)

    # Massive cathedral reverb circularly wrapped
    ir = make_cavern_ir(sr, duration_s=2.6, decay_s=1.7, brightness=0.46, predelay_ms=18.0, seed=44)
    out = apply_reverb_loop(buf, ir, wet=0.30)
    out = filt(out, "highpass", 28.0, sr, order=2)
    return remove_dc(out)


# ---------------------------------------------------------------------------
# 26 Punchy Tactile Combat & World SFX (44.1 kHz 16-bit WAV)
# ---------------------------------------------------------------------------

def _reverb_sfx(dry: np.ndarray, decay_s: float = 0.7, dur_s: float = 1.0,
                wet: float = 0.22, bright: float = 0.42, seed: int = 7) -> np.ndarray:
    ir = make_cavern_ir(SFX_SR, duration_s=dur_s, decay_s=decay_s,
                        brightness=bright, predelay_ms=10.0, seed=seed)
    return apply_reverb_linear(dry, ir, wet=wet)


def build_sfx_pistola() -> np.ndarray:
    """Crisp brass revolver crack with metallic hammer click & stone slapback."""
    sr = SFX_SR
    rng = np.random.default_rng(2001)
    n = int(0.32 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Sharp gunpowder crack transient
    crack = filt(rng.standard_normal(n), "bandpass", (900.0, 11000.0), sr, order=3) * np.exp(-t / 0.014)
    # Punchy mid-bass chest thump
    f = 62.0 + 230.0 * np.exp(-t / 0.018)
    body = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.045)
    # Brass cylinder / barrel ping
    brass = (np.sin(2 * math.pi * 2480 * t) * np.exp(-t / 0.032) * 0.25
             + np.sin(2 * math.pi * 4120 * t) * np.exp(-t / 0.020) * 0.16)
    # Tiny chamber echo slap at 62 ms
    mono = crack * 0.92 + body * 0.78 + brass * 0.45
    slap = np.zeros(n)
    d = int(0.062 * sr)
    slap[d:] = filt(mono[:-d], "bandpass", (450.0, 3200.0), sr, order=2) * 0.24
    st = pan_stereo(soft_sat(mono, 2.2), 0.0) + pan_stereo(slap, 0.28)
    st = fade_edges(st, 0.2, 22.0, sr)
    return remove_dc(st)


def build_sfx_escopeta() -> np.ndarray:
    """Booming heavy copper shotgun blast with wide cavern roar & shell rattle."""
    sr = SFX_SR
    rng = np.random.default_rng(2002)
    n = int(0.55 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Huge initial blast
    crack = filt(rng.standard_normal(n), "bandpass", (320.0, 9500.0), sr, order=2) * np.exp(-t / 0.038)
    roar = filt(pink_noise(n, rng), "bandpass", (180.0, 2600.0), sr, order=2) * np.exp(-t / 0.13)
    # Massive sub punch
    f = 38.0 + 185.0 * np.exp(-t / 0.026)
    sub = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.095)
    # Copper barrel resonant ring
    ring = (np.sin(2 * math.pi * 530 * t) * np.exp(-t / 0.08) * 0.24
            + np.sin(2 * math.pi * 1140 * t) * np.exp(-t / 0.05) * 0.15)
    mono = soft_sat(crack * 0.95 + roar * 0.65 + sub * 1.05 + ring * 0.45, 2.4)
    # Tiny distant copper shell clink on stone
    c_idx = int(0.24 * sr)
    ct = np.arange(n - c_idx) / sr
    shell = (np.sin(2 * math.pi * 3150 * ct) * np.exp(-ct / 0.022)
             + 0.6 * np.sin(2 * math.pi * 4890 * ct) * np.exp(-ct / 0.015)) * 0.10
    st = pan_stereo(mono, 0.0)
    st[c_idx:] += pan_stereo(shell, 0.36)
    out = _reverb_sfx(st, decay_s=0.52, dur_s=0.72, wet=0.22, bright=0.38, seed=202)[:int(0.68 * sr)]
    return remove_dc(fade_edges(out, 0.2, 40.0, sr))


def build_sfx_rifle() -> np.ndarray:
    """Snappy crystalline arcane burst."""
    sr = SFX_SR
    rng = np.random.default_rng(2003)
    n = int(0.32 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Whip-crack transient
    snap = filt(rng.standard_normal(n), "bandpass", (1800.0, 11500.0), sr, order=3) * np.exp(-t / 0.011)
    # Tight impulse punch
    f_body = 92.0 + 360.0 * np.exp(-t / 0.014)
    body = np.sin(2 * math.pi * np.cumsum(f_body) / sr) * np.exp(-t / 0.042)
    # Crystalline arcane chirp (smooth FM bell sweep, NOT harsh square beep)
    f_cryst = 960.0 + 2150.0 * np.exp(-t / 0.045)
    ph = 2 * math.pi * np.cumsum(f_cryst) / sr
    cryst = (np.sin(ph + 0.8 * np.sin(2.41 * ph) * np.exp(-t / 0.05)) * np.exp(-t / 0.09)
             + 0.35 * np.sin(2 * math.pi * 2480 * t) * np.exp(-t / 0.11))
    mono = soft_sat(snap * 0.78 + body * 0.72 + cryst * 0.52, 1.8)
    out = _reverb_sfx(pan_stereo(mono, 0.0), decay_s=0.34, dur_s=0.45, wet=0.18, bright=0.68, seed=203)[:int(0.38 * sr)]
    return remove_dc(fade_edges(out, 0.2, 24.0, sr))


def build_sfx_baculo() -> np.ndarray:
    """Whooshing volcanic fireball launch with ember crackle."""
    sr = SFX_SR
    rng = np.random.default_rng(2004)
    n = int(0.62 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Ignite flare
    ign = filt(rng.standard_normal(n), "bandpass", (600.0, 4800.0), sr, order=2) * np.exp(-t / 0.04) * 0.75
    # Roaring flame whoosh sweep
    nz = pink_noise(n, rng)
    fc = 320.0 + 1650.0 * np.exp(-((t - 0.11) / 0.14) ** 2)
    whoosh = time_varying_svf(nz, fc, q=1.35, sr=sr, mode="bp")
    whoosh *= np.clip(t / 0.028, 0.0, 1.0) * np.exp(-t / 0.22) * 1.15
    # Magma bass bloom
    f_low = 48.0 + 88.0 * np.exp(-t / 0.09)
    bloom = np.sin(2 * math.pi * np.cumsum(f_low) / sr) * np.clip(t / 0.015, 0.0, 1.0) * np.exp(-t / 0.17) * 0.78
    # Ember pops
    embers = np.zeros(n)
    for _ in range(18):
        pos = int(rng.uniform(0.05, 0.45) * sr)
        ml = int(rng.uniform(0.005, 0.016) * sr)
        if pos + ml < n:
            eb = filt(rng.standard_normal(ml), "bandpass", (2200.0, 7500.0), sr, order=2)
            embers[pos:pos + ml] += eb * np.exp(-np.arange(ml) / (ml * 0.25)) * rng.uniform(0.12, 0.32)
    st = pan_stereo(soft_sat(ign + whoosh + bloom, 1.65), 0.0) + pan_stereo(embers, 0.15)
    out = _reverb_sfx(st, decay_s=0.48, dur_s=0.65, wet=0.20, bright=0.42, seed=204)[:int(0.68 * sr)]
    return remove_dc(fade_edges(out, 1.0, 45.0, sr))


def build_sfx_ballesta() -> np.ndarray:
    """Taut mechanical bowstring twang + bolt zip."""
    sr = SFX_SR
    rng = np.random.default_rng(2005)
    n = int(0.40 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Trigger iron latch clack
    latch = filt(rng.standard_normal(n), "bandpass", (2200.0, 7200.0), sr, order=3) * np.exp(-t / 0.0045) * 0.85
    # Heavy bowstring twang (Karplus-Strong low-mid)
    twang = synth_plucked_string(148.0, 0.42, sr, rng, amp=0.9, damping=0.992, warmth=0.35, pick_pos=0.14)
    # Pitch sag modulation of taut steel/sinew cable
    f_wire = 142.0 + 38.0 * np.exp(-t / 0.055)
    wire = np.sin(2 * math.pi * np.cumsum(f_wire) / sr) * np.exp(-t / 0.11) * 0.45
    # Wooden stock thud
    wood = np.sin(2 * math.pi * 240 * t) * np.exp(-t / 0.025) * 0.45
    # Aerodynamic bolt zip sweeping fast
    zip_nz = rng.standard_normal(n)
    fc_zip = 1600.0 + 3800.0 * np.exp(-t / 0.065)
    zip_s = time_varying_svf(zip_nz, fc_zip, q=3.2, sr=sr, mode="bp")
    zip_s *= np.clip((t - 0.012) / 0.015, 0.0, 1.0) * np.exp(-np.maximum(0, t - 0.012) / 0.085) * 0.55
    mono = soft_sat(latch + twang[:n] * 0.72 + wire + wood + zip_s, 1.75)
    return remove_dc(fade_edges(pan_stereo(mono, 0.0), 0.3, 28.0, sr))


def build_sfx_canon() -> np.ndarray:
    """Deep resonant metallic echo thump."""
    sr = SFX_SR
    rng = np.random.default_rng(2006)
    n = int(0.85 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Monumental cannon sub thump
    f = 33.0 + 115.0 * np.exp(-t / 0.045)
    sub = np.sin(2 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.24)
    # Cast-iron tube resonant bell modes
    iron = (np.sin(2 * math.pi * 218 * t) * np.exp(-t / 0.22) * 0.34
            + np.sin(2 * math.pi * 388 * t) * np.exp(-t / 0.14) * 0.22
            + np.sin(2 * math.pi * 612 * t) * np.exp(-t / 0.09) * 0.14)
    # Heavy muted blast dust
    blast = filt(pink_noise(n, rng), "lowpass", 1600.0, sr, order=3) * np.exp(-t / 0.14) * 0.85
    crack = filt(rng.standard_normal(n), "bandpass", (500.0, 4200.0), sr, order=2) * np.exp(-t / 0.022) * 0.65
    mono = soft_sat(sub * 1.15 + iron + blast + crack, 2.15)
    out = _reverb_sfx(pan_stereo(mono, 0.0), decay_s=0.78, dur_s=1.05, wet=0.30, bright=0.30, seed=206)[:int(0.95 * sr)]
    return remove_dc(fade_edges(out, 0.4, 55.0, sr))


def build_sfx_revolver_vacio() -> np.ndarray:
    """Haunting bassy void-crescent discharge for the boss legendary drop!"""
    sr = SFX_SR
    rng = np.random.default_rng(2007)
    n = int(0.70 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Brief vacuum inhale (0..45ms) before devastating discharge
    inh = filt(pink_noise(n, rng), "bandpass", (250.0, 1400.0), sr, order=2)
    inh_env = np.where(t < 0.048, (t / 0.048) ** 2.2, 0.0)
    t2 = np.maximum(0.0, t - 0.045)
    active = (t >= 0.045).astype(np.float64)
    # Colossal void sub drop
    f_sub = 29.0 + 148.0 * np.exp(-t2 / 0.055)
    sub = np.sin(2 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t2 / 0.23) * active
    # Dark FM hollow crescent shriek-ring
    f_ring = 311.0 * (1.0 - 0.25 * np.clip(t2 / 0.55, 0.0, 1.0))
    ph = 2 * math.pi * np.cumsum(f_ring) / sr
    ring = (np.sin(ph + 1.4 * np.sin(1.414 * ph) * np.exp(-t2 / 0.22)) * np.exp(-t2 / 0.26)
            + 0.35 * np.sin(2 * math.pi * 440.0 * t2) * np.exp(-t2 / 0.16)) * active
    # Crisp dark fracture snap
    snap = filt(rng.standard_normal(n), "bandpass", (700.0, 6200.0), sr, order=2) * np.exp(-t2 / 0.022) * active
    left = inh * inh_env * 0.45 + sub * 1.1 + ring * 0.42 + snap * 0.72
    right = inh * inh_env * 0.45 + sub * 1.1 + np.roll(ring, int(0.008 * sr)) * 0.42 + snap * 0.68
    st = soft_sat(np.stack([left, right], axis=1), 1.95)
    out = _reverb_sfx(st, decay_s=0.68, dur_s=0.88, wet=0.28, bright=0.38, seed=207)[:int(0.78 * sr)]
    return remove_dc(fade_edges(out, 2.0, 50.0, sr))


def build_sfx_dodge() -> np.ndarray:
    """Crisp cloak dash whoosh."""
    sr = SFX_SR
    rng = np.random.default_rng(2008)
    n = int(0.30 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    nz = pink_noise(n, rng)
    fc = 420.0 + 1750.0 * np.sin(math.pi * np.clip(t / 0.26, 0.0, 1.0)) ** 1.4
    whoosh = time_varying_svf(nz, fc, q=1.5, sr=sr, mode="bp")
    cloth = filt(rng.standard_normal(n), "bandpass", (1600.0, 6200.0), sr, order=2) * 0.35
    env = np.sin(math.pi * np.clip(t / 0.28, 0.0, 1.0)) ** 1.65
    # Subtle boot push-off scuff
    scuff = filt(rng.standard_normal(n), "bandpass", (320.0, 1200.0), sr, order=2) * np.exp(-t / 0.028) * 0.38
    mono = (whoosh + cloth) * env + scuff
    pan = np.linspace(-0.35, 0.35, n)
    st = np.stack([mono * np.cos((pan + 1) * math.pi / 4), mono * np.sin((pan + 1) * math.pi / 4)], axis=1)
    return remove_dc(fade_edges(st, 2.0, 26.0, sr))


def build_sfx_shield_hit() -> np.ndarray:
    """Crystalline ward deflect ring."""
    sr = SFX_SR
    rng = np.random.default_rng(2009)
    n = int(0.38 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    click = filt(rng.standard_normal(n), "bandpass", (2800.0, 9200.0), sr, order=3) * np.exp(-t / 0.006) * 0.65
    # Sparkling ward chord (E5, B5, F#6) with slight shimmer beating
    freqs = [(659.25, 0.55, 0.19), (987.77, 0.42, 0.16), (1479.98, 0.30, 0.13), (2217.46, 0.18, 0.09)]
    l = click.copy()
    r = click.copy()
    for f, a, d in freqs:
        l += a * np.sin(2 * math.pi * f * t) * np.exp(-t / d)
        r += a * np.sin(2 * math.pi * (f * 1.005) * t + 0.4) * np.exp(-t / d)
    out = _reverb_sfx(np.stack([l, r], axis=1) * 0.65, decay_s=0.38, dur_s=0.45, wet=0.26, bright=0.72, seed=209)[:int(0.42 * sr)]
    return remove_dc(fade_edges(out, 0.5, 32.0, sr))


def build_sfx_shield_break() -> np.ndarray:
    """Shattering glass/ward alarm!"""
    sr = SFX_SR
    rng = np.random.default_rng(2010)
    n = int(0.72 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Jagged crack transient
    crack = filt(rng.standard_normal(n), "bandpass", (1200.0, 10500.0), sr, order=2) * np.exp(-t / 0.024)
    buf += pan_stereo(crack * 0.85, 0.0)
    # 16 cascading glass shards
    for i in range(16):
        pos = int((0.008 + i * 0.024 + rng.uniform(0.0, 0.02)) * sr)
        ml = int(rng.uniform(0.06, 0.18) * sr)
        if pos >= n:
            continue
        ml = min(ml, n - pos)
        st = np.arange(ml) / sr
        f = rng.uniform(2200.0, 7400.0) * (1.0 - 0.18 * (i / 16.0))
        shard = (np.sin(2 * math.pi * f * st) * 0.6 + np.sin(2 * math.pi * f * 1.72 * st) * 0.35)
        shard *= np.exp(-st / rng.uniform(0.025, 0.075))
        buf[pos:pos + ml] += pan_stereo(shard * rng.uniform(0.18, 0.42), rng.uniform(-0.85, 0.85))
    # Descending hollow ward-collapse alert tone (smooth, dramatic, NOT 8-bit)
    f_alarm = 210.0 + 620.0 * np.exp(-t / 0.18)
    ph = 2 * math.pi * np.cumsum(f_alarm) / sr
    alarm = (np.sin(ph) * 0.55 + np.sin(1.498 * ph) * 0.25) * np.exp(-t / 0.26)
    sub = np.sin(2 * math.pi * 88 * t) * np.exp(-t / 0.18) * 0.55
    buf += pan_stereo(soft_sat(alarm + sub, 1.7) * 0.52, 0.0)
    out = _reverb_sfx(buf, decay_s=0.48, dur_s=0.65, wet=0.26, bright=0.68, seed=210)[:int(0.75 * sr)]
    return remove_dc(fade_edges(out, 0.5, 45.0, sr))


def build_sfx_shield_regen() -> np.ndarray:
    """Rising warm arcane shield recharge hum + full lock-in crystal chime."""
    sr = SFX_SR
    rng = np.random.default_rng(2011)
    n = int(0.84 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Rising warm chord glide
    rise = np.clip(t / 0.56, 0.0, 1.0) ** 1.35
    f1 = 220.0 + 220.0 * rise
    f2 = 330.0 + 330.0 * rise
    ph1 = 2 * math.pi * np.cumsum(f1) / sr
    ph2 = 2 * math.pi * np.cumsum(f2) / sr
    hum_l = (np.sin(ph1) * 0.45 + 0.25 * np.sin(2 * ph1) + 0.30 * np.sin(ph2))
    hum_r = (np.sin(ph1 * 1.004) * 0.45 + 0.25 * np.sin(2 * ph1 * 1.002) + 0.30 * np.sin(ph2 * 0.996))
    hum_env = np.sin(math.pi * np.clip(t / 0.62, 0.0, 1.0)) ** 1.2
    hum = np.stack([hum_l, hum_r], axis=1) * hum_env[:, None] * 0.52
    # Warm resonant filter shimmer
    sh = time_varying_svf(pink_noise(n, rng), 420.0 + 2800.0 * rise, q=2.5, sr=sr, mode="bp") * hum_env * 0.22
    # Full-ward crystal lock-in chime at 0.52s
    lock_i = int(0.52 * sr)
    lt = np.arange(n - lock_i) / sr
    lock = (synth_crystal_chime(880.0, len(lt) / sr, sr, rng, amp=0.58)
            + synth_crystal_chime(1318.5, len(lt) / sr, sr, rng, amp=0.38))
    buf = hum + pan_stereo(sh, 0.0)
    lock_len = min(len(lock), n - lock_i)
    buf[lock_i:lock_i + lock_len] += lock[:lock_len]
    out = _reverb_sfx(buf, decay_s=0.45, dur_s=0.55, wet=0.28, bright=0.62, seed=211)[:int(0.86 * sr)]
    return remove_dc(fade_edges(out, 12.0, 45.0, sr))


def build_sfx_hp_hit() -> np.ndarray:
    """Visceral dull impact thud."""
    sr = SFX_SR
    rng = np.random.default_rng(2012)
    n = int(0.30 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    f = 42.0 + 128.0 * np.exp(-t / 0.025)
    thud = np.sin(2 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.075)
    crunch = filt(pink_noise(n, rng), "bandpass", (240.0, 1450.0), sr, order=2) * np.exp(-t / 0.032)
    snap = filt(rng.standard_normal(n), "bandpass", (900.0, 3200.0), sr, order=3) * np.exp(-t / 0.008) * 0.45
    mono = soft_sat(thud * 1.15 + crunch * 0.65 + snap, 2.2)
    return remove_dc(fade_edges(pan_stereo(mono, 0.0), 0.3, 25.0, sr))


def build_sfx_player_death() -> np.ndarray:
    """Dramatic low slowing dark cathedral bell toll."""
    sr = SFX_SR
    rng = np.random.default_rng(2013)
    n = int(2.45 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Authentic dark bronze bell slowing slightly as vitality drains
    slow = 1.0 - 0.14 * (t / 2.45) ** 1.3
    f0 = note_hz(38) * slow  # D2 slowing down
    ph = 2 * math.pi * np.cumsum(f0) / sr
    partials = [(0.5, 0.65, 2.1), (1.0, 1.0, 1.9), (1.183, 0.62, 1.35),
                (1.506, 0.42, 1.05), (2.0, 0.38, 0.85), (2.76, 0.24, 0.55), (4.07, 0.11, 0.25)]
    l = np.zeros(n)
    r = np.zeros(n)
    for ratio, a, d in partials:
        env = np.exp(-t / d) * np.clip(t / 0.005, 0.0, 1.0)
        l += a * np.sin(ratio * ph) * env
        r += a * np.sin(ratio * ph * 1.003 + 0.3) * env
    # Heavy clapper strike + somber sub boom
    strike = filt(rng.standard_normal(n), "bandpass", (300.0, 2600.0), sr, order=2) * np.exp(-t / 0.018) * 0.45
    sub = np.sin(2 * math.pi * np.cumsum(32.0 + 50.0 * np.exp(-t / 0.09)) / sr) * np.exp(-t / 0.55) * 0.55
    st = np.stack([l, r], axis=1) * 0.52 + pan_stereo(strike + sub, 0.0)
    out = _reverb_sfx(soft_sat(st, 1.4), decay_s=1.5, dur_s=1.9, wet=0.38, bright=0.28, seed=213)[:int(2.65 * sr)]
    return remove_dc(fade_edges(out, 1.5, 160.0, sr))


def build_sfx_coin() -> np.ndarray:
    """Bright metallic gold clink (double-tap bounce)."""
    sr = SFX_SR
    n = int(0.38 * sr)
    buf = np.zeros((n, 2), dtype=np.float64)
    modes = [(2140.0, 0.55, 0.085), (3510.0, 0.45, 0.072), (5180.0, 0.34, 0.055),
             (6840.0, 0.22, 0.042), (8420.0, 0.14, 0.030)]
    for tap_s, amp, pitch_mul, p in [(0.0, 0.72, 1.0, -0.10), (0.072, 0.50, 1.122, 0.16)]:
        idx = int(tap_s * sr)
        tt = np.arange(n - idx) / sr
        c = np.zeros(len(tt))
        for f, a, d in modes:
            c += a * np.sin(2 * math.pi * f * pitch_mul * tt) * np.exp(-tt / d)
        c *= np.clip(tt / 0.001, 0.0, 1.0)
        buf[idx:] += pan_stereo(c * amp, p)
    out = _reverb_sfx(buf, decay_s=0.22, dur_s=0.30, wet=0.14, bright=0.72, seed=214)[:int(0.40 * sr)]
    return remove_dc(fade_edges(out, 0.2, 28.0, sr))


def build_sfx_chest_open() -> np.ndarray:
    """Heavy wooden lid creak + iron clasp + shimmering treasure chord."""
    sr = SFX_SR
    rng = np.random.default_rng(2015)
    n = int(1.15 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # 1. Iron latch clunk (t=0)
    clunk = (np.sin(2 * math.pi * 240 * t) * np.exp(-t / 0.035) * 0.65
             + np.sin(2 * math.pi * 1240 * t) * np.exp(-t / 0.04) * 0.28
             + filt(rng.standard_normal(n), "bandpass", (800, 3800), sr, order=2) * np.exp(-t / 0.012) * 0.55)
    buf += pan_stereo(clunk, -0.15)
    # 2. Realistic stick-slip wood hinge creak (0.06..0.44s)
    c0, c1 = int(0.06 * sr), int(0.44 * sr)
    tc = np.arange(c1 - c0) / sr
    rate = 42.0 + 38.0 * np.sin(math.pi * tc / tc[-1])
    imp = (np.sin(2 * math.pi * np.cumsum(rate) / sr) > 0.88).astype(np.float64)
    imp = imp * (0.7 + 0.3 * rng.random(len(imp)))
    creak = (bandpass_resonator(imp, 340.0, 6.0, sr) * 1.4
             + bandpass_resonator(imp, 680.0, 8.0, sr) * 1.1
             + bandpass_resonator(imp, 1290.0, 9.0, sr) * 0.6)
    creak *= np.sin(math.pi * np.linspace(0.0, 1.0, len(tc))) ** 1.1
    buf[c0:c1] += pan_stereo(soft_sat(creak * 0.38, 1.5), -0.25)
    # 3. Lid open woody thud at 0.38s
    th_i = int(0.38 * sr)
    tt = np.arange(n - th_i) / sr
    thud = np.sin(2 * math.pi * (88.0 + 60.0 * np.exp(-tt / 0.03)) * tt) * np.exp(-tt / 0.07) * 0.58
    buf[th_i:] += pan_stereo(thud, 0.0)
    # 4. Shimmering golden treasure chord (dark-luminous Dmaj9 harp/celesta)
    for k, (midi, dt) in enumerate([(62, 0.30), (66, 0.37), (69, 0.44), (74, 0.51), (76, 0.59), (81, 0.67)]):
        idx = int(dt * sr)
        tone = synth_celesta(note_hz(midi), 0.9, sr, rng, amp=0.38 - 0.03 * k, music_box=(k >= 3))
        mix_into(buf, tone * pan_stereo(np.ones(tone.shape[0]), -0.45 + 0.18 * k), idx)
    out = _reverb_sfx(buf, decay_s=0.68, dur_s=0.9, wet=0.28, bright=0.62, seed=215)[:int(1.22 * sr)]
    return remove_dc(fade_edges(out, 0.5, 65.0, sr))


def build_sfx_upgrade() -> np.ndarray:
    """Ringing blacksmith anvil hammer strike + spark chime!"""
    sr = SFX_SR
    rng = np.random.default_rng(2016)
    n = int(1.08 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Heavy iron hammer impact
    hit = filt(rng.standard_normal(n), "bandpass", (700.0, 9500.0), sr, order=2) * np.exp(-t / 0.014) * 0.95
    thud = np.sin(2 * math.pi * np.cumsum(62.0 + 135.0 * np.exp(-t / 0.025)) / sr) * np.exp(-t / 0.09) * 0.85
    # Singing steel anvil ring (high-Q harmonic modes!)
    anvil_modes = [(1180.0, 0.55, 0.55), (1845.0, 0.42, 0.42), (2710.0, 0.36, 0.30),
                   (3920.0, 0.24, 0.22), (5240.0, 0.14, 0.15)]
    l = np.zeros(n)
    r = np.zeros(n)
    for f, a, d in anvil_modes:
        env = np.exp(-t / d) * np.clip(t / 0.0015, 0.0, 1.0)
        l += a * np.sin(2 * math.pi * f * t) * env
        r += a * np.sin(2 * math.pi * (f * 1.003) * t + 0.35) * env
    buf += pan_stereo(soft_sat(hit + thud, 1.9) * 0.72, 0.0) + np.stack([l, r], axis=1) * 0.55
    # Sizzling forged sparks scattering
    for _ in range(22):
        pos = int(rng.uniform(0.03, 0.52) * sr)
        ml = int(rng.uniform(0.004, 0.014) * sr)
        if pos + ml < n:
            sp = filt(rng.standard_normal(ml), "bandpass", (3800.0, 10800.0), sr, order=2)
            sp *= np.exp(-np.arange(ml) / (ml * 0.28)) * rng.uniform(0.10, 0.28)
            buf[pos:pos + ml] += pan_stereo(sp, rng.uniform(-0.8, 0.8))
    # Subtle warm forge-upgrade harmonic chime
    for midi, dt in [(69, 0.14), (76, 0.22), (81, 0.30)]:
        ch = synth_celesta(note_hz(midi), 0.8, sr, rng, amp=0.22)
        mix_into(buf, ch, int(dt * sr))
    out = _reverb_sfx(buf, decay_s=0.62, dur_s=0.80, wet=0.24, bright=0.64, seed=216)[:int(1.12 * sr)]
    return remove_dc(fade_edges(out, 0.3, 60.0, sr))


def build_sfx_ult_nilo() -> np.ndarray:
    """Radiant solar time-dilation boom + golden shimmer (Valorant-style cue!)."""
    sr = SFX_SR
    rng = np.random.default_rng(2017)
    n = int(1.62 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Brief reverse-swell intake pulling time taut (0..0.14s)
    t_hit = 0.14
    inh = filt(pink_noise(n, rng), "bandpass", (500.0, 4200.0), sr, order=2)
    inh *= np.where(t < t_hit, (t / t_hit) ** 2.6, 0.0) * 0.72
    t2 = np.maximum(0.0, t - t_hit)
    act = (t >= t_hit).astype(np.float64)
    # Time-dilation sub-drop boom
    f_sub = 33.0 + 130.0 * np.exp(-t2 / 0.11)
    sub = np.sin(2 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t2 / 0.42) * act * 1.15
    # Golden brass/solar radiant chord (D3, A3, F#4, A4, D5)
    choir = synth_dark_choir([note_hz(50), note_hz(57), note_hz(66), note_hz(69)],
                             1.45, sr, rng, amp=0.62, vowel="ah", att_s=0.06, rel_s=0.75)
    # Solar hourglass shimmer cascade
    buf = pan_stereo(inh + sub, 0.0)
    mix_into(buf, choir, int(t_hit * sr))
    for k, midi in enumerate([74, 78, 81, 86, 88, 93]):
        ch = synth_crystal_chime(note_hz(midi), 0.95, sr, rng, amp=0.28)
        mix_into(buf, ch, int((t_hit + k * 0.048) * sr))
    buf = soft_sat(buf, 1.55)
    out = _reverb_sfx(buf, decay_s=0.95, dur_s=1.2, wet=0.34, bright=0.62, seed=217)[:int(1.68 * sr)]
    return remove_dc(fade_edges(out, 2.0, 110.0, sr))


def build_sfx_ult_sera() -> np.ndarray:
    """Razor shadow-dash whoosh + dark silver chime (Valorant-style cue!)."""
    sr = SFX_SR
    rng = np.random.default_rng(2018)
    n = int(1.18 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Metallic blade unsheathe / razor slice
    blade = filt(rng.standard_normal(n), "bandpass", (2800.0, 11500.0), sr, order=3)
    blade *= np.exp(-t / 0.065) * 0.72
    f_slice = 1800.0 + 6200.0 * np.exp(-t / 0.045)
    ring_s = time_varying_svf(rng.standard_normal(n), f_slice, q=6.0, sr=sr, mode="bp") * np.exp(-t / 0.09) * 0.65
    # Twin supersonic shadow-whip pan L->R->L
    nz = pink_noise(n, rng)
    w1 = time_varying_svf(nz, 450.0 + 2600.0 * np.exp(-((t - 0.14) / 0.09) ** 2), q=1.8, sr=sr, mode="bp")
    w1 *= np.exp(-((t - 0.14) / 0.11) ** 2) * 0.95
    p1 = np.linspace(-0.92, 0.92, n)
    whip1 = np.stack([w1 * np.cos((p1 + 1) * math.pi / 4), w1 * np.sin((p1 + 1) * math.pi / 4)], axis=1)
    w2 = time_varying_svf(np.roll(nz, 3000), 380.0 + 2200.0 * np.exp(-((t - 0.34) / 0.10) ** 2), q=1.8, sr=sr, mode="bp")
    w2 *= np.exp(-((t - 0.34) / 0.11) ** 2) * 0.80
    p2 = np.linspace(0.88, -0.88, n)
    whip2 = np.stack([w2 * np.cos((p2 + 1) * math.pi / 4), w2 * np.sin((p2 + 1) * math.pi / 4)], axis=1)
    # Dark bass cut + hollow sinister silver chime
    sub = np.sin(2 * math.pi * np.cumsum(38.0 + 115.0 * np.exp(-t / 0.06)) / sr) * np.exp(-t / 0.24) * 0.92
    chime = (synth_crystal_chime(note_hz(78), 0.95, sr, rng, amp=0.45)
             + synth_crystal_chime(note_hz(84), 0.95, sr, rng, amp=0.32))
    buf = pan_stereo(soft_sat(blade + ring_s + sub, 1.85), 0.0) + whip1 + whip2
    mix_into(buf, chime, int(0.16 * sr))
    out = _reverb_sfx(buf, decay_s=0.72, dur_s=0.9, wet=0.30, bright=0.58, seed=218)[:int(1.22 * sr)]
    return remove_dc(fade_edges(out, 0.5, 85.0, sr))


def build_sfx_ult_bram() -> np.ndarray:
    """Heavy runic shield-dome deployment + turret lock-on!"""
    sr = SFX_SR
    rng = np.random.default_rng(2019)
    n = int(1.48 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # 1. Heavy metallic slam anchor dropping at t=0
    f_sub = 35.0 + 135.0 * np.exp(-t / 0.045)
    sub = np.sin(2 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t / 0.28) * 1.15
    steel = (np.sin(2 * math.pi * 415 * t) * np.exp(-t / 0.28) * 0.35
             + np.sin(2 * math.pi * 870 * t) * np.exp(-t / 0.18) * 0.25
             + filt(rng.standard_normal(n), "bandpass", (500, 5200), sr, order=2) * np.exp(-t / 0.024) * 0.72)
    buf += pan_stereo(soft_sat(sub + steel, 2.0), 0.0)
    # 2. Expanding spherical rune-barrier hum
    d_env = np.clip((t - 0.04) / 0.18, 0.0, 1.0) * np.exp(-np.maximum(0.0, t - 0.22) / 0.52)
    fc_d = 320.0 + 1900.0 * np.sin(math.pi * np.clip((t - 0.04) / 0.9, 0.0, 1.0))
    dome_l = np.sin(2 * math.pi * 110.0 * t) * 0.4 + np.sin(2 * math.pi * 220.0 * t) * 0.25
    dome_r = np.sin(2 * math.pi * 110.6 * t) * 0.4 + np.sin(2 * math.pi * 221.2 * t) * 0.25
    dome_sh = time_varying_svf(pink_noise(n, rng), fc_d, q=2.2, sr=sr, mode="bp") * 0.32
    buf += (np.stack([dome_l + dome_sh, dome_r + dome_sh], axis=1)) * d_env[:, None] * 0.62
    # 3. Mechanical turret servo whir + warm twin lock-on chime (NOT harsh square!)
    sv_i = int(0.46 * sr)
    sv_n = int(0.28 * sr)
    ts = np.arange(sv_n) / sr
    f_sv = 290.0 + 240.0 * (ts / ts[-1])
    servo = np.sin(2 * math.pi * np.cumsum(f_sv) / sr) * np.sin(math.pi * ts / ts[-1]) * 0.22
    buf[sv_i:sv_i + sv_n] += pan_stereo(servo, 0.35)
    for dt, f_lock in [(0.74, 659.25), (0.88, 987.77)]:
        li = int(dt * sr)
        lt = np.arange(n - li) / sr
        ck = filt(rng.standard_normal(len(lt)), "bandpass", (2200, 6800), sr, order=3) * np.exp(-lt / 0.006) * 0.45
        tone = (np.sin(2 * math.pi * f_lock * lt) * 0.52 + np.sin(2 * math.pi * f_lock * 2.0 * lt) * 0.14) * np.exp(-lt / 0.14)
        buf[li:] += pan_stereo(ck + tone * 0.65, 0.24)
    out = _reverb_sfx(buf, decay_s=0.68, dur_s=0.88, wet=0.25, bright=0.52, seed=219)[:int(1.52 * sr)]
    return remove_dc(fade_edges(out, 0.5, 85.0, sr))


def build_sfx_enemy_hit() -> np.ndarray:
    """Meaty crisp hit confirm — readable & punchy on rapid fire."""
    sr = SFX_SR
    rng = np.random.default_rng(2020)
    n = int(0.22 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Tight crisp transient click
    tick = filt(rng.standard_normal(n), "bandpass", (1900.0, 5600.0), sr, order=3) * np.exp(-t / 0.008) * 0.72
    # Compact meaty body punch
    f = 74.0 + 175.0 * np.exp(-t / 0.018)
    body = np.sin(2 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.048) * 0.95
    crunch = filt(pink_noise(n, rng), "bandpass", (320.0, 1800.0), sr, order=2) * np.exp(-t / 0.025) * 0.48
    mono = soft_sat(tick + body + crunch, 1.95)
    return remove_dc(fade_edges(pan_stereo(mono, 0.0), 0.2, 20.0, sr))


def build_sfx_enemy_death() -> np.ndarray:
    """Shadow dissolve pop + dry bone rattle."""
    sr = SFX_SR
    rng = np.random.default_rng(2021)
    n = int(0.62 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Hollow vacuum pop
    f_pop = 190.0 * np.exp(-t / 0.055) + 46.0
    pop = np.sin(2 * math.pi * np.cumsum(f_pop) / sr) * np.exp(-t / 0.09) * 0.85
    # Descending shadow dissolve exhale
    fc = 1400.0 * np.exp(-t / 0.16) + 220.0
    hiss = time_varying_svf(pink_noise(n, rng), fc, q=1.6, sr=sr, mode="bp") * np.exp(-t / 0.22) * 0.72
    buf += pan_stereo(soft_sat(pop + hiss, 1.6), 0.0)
    # 8 tumbling bone/wood rattle clicks
    for i in range(8):
        pos = int((0.08 + i * 0.048 + rng.uniform(0.0, 0.02)) * sr)
        ml = int(0.032 * sr)
        if pos + ml >= n:
            continue
        bt = np.arange(ml) / sr
        bf = rng.uniform(820.0, 2150.0) * (1.0 - 0.18 * (i / 8.0))
        bone = (np.sin(2 * math.pi * bf * bt) * 0.55
                + filt(rng.standard_normal(ml), "bandpass", (bf * 0.8, bf * 2.2), sr, order=2) * 0.7)
        bone *= np.exp(-bt / 0.008) * rng.uniform(0.20, 0.44)
        buf[pos:pos + ml] += pan_stereo(bone, rng.uniform(-0.6, 0.6))
    out = _reverb_sfx(buf, decay_s=0.38, dur_s=0.50, wet=0.22, bright=0.45, seed=221)[:int(0.66 * sr)]
    return remove_dc(fade_edges(out, 0.4, 42.0, sr))


def build_sfx_boss_roar() -> np.ndarray:
    """Deep hollow resonant void exhale/wail of El Hombre Vacío!"""
    sr = SFX_SR
    rng = np.random.default_rng(2022)
    n = int(2.25 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Sweeping eerie fundamental (sub guttural -> rise -> hollow dying exhale)
    env = env_adsr(n, 0.18, 0.35, 0.78, 0.85, sr)
    f_curve = 58.0 + 48.0 * np.sin(math.pi * np.clip(t / 1.45, 0.0, 1.0)) ** 1.3 - 14.0 * (t / 2.25)
    # Slow menacing irregular tremor
    f_curve *= (1.0 + 0.025 * np.sin(2 * math.pi * 6.5 * t) + 0.015 * np.sin(2 * math.pi * 11.2 * t))
    ph = 2 * math.pi * np.cumsum(f_curve) / sr
    # Gritty sub-harmonic void voice
    growl = np.zeros(n)
    for h in range(1, 14):
        growl += (1.0 / (h ** 0.72)) * np.sin(h * ph + 0.3 * h)
    growl = soft_sat(growl * 0.28, 2.3)
    # Sweeping hollow vocal formants ("oo" -> "aw" -> hollow "uh")
    f1 = 280.0 + 260.0 * np.sin(math.pi * np.clip(t / 1.8, 0.0, 1.0))
    f2 = 620.0 + 380.0 * np.sin(math.pi * np.clip((t - 0.15) / 1.7, 0.0, 1.0))
    v1 = time_varying_svf(growl, f1, q=3.8, sr=sr, mode="bp")
    v2 = time_varying_svf(growl, f2, q=4.5, sr=sr, mode="bp") * 0.65
    # Ghostly bowed-metal hollow wail above
    wail = synth_bowed_string(233.0, 2.30, sr, rng, amp=0.22, bright=0.82, att_s=0.35, rel_s=0.75, vib_hz=4.4)
    wail = filt(wail[:n], "bandpass", (280.0, 1800.0), sr, order=2)
    # Massive cavernous breathy exhale across wide stereo
    breath_l = time_varying_svf(pink_noise(n, rng), 380.0 + 750.0 * env, q=1.5, sr=sr, mode="bp")
    breath_r = time_varying_svf(pink_noise(n, rng), 430.0 + 780.0 * env, q=1.5, sr=sr, mode="bp")
    sub = np.sin(ph) * 0.55
    left = (v1 + v2 + sub) * env + breath_l * env * 0.42 + wail * 0.55
    right = (v1 * 0.96 + np.roll(v2, int(0.011 * sr)) + sub) * env + breath_r * env * 0.42 + np.roll(wail, int(0.015 * sr)) * 0.55
    st = soft_sat(np.stack([left, right], axis=1) * 0.72, 1.65)
    out = _reverb_sfx(st, decay_s=1.35, dur_s=1.65, wet=0.38, bright=0.32, seed=222)[:int(2.40 * sr)]
    return remove_dc(fade_edges(out, 18.0, 140.0, sr))


def build_sfx_boss_slam() -> np.ndarray:
    """Cavern-shaking impact wave + stone debris clatter."""
    sr = SFX_SR
    rng = np.random.default_rng(2023)
    n = int(1.38 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Monumental subterranean quake
    f_sub = 26.0 + 108.0 * np.exp(-t / 0.068)
    sub = np.sin(2 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t / 0.36) * 1.25
    rumble = filt(brown_noise(n, rng), "lowpass", 220.0, sr, order=3) * np.exp(-t / 0.48) * 0.92
    # Cracking stone burst
    crack = filt(rng.standard_normal(n), "bandpass", (320.0, 6200.0), sr, order=2) * np.exp(-t / 0.045) * 0.95
    buf += pan_stereo(soft_sat(sub + rumble + crack, 2.25) * 0.85, 0.0)
    # Falling rock / pebble debris cascade
    for _ in range(34):
        pos = int(rng.uniform(0.05, 0.95) * sr)
        ml = int(rng.uniform(0.012, 0.055) * sr)
        if pos + ml >= n:
            continue
        rt = np.arange(ml) / sr
        rf = rng.uniform(220.0, 1950.0)
        rk = filt(rng.standard_normal(ml), "bandpass", (rf * 0.7, rf * 2.0), sr, order=2)
        rk *= np.exp(-rt / (ml * 0.30)) * rng.uniform(0.09, 0.34)
        buf[pos:pos + ml] += pan_stereo(rk, rng.uniform(-0.85, 0.85))
    out = _reverb_sfx(buf, decay_s=1.05, dur_s=1.35, wet=0.34, bright=0.30, seed=223)[:int(1.48 * sr)]
    return remove_dc(fade_edges(out, 0.4, 95.0, sr))


def build_sfx_book_page() -> np.ndarray:
    """Heavy ancient parchment page turn + subtle quill ink scratch."""
    sr = SFX_SR
    rng = np.random.default_rng(2024)
    n = int(0.46 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Thick dusty parchment lift & sweep
    nz = pink_noise(n, rng)
    fc = 850.0 + 2600.0 * np.sin(math.pi * np.clip(t / 0.28, 0.0, 1.0)) ** 1.2
    turn = time_varying_svf(nz, fc, q=1.25, sr=sr, mode="bp")
    # Crinkly dry paper fibers
    crinkle = filt(rng.standard_normal(n), "bandpass", (1800.0, 6800.0), sr, order=2)
    crinkle *= (0.45 + 0.55 * np.abs(np.sin(2 * math.pi * 24.0 * t + rng.uniform(0, 6))))
    env_p = np.sin(math.pi * np.clip(t / 0.30, 0.0, 1.0)) ** 1.3
    paper = (turn * 0.85 + crinkle * 0.35) * env_p
    # Subtle soft flap settle at 0.27s
    fl = int(0.27 * sr)
    tf = np.arange(n - fl) / sr
    flap = filt(pink_noise(len(tf), rng), "bandpass", (280.0, 1200.0), sr, order=2) * np.exp(-tf / 0.025) * 0.42
    # Brief delicate quill scratch (0.31..0.42s)
    qi0, qi1 = int(0.31 * sr), int(0.42 * sr)
    tq = np.arange(qi1 - qi0) / sr
    quill = filt(rng.standard_normal(len(tq)), "bandpass", (3200.0, 7400.0), sr, order=3)
    quill *= np.sin(math.pi * tq / tq[-1]) * (0.4 + 0.6 * (np.sin(2 * math.pi * 42.0 * tq) > 0.2)) * 0.16
    buf = pan_stereo(paper, -0.15)
    buf[fl:] += pan_stereo(flap, 0.18)
    buf[qi0:qi1] += pan_stereo(quill, 0.30)
    return remove_dc(fade_edges(buf, 4.0, 32.0, sr))


def build_sfx_door_seal() -> np.ndarray:
    """Heavy iron/stone gate slam locking a combat room."""
    sr = SFX_SR
    rng = np.random.default_rng(2025)
    n = int(0.92 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Stone slide + chain rattle descending into slam at t=0.22s
    slide = filt(pink_noise(n, rng), "bandpass", (120.0, 920.0), sr, order=2)
    slide *= np.where(t < 0.22, 0.45 + 0.55 * (t / 0.22), 0.0) * 0.55
    buf += pan_stereo(slide, 0.0)
    t2 = np.maximum(0.0, t - 0.22)
    act = (t >= 0.22).astype(np.float64)
    # Thunderous stone & iron portcullis slam
    sub = np.sin(2 * math.pi * np.cumsum(34.0 + 95.0 * np.exp(-t2 / 0.045)) / sr) * np.exp(-t2 / 0.26) * 1.15 * act
    iron = (np.sin(2 * math.pi * 310 * t2) * np.exp(-t2 / 0.24) * 0.42
            + np.sin(2 * math.pi * 595 * t2) * np.exp(-t2 / 0.16) * 0.30
            + np.sin(2 * math.pi * 1020 * t2) * np.exp(-t2 / 0.11) * 0.18) * act
    thump = filt(rng.standard_normal(n), "bandpass", (220.0, 3400.0), sr, order=2) * np.exp(-t2 / 0.032) * 0.82 * act
    buf += pan_stereo(soft_sat(sub + iron + thump, 2.05) * 0.82, 0.0)
    # Final iron deadbolt clack at 0.48s
    bi = int(0.48 * sr)
    tb = np.arange(n - bi) / sr
    bolt = (np.sin(2 * math.pi * 880 * tb) * np.exp(-tb / 0.028) * 0.45
            + filt(rng.standard_normal(len(tb)), "bandpass", (1200, 4800), sr, order=2) * np.exp(-tb / 0.01) * 0.65)
    buf[bi:] += pan_stereo(bolt * 0.45, 0.18)
    out = _reverb_sfx(buf, decay_s=0.72, dur_s=0.92, wet=0.28, bright=0.32, seed=225)[:int(0.98 * sr)]
    return remove_dc(fade_edges(out, 2.0, 58.0, sr))


def build_sfx_door_open() -> np.ndarray:
    """Grinding ancient stone unseal + triumphant bronze chime."""
    sr = SFX_SR
    rng = np.random.default_rng(2026)
    n = int(1.32 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Deep stone-on-stone grind sliding open
    gr_env = np.sin(math.pi * np.clip(t / 0.82, 0.0, 1.0)) ** 1.15
    gr = time_varying_svf(brown_noise(n, rng), 110.0 + 260.0 * np.clip(t / 0.82, 0.0, 1.0), q=1.8, sr=sr, mode="bp")
    scrape = filt(pink_noise(n, rng), "bandpass", (280.0, 1100.0), sr, order=2) * 0.42
    buf += pan_stereo((gr * 1.1 + scrape) * gr_env * 0.72, -0.18)
    buf += pan_stereo((np.roll(gr, 400) * 0.9 + np.roll(scrape, 220)) * gr_env * 0.55, 0.18)
    # Heavy stone latch release clunks
    for dt, f_c in [(0.05, 195.0), (0.62, 165.0)]:
        ci = int(dt * sr)
        tc = np.arange(n - ci) / sr
        ck = (np.sin(2 * math.pi * f_c * tc) * np.exp(-tc / 0.06) * 0.55
              + filt(rng.standard_normal(len(tc)), "bandpass", (600, 3200), sr, order=2) * np.exp(-tc / 0.015) * 0.42)
        buf[ci:] += pan_stereo(ck * 0.5, 0.0)
    # Solemn triumphant bronze harmonic chord (A3-E4-A4-C#5-E5)
    for k, (midi, dt) in enumerate([(57, 0.36), (64, 0.43), (69, 0.50), (73, 0.58), (76, 0.66)]):
        idx = int(dt * sr)
        tone = synth_celesta(note_hz(midi), 0.95, sr, rng, amp=0.34 - 0.025 * k, music_box=False)
        mix_into(buf, tone * pan_stereo(np.ones(tone.shape[0]), -0.4 + 0.2 * k), idx)
    out = _reverb_sfx(buf, decay_s=0.78, dur_s=1.05, wet=0.30, bright=0.48, seed=226)[:int(1.38 * sr)]
    return remove_dc(fade_edges(out, 4.0, 85.0, sr))


# --- v3 New SFX (Jump, Landing, Seismic, Hazards, Weapons, Relics, Statue) ---

def build_sfx_jump() -> np.ndarray:
    """Agile leather boot push-off scuff + rising cloth whoosh."""
    sr = SFX_SR
    rng = np.random.default_rng(3001)
    n = int(0.24 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Crisp stone push-off scuff
    scuff = filt(rng.standard_normal(n), "bandpass", (420.0, 2200.0), sr, order=2) * np.exp(-t / 0.024) * 0.65
    # Compact body spring lift (subtle muted low thump, NOT cartoon boing!)
    f = 95.0 + 75.0 * (1.0 - np.exp(-t / 0.06))
    body = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.048) * 0.42
    # Rising cloak cloth rush
    nz = pink_noise(n, rng)
    fc = 520.0 + 1850.0 * np.clip(t / 0.16, 0.0, 1.0) ** 0.9
    cloth = time_varying_svf(nz, fc, q=1.5, sr=sr, mode="bp")
    cloth *= np.sin(math.pi * np.clip(t / 0.21, 0.0, 1.0)) ** 1.35 * 0.85
    flutter = filt(rng.standard_normal(n), "bandpass", (1900.0, 5800.0), sr, order=2)
    flutter *= np.sin(math.pi * np.clip(t / 0.20, 0.0, 1.0)) ** 1.5 * 0.22
    st = pan_stereo(soft_sat(scuff + body + cloth + flutter, 1.45), 0.0)
    return remove_dc(fade_edges(st, 1.5, 24.0, sr))


def build_sfx_land() -> np.ndarray:
    """Dry firm double-boot landing thud on dungeon flagstones."""
    sr = SFX_SR
    rng = np.random.default_rng(3002)
    n = int(0.28 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Primary heel/sole stone thump + tiny 18ms second boot offset
    for dt, amp, p in [(0.0, 1.0, -0.14), (0.019, 0.56, 0.16)]:
        idx = int(dt * sr)
        tt = np.arange(n - idx) / sr
        f = 48.0 + 96.0 * np.exp(-tt / 0.022)
        thud = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-tt / 0.048) * 0.95
        slab = filt(pink_noise(len(tt), rng), "bandpass", (180.0, 1150.0), sr, order=2) * np.exp(-tt / 0.024) * 0.72
        grit = filt(rng.standard_normal(len(tt)), "bandpass", (1400.0, 5200.0), sr, order=2) * np.exp(-tt / 0.016) * 0.26
        buf[idx:] += pan_stereo(soft_sat(thud + slab + grit, 1.85) * amp, p)
    # Tiny leather/cloak settle
    cloth = filt(pink_noise(n, rng), "bandpass", (650.0, 2600.0), sr, order=2) * np.exp(-t / 0.055) * 0.16
    buf += pan_stereo(cloth, 0.0)
    out = _reverb_sfx(buf, decay_s=0.22, dur_s=0.30, wet=0.14, bright=0.34, seed=302)[:int(0.30 * sr)]
    return remove_dc(fade_edges(out, 0.4, 24.0, sr))


def build_sfx_seismic_land() -> np.ndarray:
    """Resonant seismic shockwave impact for the Salto Sísmico relic."""
    sr = SFX_SR
    rng = np.random.default_rng(3003)
    n = int(1.00 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Monumental shockwave sub drop
    f_sub = 28.0 + 128.0 * np.exp(-t / 0.052)
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t / 0.28) * 1.25
    # Stone slab fracture + expanding ground wave
    crack = filt(rng.standard_normal(n), "bandpass", (380.0, 5800.0), sr, order=2) * np.exp(-t / 0.036) * 0.92
    quake = filt(brown_noise(n, rng), "lowpass", 260.0, sr, order=3) * np.exp(-t / 0.36) * 0.90
    # Subtle runic earth-ring resonance
    rune = (np.sin(2.0 * math.pi * 110.0 * t) * np.exp(-t / 0.24) * 0.28
            + np.sin(2.0 * math.pi * 164.8 * t) * np.exp(-t / 0.18) * 0.18)
    buf += pan_stereo(soft_sat(sub + crack + quake + rune, 2.15) * 0.85, 0.0)
    # Cascading loose stone pebbles
    for _ in range(22):
        pos = int(rng.uniform(0.04, 0.72) * sr)
        ml = int(rng.uniform(0.010, 0.042) * sr)
        if pos + ml >= n:
            continue
        rt = np.arange(ml) / sr
        rf = rng.uniform(280.0, 2100.0)
        rk = filt(rng.standard_normal(ml), "bandpass", (rf * 0.7, rf * 1.9), sr, order=2)
        rk *= np.exp(-rt / (ml * 0.28)) * rng.uniform(0.10, 0.30)
        buf[pos:pos + ml] += pan_stereo(rk, rng.uniform(-0.85, 0.85))
    out = _reverb_sfx(buf, decay_s=0.82, dur_s=1.05, wet=0.30, bright=0.32, seed=303)[:int(1.08 * sr)]
    return remove_dc(fade_edges(out, 0.4, 72.0, sr))


def build_sfx_barrel_explode() -> np.ndarray:
    """Heavy volcanic powder-keg blast: wood splinter + booming fire wave."""
    sr = SFX_SR
    rng = np.random.default_rng(3004)
    n = int(1.12 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Igniting blast transient
    crack = filt(rng.standard_normal(n), "bandpass", (360.0, 9600.0), sr, order=2) * np.exp(-t / 0.036) * 0.98
    # Massive volcanic magma bass boom
    f_sub = 30.0 + 150.0 * np.exp(-t / 0.048)
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / sr) * np.exp(-t / 0.28) * 1.25
    # Roaring flame bandpass bloom
    nz = pink_noise(n, rng)
    fc = 240.0 + 1450.0 * np.exp(-((t - 0.07) / 0.16) ** 2)
    fire = time_varying_svf(nz, fc, q=1.1, sr=sr, mode="bp") * np.exp(-t / 0.34) * 1.15
    buf += pan_stereo(soft_sat(crack + sub + fire, 2.35) * 0.88, 0.0)
    # Splintering oak wood shards & crackling embers scattering in stereo
    for _ in range(18):
        pos = int(rng.uniform(0.02, 0.62) * sr)
        ml = int(rng.uniform(0.014, 0.048) * sr)
        if pos + ml >= n:
            continue
        wt = np.arange(ml) / sr
        wf = rng.uniform(320.0, 1450.0)
        wood = (np.sin(2.0 * math.pi * wf * wt) * 0.45
                + filt(rng.standard_normal(ml), "bandpass", (wf * 0.8, wf * 2.6), sr, order=2) * 0.72)
        wood *= np.exp(-wt / 0.012) * rng.uniform(0.14, 0.36)
        buf[pos:pos + ml] += pan_stereo(wood, rng.uniform(-0.88, 0.88))
    for _ in range(18):
        pos = int(rng.uniform(0.08, 0.88) * sr)
        ml = int(rng.uniform(0.005, 0.015) * sr)
        if pos + ml >= n:
            continue
        eb = filt(rng.standard_normal(ml), "bandpass", (2600.0, 8800.0), sr, order=2)
        eb *= np.exp(-np.arange(ml) / (ml * 0.24)) * rng.uniform(0.10, 0.26)
        buf[pos:pos + ml] += pan_stereo(eb, rng.uniform(-0.8, 0.8))
    out = _reverb_sfx(buf, decay_s=0.85, dur_s=1.08, wet=0.30, bright=0.38, seed=304)[:int(1.18 * sr)]
    return remove_dc(fade_edges(out, 0.3, 80.0, sr))


def build_sfx_crate_break() -> np.ndarray:
    """Dry crunchy wooden crate smash with tumbling plank splinters."""
    sr = SFX_SR
    rng = np.random.default_rng(3005)
    n = int(0.46 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Main wood fracture snap
    snap = filt(rng.standard_normal(n), "bandpass", (520.0, 6200.0), sr, order=2) * np.exp(-t / 0.020) * 0.95
    hollow = (np.sin(2.0 * math.pi * 195.0 * t) * np.exp(-t / 0.042) * 0.65
              + np.sin(2.0 * math.pi * 340.0 * t) * np.exp(-t / 0.028) * 0.42)
    buf += pan_stereo(soft_sat(snap + hollow, 1.9), 0.0)
    # Staggered tumbling wood planks / splinters
    for i in range(11):
        pos = int((0.025 + i * 0.032 + rng.uniform(0.0, 0.018)) * sr)
        ml = int(rng.uniform(0.018, 0.052) * sr)
        if pos + ml >= n:
            continue
        wt = np.arange(ml) / sr
        wf = rng.uniform(360.0, 1680.0) * (1.0 - 0.14 * (i / 11.0))
        plank = (np.sin(2.0 * math.pi * wf * wt) * 0.55
                 + filt(rng.standard_normal(ml), "bandpass", (wf * 0.9, wf * 2.7), sr, order=2) * 0.68)
        plank *= np.exp(-wt / rng.uniform(0.008, 0.018)) * rng.uniform(0.18, 0.46)
        buf[pos:pos + ml] += pan_stereo(plank, rng.uniform(-0.75, 0.75))
    out = _reverb_sfx(buf, decay_s=0.30, dur_s=0.40, wet=0.18, bright=0.45, seed=305)[:int(0.50 * sr)]
    return remove_dc(fade_edges(out, 0.3, 30.0, sr))


def build_sfx_crystal_chain() -> np.ndarray:
    """Crystalline electric arc jumping across enemies (ringing prism + Tesla snaps)."""
    sr = SFX_SR
    rng = np.random.default_rng(3006)
    n = int(0.68 * sr)
    buf = np.zeros((n, 2), dtype=np.float64)
    # 3 staggered crystal-arc hops across stereo field
    hops = [(0.0, 78, -0.45, 1.0), (0.11, 83, 0.48, 0.85), (0.23, 86, -0.15, 0.72)]
    for dt, midi, pan_v, amp in hops:
        idx = int(dt * sr)
        ml = n - idx
        ht = np.arange(ml) / sr
        # Ringing crystal resonator hit
        ch = synth_crystal_chime(note_hz(midi), ml / sr, sr, rng, amp=0.52 * amp)
        mix_into(buf, ch * pan_stereo(np.ones(ch.shape[0]), pan_v), idx)
        # Organic crackling plasma/Tesla discharge burst (NO harsh square beep!)
        crackle_mod = (0.35 + 0.65 * np.abs(np.sin(2.0 * math.pi * (58.0 + 22.0 * rng.random()) * ht)))
        arc_nz = filt(rng.standard_normal(ml), "bandpass", (2200.0, 9800.0), sr, order=3)
        arc = arc_nz * crackle_mod * np.exp(-ht / 0.085) * 0.65 * amp
        # Swept FM spark zip
        f_zip = 1250.0 + 2400.0 * np.exp(-ht / 0.038)
        ph = 2.0 * math.pi * np.cumsum(f_zip) / sr
        zap = np.sin(ph + 1.8 * np.sin(2.7 * ph) * np.exp(-ht / 0.045)) * np.exp(-ht / 0.072) * 0.42 * amp
        buf[idx:] += pan_stereo(soft_sat(arc + zap, 1.75), pan_v)
    out = _reverb_sfx(buf, decay_s=0.45, dur_s=0.60, wet=0.25, bright=0.72, seed=306)[:int(0.74 * sr)]
    return remove_dc(fade_edges(out, 0.3, 45.0, sr))


def build_sfx_lanza_rayo() -> np.ndarray:
    """High-voltage copper Tesla lance discharge."""
    sr = SFX_SR
    rng = np.random.default_rng(3007)
    n = int(0.42 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Ionized air whip-crack transient
    snap = filt(rng.standard_normal(n), "bandpass", (2200.0, 12000.0), sr, order=3) * np.exp(-t / 0.012) * 0.95
    # Crisp copper coil FM lightning sweep (smooth metallic bite, zero square wave!)
    f_arc = 680.0 + 3520.0 * np.exp(-t / 0.036)
    ph = 2.0 * math.pi * np.cumsum(f_arc) / sr
    sputter = 1.0 + 0.35 * np.sin(2.0 * math.pi * 88.0 * t)
    arc = np.sin(ph + 2.1 * np.sin(1.93 * ph) * np.exp(-t / 0.06)) * sputter * np.exp(-t / 0.095) * 0.62
    # Copper lance ring
    coil = (np.sin(2.0 * math.pi * 1980.0 * t) * np.exp(-t / 0.14) * 0.24
            + np.sin(2.0 * math.pi * 3120.0 * t) * np.exp(-t / 0.09) * 0.15)
    # Tight punchy kick anchoring the shot
    f_k = 72.0 + 240.0 * np.exp(-t / 0.018)
    kick = np.sin(2.0 * math.pi * np.cumsum(f_k) / sr) * np.exp(-t / 0.048) * 0.78
    st = pan_stereo(soft_sat(snap + arc + coil + kick, 1.9), 0.0)
    out = _reverb_sfx(st, decay_s=0.32, dur_s=0.44, wet=0.20, bright=0.70, seed=307)[:int(0.46 * sr)]
    return remove_dc(fade_edges(out, 0.2, 30.0, sr))


def build_sfx_grimorio_eco() -> np.ndarray:
    """Resonant arcane pulse of the floating Grimoire of Echoes."""
    sr = SFX_SR
    rng = np.random.default_rng(3008)
    n = int(0.60 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Brief parchment page flutter on cast
    nz = pink_noise(n, rng)
    fc = 1100.0 + 2200.0 * np.exp(-((t - 0.045) / 0.055) ** 2)
    flutter = time_varying_svf(nz, fc, q=1.5, sr=sr, mode="bp") * np.exp(-t / 0.085) * 0.48
    buf += pan_stereo(flutter, -0.22)
    # Hypnotic resonant arcane pulse (soft warm sub + hollow glass bell chord D4+A4+F5)
    f_p = 66.0 + 115.0 * np.exp(-t / 0.045)
    pulse = np.sin(2.0 * math.pi * np.cumsum(f_p) / sr) * np.exp(-t / 0.16) * 0.65
    buf += pan_stereo(pulse, 0.0)
    # Twin echoing harmonic ripples (classic "eco" motif!)
    for dt, amp, pitch_mul, p in [(0.02, 0.48, 1.0, 0.0), (0.145, 0.26, 1.0, 0.45), (0.27, 0.14, 0.996, -0.45)]:
        idx = int(dt * sr)
        ml = n - idx
        c1 = synth_crystal_chime(note_hz(62) * pitch_mul, ml / sr, sr, rng, amp=amp * 0.72)
        c2 = synth_crystal_chime(note_hz(69) * pitch_mul, ml / sr, sr, rng, amp=amp * 0.50)
        c3 = synth_crystal_chime(note_hz(77) * pitch_mul, ml / sr, sr, rng, amp=amp * 0.34)
        mix_into(buf, (c1 + c2 + c3) * pan_stereo(np.ones(c1.shape[0]), p), idx)
    # Soft ghostly choir sigh underneath
    sigh = synth_dark_choir([note_hz(62), note_hz(69)], 0.55, sr, rng, amp=0.22, vowel="oo", att_s=0.04, rel_s=0.35)
    mix_into(buf, sigh, int(0.015 * sr))
    out = _reverb_sfx(soft_sat(buf, 1.45), decay_s=0.52, dur_s=0.68, wet=0.28, bright=0.58, seed=308)[:int(0.64 * sr)]
    return remove_dc(fade_edges(out, 2.0, 48.0, sr))


def build_sfx_relic_pick() -> np.ndarray:
    """Mystical ascending chord when claiming a Pacto del Eco relic."""
    sr = SFX_SR
    rng = np.random.default_rng(3009)
    n = int(1.22 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    buf = np.zeros((n, 2), dtype=np.float64)
    # Warm dark velvet bass swell anchoring the pact
    f_b = note_hz(38)  # D2
    bass = (np.sin(2.0 * math.pi * f_b * t) * 0.65 + 0.25 * np.sin(2.0 * math.pi * f_b * 2.0 * t))
    bass *= env_adsr(n, 0.08, 0.25, 0.62, 0.55, sr) * 0.52
    buf += pan_stereo(bass, 0.0)
    # Ascending mysterious-sacred harp/celesta Pacto arpeggio (D4-F4-A4-C#5-E5-A5)
    notes = [(62, 0.00, 0.30), (65, 0.075, 0.28), (69, 0.15, 0.32),
             (73, 0.23, 0.30), (76, 0.31, 0.32), (81, 0.40, 0.36)]
    for k, (midi, dt, vel) in enumerate(notes):
        idx = int(dt * sr)
        tone = synth_celesta(note_hz(midi), 0.85, sr, rng, amp=vel, music_box=(k >= 3))
        ch = synth_crystal_chime(note_hz(midi + 12), 0.72, sr, rng, amp=vel * 0.36)
        p = -0.45 + 0.18 * k
        mix_into(buf, tone * pan_stereo(np.ones(tone.shape[0]), p), idx)
        mix_into(buf, ch * pan_stereo(np.ones(ch.shape[0]), -p * 0.7), idx + int(0.012 * sr))
    # Subtle rune-seal shimmer swell
    sh = time_varying_svf(pink_noise(n, rng), 900.0 + 3400.0 * np.clip(t / 0.75, 0.0, 1.0), q=2.6, sr=sr, mode="bp")
    sh *= np.sin(math.pi * np.clip(t / 0.92, 0.0, 1.0)) ** 1.4 * 0.14
    buf += pan_stereo(sh, 0.0)
    out = _reverb_sfx(soft_sat(buf, 1.35), decay_s=0.82, dur_s=1.08, wet=0.34, bright=0.62, seed=309)[:int(1.28 * sr)]
    return remove_dc(fade_edges(out, 4.0, 95.0, sr))


def build_sfx_statue_blessing() -> np.ndarray:
    """Deep sacred cathedral bell toll + golden choir halo at the Ancient Statue."""
    sr = SFX_SR
    rng = np.random.default_rng(3010)
    n = int(2.05 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Warm resonant ancient bronze bell (A2) with harmonious overtones
    f0 = note_hz(45)
    partials = [(0.5, 0.55, 1.85), (1.0, 1.0, 1.65), (1.20, 0.42, 1.15),
                (1.50, 0.52, 1.10), (2.0, 0.45, 0.85), (3.0, 0.22, 0.52), (4.02, 0.10, 0.28)]
    l = np.zeros(n)
    r = np.zeros(n)
    for ratio, a, d in partials:
        env = np.exp(-t / d) * np.clip(t / 0.004, 0.0, 1.0)
        l += a * np.sin(2.0 * math.pi * f0 * ratio * t) * env
        r += a * np.sin(2.0 * math.pi * f0 * ratio * 1.0022 * t + 0.35) * env
    strike = filt(rng.standard_normal(n), "bandpass", (550.0, 3800.0), sr, order=2) * np.exp(-t / 0.014) * 0.32
    buf = np.stack([l, r], axis=1) * 0.48 + pan_stereo(strike, 0.0)
    # Soft sacred choir halo blooming gently behind the bell
    choir = synth_dark_choir([note_hz(57), note_hz(64), note_hz(69), note_hz(73)],
                             1.95, sr, rng, amp=0.40, vowel="ah", att_s=0.22, rel_s=0.95)
    mix_into(buf, choir, int(0.06 * sr))
    # Faint shimmering blessing chimes
    for midi, dt in [(76, 0.24), (81, 0.38), (85, 0.54)]:
        ch = synth_celesta(note_hz(midi), 1.15, sr, rng, amp=0.18)
        mix_into(buf, ch, int(dt * sr))
    out = _reverb_sfx(soft_sat(buf, 1.35), decay_s=1.28, dur_s=1.65, wet=0.38, bright=0.46, seed=310)[:int(2.18 * sr)]
    return remove_dc(fade_edges(out, 2.0, 150.0, sr))


# ---------------------------------------------------------------------------
# Asset registry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BgmSpec:
    name: str
    builder: Callable[[], np.ndarray]
    target_lufs: float = -17.2


@dataclass(frozen=True)
class SfxSpec:
    name: str
    builder: Callable[[], np.ndarray]
    target_peak_db: float = -2.5


BGM_SPECS: list[BgmSpec] = [
    BgmSpec("bgm_menu_codex", build_bgm_menu_codex, target_lufs=-17.5),
    BgmSpec("bgm_lobby_forge", build_bgm_lobby_forge, target_lufs=-17.5),
    BgmSpec("bgm_dungeon_combat", build_bgm_dungeon_combat, target_lufs=-17.0),
    BgmSpec("bgm_boss_hombre_vacio", build_bgm_boss_hombre_vacio, target_lufs=-16.8),
]

SFX_SPECS: list[SfxSpec] = [
    # Weapons
    SfxSpec("sfx_pistola", build_sfx_pistola, -2.2),
    SfxSpec("sfx_escopeta", build_sfx_escopeta, -1.7),
    SfxSpec("sfx_rifle", build_sfx_rifle, -2.4),
    SfxSpec("sfx_baculo", build_sfx_baculo, -2.2),
    SfxSpec("sfx_ballesta", build_sfx_ballesta, -2.6),
    SfxSpec("sfx_canon", build_sfx_canon, -1.7),
    SfxSpec("sfx_revolver_vacio", build_sfx_revolver_vacio, -1.8),
    # Movement / Defense
    SfxSpec("sfx_dodge", build_sfx_dodge, -4.0),
    SfxSpec("sfx_shield_hit", build_sfx_shield_hit, -2.8),
    SfxSpec("sfx_shield_break", build_sfx_shield_break, -2.0),
    SfxSpec("sfx_shield_regen", build_sfx_shield_regen, -3.5),
    SfxSpec("sfx_hp_hit", build_sfx_hp_hit, -2.1),
    SfxSpec("sfx_player_death", build_sfx_player_death, -1.9),
    # Roguelike Progression
    SfxSpec("sfx_coin", build_sfx_coin, -4.2),
    SfxSpec("sfx_chest_open", build_sfx_chest_open, -2.5),
    SfxSpec("sfx_upgrade", build_sfx_upgrade, -2.2),
    # Hero Ultimates
    SfxSpec("sfx_ult_nilo", build_sfx_ult_nilo, -1.7),
    SfxSpec("sfx_ult_sera", build_sfx_ult_sera, -1.9),
    SfxSpec("sfx_ult_bram", build_sfx_ult_bram, -1.7),
    # Enemies & Boss
    SfxSpec("sfx_enemy_hit", build_sfx_enemy_hit, -2.8),
    SfxSpec("sfx_enemy_death", build_sfx_enemy_death, -2.6),
    SfxSpec("sfx_boss_roar", build_sfx_boss_roar, -1.8),
    SfxSpec("sfx_boss_slam", build_sfx_boss_slam, -1.6),
    # World / UI
    SfxSpec("sfx_book_page", build_sfx_book_page, -4.6),
    SfxSpec("sfx_door_seal", build_sfx_door_seal, -2.0),
    SfxSpec("sfx_door_open", build_sfx_door_open, -2.4),
    # v3 — Jump, Hazards, New Weapons, Relics & Ancient Statue
    SfxSpec("sfx_jump", build_sfx_jump, -4.2),
    SfxSpec("sfx_land", build_sfx_land, -3.2),
    SfxSpec("sfx_seismic_land", build_sfx_seismic_land, -1.6),
    SfxSpec("sfx_barrel_explode", build_sfx_barrel_explode, -1.5),
    SfxSpec("sfx_crate_break", build_sfx_crate_break, -2.4),
    SfxSpec("sfx_crystal_chain", build_sfx_crystal_chain, -2.2),
    SfxSpec("sfx_lanza_rayo", build_sfx_lanza_rayo, -2.0),
    SfxSpec("sfx_grimorio_eco", build_sfx_grimorio_eco, -2.6),
    SfxSpec("sfx_relic_pick", build_sfx_relic_pick, -2.2),
    SfxSpec("sfx_statue_blessing", build_sfx_statue_blessing, -2.0),
]


# ---------------------------------------------------------------------------
# Mastering via ffmpeg 9.1 (loudnorm linear pass + libvorbis / 16-bit PCM WAV)
# ---------------------------------------------------------------------------

def write_wav_float32(path: Path, data: np.ndarray, sr: int) -> None:
    """Write normalized float32 WAV using ffmpeg raw input or int24 container."""
    arr = ensure_stereo(data)
    peak = float(np.max(np.abs(arr)))
    if peak > 0.98:
        arr = arr * (0.98 / peak)
    pcm = np.clip(arr * 2147483647.0, -2147483648.0, 2147483647.0).astype("<i4")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(4)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def write_wav_16bit(path: Path, data: np.ndarray, sr: int, target_peak_db: float) -> None:
    arr = ensure_stereo(remove_dc(data))
    peak = float(np.max(np.abs(arr)))
    if peak < 1e-9:
        raise RuntimeError(f"Silent SFX generated for {path.name}")
    target_lin = 10.0 ** (target_peak_db / 20.0)
    arr = arr * (target_lin / peak)
    # Soft safety ceiling below 0 dBFS
    arr = np.clip(arr, -0.995, 0.995)
    pcm = np.round(arr * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def measure_ffmpeg_loudnorm(path: Path, target_lufs: float, tp: float = -1.2,
                            lra: float = 12.0) -> dict:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", f"loudnorm=I={target_lufs}:TP={tp}:LRA={lra}:print_format=json",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.DOTALL)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm JSON for {path.name}: {res.stderr[-400:]}")
    return json.loads(m.group(0))


def measure_ebur128(path: Path) -> tuple[float, float]:
    """Return (integrated_lufs, true_peak_dbtp) using ffmpeg ebur128."""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", "ebur128=peak=true:framelog=quiet",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    m_i = re.search(r"I:\s*(-?[0-9.]+)\s*LUFS", res.stderr)
    m_tp = re.search(r"Peak:\s*(-?[0-9.]+)\s*dBFS", res.stderr)
    lufs = float(m_i.group(1)) if m_i else float("nan")
    tp = float(m_tp.group(1)) if m_tp else float("nan")
    return lufs, tp


def decode_with_ffmpeg(path: Path, sr: int) -> np.ndarray:
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(sr), "-",
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(res.stdout, dtype="<f4").reshape(-1, 2).astype(np.float64)
    return arr


def master_bgm_to_ogg(data: np.ndarray, out_path: Path, target_lufs: float) -> None:
    """Two-pass BS.1770 loudnorm with pure linear gain (preserving seamless loop!)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Pre-scale peak to -2 dBFS so int32 temp WAV has clean headroom for measurement
    arr = ensure_stereo(remove_dc(data))
    peak = float(np.max(np.abs(arr)))
    if peak < 1e-9:
        raise RuntimeError(f"Silent BGM generated for {out_path.name}")
    # Gentle crest control only if absurdly spiky (keeps natural dynamics!)
    rms = float(np.sqrt(np.mean(arr ** 2)))
    if peak / (rms + 1e-12) > 7.5:
        arr = soft_sat(arr / (rms * 5.0), 1.35)
        peak = float(np.max(np.abs(arr)))
    arr = arr * (0.70 / peak)

    with tempfile.TemporaryDirectory() as td:
        tmp_wav = Path(td) / "pre.wav"
        write_wav_float32(tmp_wav, arr, BGM_SR)
        # Measure integrated loudness and adjust with linear gain so loop seam stays exact!
        info = measure_ffmpeg_loudnorm(tmp_wav, target_lufs=target_lufs, tp=-1.2, lra=14.0)
        input_i = float(info["input_i"])
        gain_db = target_lufs - input_i
        gain_lin = 10.0 ** (gain_db / 20.0)
        mastered = arr * gain_lin
        # Safety: if true peak exceeds -1.2 dBFS after linear shift, apply tiny soft knee
        mpk = float(np.max(np.abs(mastered)))
        if mpk > 0.87:
            # Smooth constant limiting preserve periodicity
            mastered = np.tanh(mastered / 0.87) * 0.87
            write_wav_float32(tmp_wav, mastered, BGM_SR)
            info2 = measure_ffmpeg_loudnorm(tmp_wav, target_lufs=target_lufs, tp=-1.2, lra=14.0)
            mastered = mastered * (10.0 ** ((target_lufs - float(info2["input_i"])) / 20.0))
            mpk2 = float(np.max(np.abs(mastered)))
            if mpk2 > 0.90:
                mastered = np.tanh(mastered / 0.90) * 0.90

        tmp_master = Path(td) / "master.wav"
        # Tie exact loop seam over 4 ms so Vorbis MDCT wraps without any click
        xf = min(int(0.004 * BGM_SR), mastered.shape[0] // 20)
        if xf > 4:
            mid = 0.5 * (mastered[0] + mastered[-1])
            w_out = np.linspace(0.0, 1.0, xf)[:, None] ** 2
            w_in = np.linspace(1.0, 0.0, xf)[:, None] ** 2
            mastered[-xf:] = mastered[-xf:] * (1.0 - w_out) + mid * w_out
            mastered[:xf] = mastered[:xf] * (1.0 - w_in) + mid * w_in
        write_wav_float32(tmp_master, mastered, BGM_SR)
        # Encode stereo 48 kHz Ogg Vorbis (quality 6 ≈ 192 kbps VBR)
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(tmp_master),
            "-ar", str(BGM_SR), "-ac", "2",
            "-c:a", "libvorbis", "-q:a", "6",
            str(out_path),
        ], check=True)


# ---------------------------------------------------------------------------
# Verification suite
# ---------------------------------------------------------------------------

def probe_format(path: Path) -> dict:
    res = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels,duration",
        "-of", "json", str(path),
    ], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)["streams"][0]


def verify_all() -> int:
    print(f"\n=== AUDIO VERIFICATION ({len(BGM_SPECS) + len(SFX_SPECS)} Assets) ===")
    errors: list[str] = []

    print("\n[BGM Loops — 48 kHz stereo .ogg, target -16.5..-18.0 LUFS]")
    for spec in BGM_SPECS:
        p = BGM_DIR / f"{spec.name}.ogg"
        if not p.exists():
            errors.append(f"MISSING BGM: {p}")
            print(f"  FAIL  {spec.name}.ogg (missing)")
            continue
        meta = probe_format(p)
        sr = int(meta["sample_rate"])
        ch = int(meta["channels"])
        dur = float(meta["duration"])
        lufs, tp = measure_ebur128(p)
        dec = decode_with_ffmpeg(p, sr)
        rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(dec ** 2))) + 1e-12)
        pk_db = 20.0 * math.log10(float(np.max(np.abs(dec))) + 1e-12)
        # Loop seam check: compare sample jump across wrap vs rms & p99.9 normal step
        wrap_diff = float(np.max(np.abs(dec[0] - dec[-1])))
        steps = np.abs(dec[1:] - dec[:-1])
        typical_step = float(np.sqrt(np.mean(steps ** 2))) + 1e-9
        p999_step = float(np.percentile(steps, 99.9)) + 1e-9
        seam_ratio = wrap_diff / typical_step
        dc = float(np.max(np.abs(np.mean(dec, axis=0))))

        ok = (
            meta["codec_name"] == "vorbis"
            and sr == BGM_SR
            and ch == 2
            and dur >= 25.0
            and -18.2 <= lufs <= -16.3
            and tp <= -0.5
            and (seam_ratio < 6.0 or wrap_diff <= min(0.04, 1.5 * p999_step))
            and dc < 0.01
        )
        tag = "OK  " if ok else "FAIL"
        print(f"  {tag}  {spec.name}.ogg | {dur:5.2f}s | {sr}Hz {ch}ch | "
              f"LUFS={lufs:6.2f} | TP={tp:5.2f} dBTP | pk={pk_db:5.2f} | rms={rms_db:6.2f} | seam={seam_ratio:4.2f}x")
        if not ok:
            errors.append(f"BGM check failed: {spec.name}.ogg (sr={sr}, ch={ch}, dur={dur:.2f}, lufs={lufs:.2f}, tp={tp:.2f}, seam={seam_ratio:.2f})")

    print("\n[SFX One-Shots — 44.1 kHz 16-bit WAV, peaks -1.5..-5.5 dB]")
    for spec in SFX_SPECS:
        p = SFX_DIR / f"{spec.name}.wav"
        if not p.exists():
            errors.append(f"MISSING SFX: {p}")
            print(f"  FAIL  {spec.name}.wav (missing)")
            continue
        meta = probe_format(p)
        sr = int(meta["sample_rate"])
        ch = int(meta["channels"])
        dur = float(meta["duration"])
        with wave.open(str(p), "rb") as wf:
            sampwidth = wf.getsampwidth()
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        arr = raw.reshape(-1, ch)
        peak = float(np.max(np.abs(arr)))
        pk_db = 20.0 * math.log10(peak + 1e-12)
        rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(arr ** 2))) + 1e-12)
        clipped = int(np.sum(np.abs(arr) >= 0.999))
        dc = float(np.max(np.abs(np.mean(arr, axis=0))))

        ok = (
            meta["codec_name"] == "pcm_s16le"
            and sampwidth == 2
            and sr == SFX_SR
            and ch == 2
            and 0.15 <= dur <= 3.5
            and -5.6 <= pk_db <= -1.4
            and rms_db > -30.0
            and clipped == 0
            and dc < 0.01
        )
        tag = "OK  " if ok else "FAIL"
        print(f"  {tag}  {spec.name:22s}.wav | {dur:4.2f}s | {sr}Hz 16b | pk={pk_db:5.2f} dB | rms={rms_db:6.2f} dB | clip={clipped}")
        if not ok:
            errors.append(f"SFX check failed: {spec.name}.wav (sr={sr}, b={sampwidth*8}, dur={dur:.2f}, pk={pk_db:.2f}, rms={rms_db:.2f}, clip={clipped})")

    total = len(BGM_SPECS) + len(SFX_SPECS)
    passed = total - len(errors)
    print(f"\nSUMMARY: {passed}/{total} passed, {len(errors)} failed.")
    if errors:
        for e in errors:
            print("  ERROR:", e)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate & verify dark-atmospheric game audio.")
    parser.add_argument("--verify-only", action="store_true", help="Only run verification checks.")
    parser.add_argument("--only", nargs="+", default=None, help="Only regenerate specified asset stem names.")
    args = parser.parse_args()

    if args.verify_only:
        return verify_all()

    only = set(args.only) if args.only else None
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    SFX_DIR.mkdir(parents=True, exist_ok=True)

    for spec in BGM_SPECS:
        if only and spec.name not in only:
            continue
        print(f"[BGM] Synthesizing {spec.name}.ogg ...", flush=True)
        audio = spec.builder()
        master_bgm_to_ogg(audio, BGM_DIR / f"{spec.name}.ogg", target_lufs=spec.target_lufs)

    for spec in SFX_SPECS:
        if only and spec.name not in only:
            continue
        print(f"[SFX] Synthesizing {spec.name}.wav ...", flush=True)
        audio = spec.builder()
        write_wav_16bit(SFX_DIR / f"{spec.name}.wav", audio, SFX_SR, target_peak_db=spec.target_peak_db)

    return verify_all()


if __name__ == "__main__":
    sys.exit(main())
