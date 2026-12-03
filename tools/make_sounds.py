#!/usr/bin/env python3
"""
Synthesizes the Morsel sounds. Nothing is read from disk, so two runs give identical files.

    src/sounds/key.snd     the sidetone: a soft 650 Hz tone that plays while Start is held, stopped on release
    src/sounds/yum.snd     a letter is right: a quick two-note nibble going up
    src/sounds/bad.snd     a miss: a low, soft "bwomp" sliding down
    src/sounds/word.snd    a word is done: C5 E5 G5, the last one ringing with a sparkle
    src/sounds/level.snd   a level is done: a small fanfare, C5 E5 G5 C6, then G5 C6 held
    src/sounds/tick.snd    the wheel on the title: a dry tick
    tools/sounds/*.wav     the same sounds as WAV files, to listen to on a computer (not committed)

A .snd file is what the BUSY Bar plays: raw 16-bit little-endian mono PCM at 44.1 kHz, no header.

    python3 tools/make_sounds.py    (from the app folder; no packages needed)
"""

import math
import struct
import wave
from pathlib import Path

RATE = 44100
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "sounds"
PREVIEW = ROOT / "tools" / "sounds"


def tone(freq, seconds, attack=0.005, release=0.01, level=0.55):
    """A sine with a soft attack and release, and a touch of the 2nd harmonic for presence on a small speaker."""
    n = int(seconds * RATE)
    out = []
    for i in range(n):
        t = i / RATE
        env = min(1.0, t / attack, (seconds - t) / release)
        v = math.sin(2 * math.pi * freq * t) + 0.12 * math.sin(4 * math.pi * freq * t)
        out.append(level * env * v / 1.12)
    return out


def note(freq, seconds, decay, level=0.5, square=0.0, fifth=0.0, attack=0.004):
    """A plucked note: a sine (plus some odd harmonics for a square-ish edge, and a fifth above) with a decay."""
    n = int(seconds * RATE)
    out = []
    for i in range(n):
        t = i / RATE
        w = 2 * math.pi * freq * t
        v = math.sin(w) + square * (math.sin(3 * w) / 3 + math.sin(5 * w) / 5) + fifth * math.sin(1.5 * w)
        env = min(1.0, t / attack) * math.exp(-t / decay) * min(1.0, (seconds - t) / 0.006)
        out.append(level * env * v / (1 + square * 0.53 + fifth))
    return out


def glide(f0, f1, seconds, level=0.6):
    """A sine sliding from f0 to f1, soft at both ends."""
    n = int(seconds * RATE)
    out, phase = [], 0.0
    for i in range(n):
        t = i / RATE
        phase += 2 * math.pi * (f0 + (f1 - f0) * t / seconds) / RATE
        env = min(1.0, t / 0.01) * min(1.0, (seconds - t) / 0.06)
        out.append(level * env * (math.sin(phase) + 0.25 * math.sin(2 * phase)) / 1.25)
    return out


def mix(parts, seconds):
    """parts: (start s, samples). Mixed into one buffer of `seconds`."""
    buf = [0.0] * int(seconds * RATE)
    for at, part in parts:
        start = int(at * RATE)
        for i, v in enumerate(part[: len(buf) - start]):
            buf[start + i] += v
    return buf


C5, E5, G5, C6, E6, G6 = 523.25, 659.25, 783.99, 1046.5, 1318.5, 1568.0


def write(name, samples):
    OUT.mkdir(parents=True, exist_ok=True)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    pcm = b"".join(struct.pack("<h", max(-32767, min(32767, round(s * 32767)))) for s in samples)
    (OUT / f"{name}.snd").write_bytes(pcm)
    with wave.open(str(PREVIEW / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    print(f"src/sounds/{name}.snd: {len(samples) / RATE:.2f} s")


def main():
    # Long enough for the slowest dash; the app stops it when Start is released.
    write("key", tone(650, 4.0))
    write("yum", mix([(0, note(880, 0.065, 0.05, 0.5)), (0.065, note(1320, 0.07, 0.05, 0.5))], 0.14))
    write("bad", glide(200, 140, 0.22, 0.6))
    write("word", mix([(0, note(C5, 0.1, 0.08)), (0.09, note(E5, 0.1, 0.08)), (0.18, note(G5, 0.32, 0.12)), (0.2, note(G6, 0.25, 0.05, 0.15))], 0.5))
    fanfare = [(0, C5, 0.12), (0.12, E5, 0.12), (0.24, G5, 0.12), (0.36, C6, 0.24), (0.66, G5, 0.12), (0.78, C6, 0.52)]
    write("level", mix([(at, note(f, d, d * 0.9 if d < 0.5 else 0.35, 0.45, square=0.35, fifth=0.15)) for at, f, d in fanfare] + [(0.8, note(E6, 0.45, 0.12, 0.12))], 1.32))
    write("tick", note(2400, 0.02, 0.004, 0.35, attack=0.0005))


if __name__ == "__main__":
    main()
