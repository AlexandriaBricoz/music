#!/usr/bin/env python3
"""Генератор полного набора звуков-слогов для круга ММБ.

Создаёт 12 WAV-файлов в audio_pack/, по одному на каждый слог,
с частотами хроматической гаммы от A3 (220 Hz) до G#4 (415 Hz).

Тембр: фундаментал + гармоники + лёгкая модуляция → теплый
музыкальный звук с быстрой атакой и плавным затуханием.

Использование:
    python3 tools/generate_syllable_sounds.py
"""
import math
import struct
import wave
from pathlib import Path

# 12 слогов круга ММБ по часовой стрелке, хроматическая гамма от A3.
SYLLABLES = ["ТУ", "РЭ", "МО", "МИ", "ФА", "ЗУ",
             "СО", "ЛО", "ЛЯ", "ЦУ", "СИ", "ДО"]

# Базовая частота A3 (220 Hz). Каждый следующий слог = +1 полутон.
A3 = 220.0
SEMITONE = 2 ** (1 / 12)
FREQS = [A3 * (SEMITONE ** i) for i in range(12)]

# Параметры WAV
SAMPLE_RATE = 44100
DURATION    = 0.55  # секунд
BIT_DEPTH   = 16
MAX_AMP     = 2 ** (BIT_DEPTH - 1) - 1


def envelope(t: float, duration: float) -> float:
    """Огибающая ADSR: 8 мс attack, 80 мс decay → 0.6, sustain до 80% длины,
    плавный release. Без щелчков на старте/конце."""
    attack = 0.008
    decay = 0.080
    sustain = 0.60
    release_start = duration * 0.80
    if t < attack:
        return t / attack
    if t < attack + decay:
        p = (t - attack) / decay
        return 1.0 - (1.0 - sustain) * p
    if t < release_start:
        return sustain
    if t < duration:
        p = (t - release_start) / (duration - release_start)
        return sustain * (1.0 - p)
    return 0.0


def synthesize(freq: float, duration: float = DURATION) -> bytes:
    """Один слог: фундаментал + 3 гармоники + лёгкое вибрато → теплый звук."""
    samples = int(SAMPLE_RATE * duration)
    data = bytearray()
    for n in range(samples):
        t = n / SAMPLE_RATE
        # Лёгкое вибрато (5 Hz, ±0.4% частоты) — оживляет звук
        vib = 1.0 + 0.004 * math.sin(2 * math.pi * 5 * t)
        f = freq * vib

        # Базовый тон + гармоники с убывающей амплитудой
        sig = (
            1.00 * math.sin(2 * math.pi * f * t)
            + 0.40 * math.sin(2 * math.pi * f * 2 * t)
            + 0.18 * math.sin(2 * math.pi * f * 3 * t)
            + 0.08 * math.sin(2 * math.pi * f * 4 * t)
        )
        # Лёгкая «мягкая» компрессия и нормализация (~ +/- 1)
        sig = math.tanh(sig * 0.6) * 0.85

        amp = envelope(t, duration)
        sample = int(sig * amp * MAX_AMP * 0.85)
        sample = max(-MAX_AMP, min(MAX_AMP, sample))
        data += struct.pack("<h", sample)
    return bytes(data)


def write_wav(path: Path, pcm: bytes) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(BIT_DEPTH // 8)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "audio_pack"
    out.mkdir(exist_ok=True)
    note_names = ["A3", "A#3", "B3", "C4", "C#4", "D4",
                  "D#4", "E4", "F4", "F#4", "G4", "G#4"]
    print(f"Генерирую {len(SYLLABLES)} слогов → {out}")
    print()
    for i, syl in enumerate(SYLLABLES):
        freq = FREQS[i]
        pcm = synthesize(freq)
        filename = f"{i:02d}_{syl}.wav"
        write_wav(out / filename, pcm)
        print(f"  {filename:<14} {note_names[i]:<5} {freq:6.2f} Hz · "
              f"{len(pcm)//2} семплов · {DURATION*1000:.0f} мс")
    print()
    print(f"✓ Готово. Путь: {out}/")
    print("  44.1 кГц · 16-бит · моно · хроматическая гамма от A3")


if __name__ == "__main__":
    main()
