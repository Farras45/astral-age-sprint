#!/usr/bin/env python3
"""Synthesized soundtrack for ASTRAL AGE — One Minute of Star Magic.

Original ambient pad (slow detuned sines over four chords) with gentle
pentatonic chimes and a soft shimmer. No borrowed music. Writes a
60 s stereo 44.1 kHz WAV.
"""
import math
import wave

import numpy as np

SR = 44100
DURATION = 60.0

# Four 15-second chords (New Age pad): Am9 -> Fmaj7 -> Cmaj7 -> Gadd9
CHORDS = [
    [110.00, 164.81, 246.94, 261.63, 329.63],   # A2 E3 B3 C4 E4
    [87.31, 130.81, 164.81, 220.00, 329.63],   # F2 C3 E3 A3 E4
    [130.81, 164.81, 196.00, 246.94, 329.63],  # C3 E3 G3 B3 E4
    [98.00, 123.47, 146.83, 220.00, 293.66],   # G2 B2 D3 A3 D4
]

# Pentatonic chimes (A minor): times in seconds, (midi-ish freq, gain)
CHIME_NOTES = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
CHIME_TIMES = [
    (2.0, 0), (6.5, 2), (10.0, 4), (14.0, 1), (18.5, 3), (22.0, 5),
    (26.5, 2), (30.0, 4), (34.0, 0), (38.5, 3), (42.0, 5), (46.5, 1),
    (50.0, 4), (54.5, 2), (58.0, 0),
]


def pad_signal(n):
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    seg = int(15 * SR)
    for ci, chord in enumerate(CHORDS):
        start = ci * seg
        end = min(n, start + seg + int(2.5 * SR))  # overlap into next chord
        tt = t[start:end] - t[start]
        env = np.ones(end - start, dtype=np.float32)
        attack = int(3.0 * SR)
        env[:attack] = np.linspace(0, 1, attack) ** 2
        rel = int(2.5 * SR)
        env[-rel:] *= np.linspace(1, 0, rel) ** 2
        for fi, f in enumerate(chord):
            det = 1.0 + (0.0012 if fi % 2 else -0.0012)
            amp = 0.16 if fi < 3 else 0.10
            lfo = 0.75 + 0.25 * np.sin(2 * math.pi * (0.05 + 0.02 * fi) * tt + fi)
            out[start:end] += amp * lfo * env * np.sin(2 * math.pi * f * det * tt)
            out[start:end] += 0.05 * lfo * env * np.sin(2 * math.pi * f * 2 * det * tt)
    # low drone
    out += 0.10 * np.sin(2 * math.pi * 55.0 * t)
    return out


def chime_signal(n):
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for start_s, note_i in CHIME_TIMES:
        f = CHIME_NOTES[note_i]
        start = int(start_s * SR)
        dur = int(3.0 * SR)
        end = min(n, start + dur)
        tt = t[start:end] - start_s
        decay = np.exp(-tt * 1.6)
        out[start:end] += 0.30 * decay * np.sin(2 * math.pi * f * tt)
        out[start:end] += 0.12 * decay * np.sin(2 * math.pi * f * 2 * tt)
        out[start:end] += 0.05 * decay * np.sin(2 * math.pi * f * 3 * tt)
    return out


def shimmer_signal(n):
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for f, g in ((1760.0, 0.020), (2093.0, 0.015), (2637.0, 0.010)):
        out += g * (0.6 + 0.4 * np.sin(2 * math.pi * 0.07 * t)) * np.sin(
            2 * math.pi * f * t)
    return out


def main():
    n = int(SR * DURATION)
    mono = pad_signal(n) + chime_signal(n) + shimmer_signal(n)
    # gentle stereo width: right channel detuned shimmer + delayed chimes
    left = mono.copy()
    right = mono.copy()
    right += 0.02 * np.sin(2 * math.pi * 1760.7 * np.arange(n) / SR)
    # fades
    fade = int(1.5 * SR)
    ramp = np.linspace(0, 1, fade)
    left[:fade] *= ramp
    right[:fade] *= ramp
    left[-fade:] *= ramp[::-1]
    right[-fade:] *= ramp[::-1]
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)), 1e-6)
    gain = 0.55 / peak
    stereo = np.stack([left * gain, right * gain], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open("audio.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote audio.wav ({DURATION}s, peak {peak:.2f} -> gain {gain:.2f})")


if __name__ == "__main__":
    main()
