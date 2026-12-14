"""
Desktop Legends — procedural audio.
Generates all sounds at runtime using Python's wave module + io.BytesIO.
No external audio files or numpy required.
"""

import io
import math
import struct
import wave
import random
import pygame
from src.config import *


_SAMPLE_RATE = 22050
_sounds: dict = {}
_enabled = True


def _make_sound_bytes(frequency: float, duration: float,
                      volume: float = 0.28, wave_type: str = 'square',
                      slide: float = 0.0) -> bytes:
    """
    Build raw signed-16-bit stereo PCM bytes.
    slide: hz/sec pitch change (positive = rising, negative = falling).
    """
    n = int(_SAMPLE_RATE * duration)
    frames = []
    for i in range(n):
        t = i / _SAMPLE_RATE
        freq = frequency + slide * t
        if freq <= 0:
            freq = 1
        phase = 2 * math.pi * freq * t

        if wave_type == 'square':
            raw = 1.0 if math.sin(phase) >= 0 else -1.0
        elif wave_type == 'sine':
            raw = math.sin(phase)
        elif wave_type == 'saw':
            raw = 2.0 * ((freq * t) % 1.0) - 1.0
        elif wave_type == 'noise':
            raw = random.uniform(-1.0, 1.0)
        else:
            raw = math.sin(phase)

        # Envelope: short attack, longer release
        attack  = min(1.0, i / max(1, n * 0.06))
        release = min(1.0, (n - i) / max(1, n * 0.25))
        env = attack * release

        sample = int(raw * env * volume * 32767)
        sample = max(-32768, min(32767, sample))
        frames.append(struct.pack('<hh', sample, sample))   # stereo

    return b''.join(frames)


def _build(frequency: float, duration: float,
           volume: float = 0.28, wave_type: str = 'square',
           slide: float = 0.0) -> pygame.mixer.Sound | None:
    try:
        raw = _make_sound_bytes(frequency, duration, volume, wave_type, slide)
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(_SAMPLE_RATE)
            wf.writeframes(raw)
        buf.seek(0)
        return pygame.mixer.Sound(buf)
    except Exception:
        return None


def _chord(freqs, duration: float, volume: float = 0.18,
           wave_type: str = 'sine') -> pygame.mixer.Sound | None:
    """Mix multiple tones together."""
    try:
        n = int(_SAMPLE_RATE * duration)
        combined = [0] * n
        for freq in freqs:
            for i in range(n):
                t = i / _SAMPLE_RATE
                raw = math.sin(2 * math.pi * freq * t)
                attack  = min(1.0, i / max(1, n * 0.05))
                release = min(1.0, (n - i) / max(1, n * 0.3))
                combined[i] += raw * attack * release * volume * 32767 / len(freqs)

        frames = []
        for v in combined:
            s = int(max(-32768, min(32767, v)))
            frames.append(struct.pack('<hh', s, s))
        raw_bytes = b''.join(frames)

        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(_SAMPLE_RATE)
            wf.writeframes(raw_bytes)
        buf.seek(0)
        return pygame.mixer.Sound(buf)
    except Exception:
        return None


def init():
    """Initialise the mixer and pre-generate all sound effects."""
    global _sounds
    try:
        pygame.mixer.pre_init(frequency=_SAMPLE_RATE, size=-16,
                              channels=2, buffer=512)
        pygame.mixer.init()
    except Exception:
        return  # audio unavailable — game still runs

    defs = {
        'attack':    lambda: _build(280, 0.08, 0.30, 'square', -80),
        'attack_crit': lambda: _build(420, 0.12, 0.40, 'square', -60),
        'hit':       lambda: _build(180, 0.07, 0.25, 'noise'),
        'enemy_hit': lambda: _build(140, 0.06, 0.22, 'noise'),
        'dash':      lambda: _build(520, 0.06, 0.22, 'saw', -300),
        'skill':     lambda: _chord([220, 330, 440], 0.25, 0.22),
        'coin':      lambda: _build(880, 0.10, 0.25, 'sine', 200),
        'potion':    lambda: _chord([330, 440, 660], 0.20, 0.20),
        'level_up':  lambda: _chord([330, 440, 550, 660], 0.40, 0.25),
        'boss_alert': lambda: _build(110, 0.60, 0.35, 'square', 60),
        'jump':      lambda: _build(300, 0.08, 0.18, 'sine', 150),
        'death':     lambda: _build(100, 0.50, 0.30, 'saw', -80),
        'wave_clear': lambda: _chord([440, 550, 660, 880], 0.35, 0.22),
        'menu_click': lambda: _build(600, 0.05, 0.20, 'square'),
        'equip':     lambda: _build(440, 0.12, 0.22, 'sine', 80),
        'sell':      lambda: _build(660, 0.08, 0.18, 'sine', -40),
        'upgrade':   lambda: _chord([330, 550, 770], 0.30, 0.22),
    }

    for name, factory in defs.items():
        try:
            _sounds[name] = factory()
        except Exception:
            _sounds[name] = None


def play(name: str):
    """Play a named sound, silently ignoring missing mixer or sounds."""
    if not _enabled:
        return
    snd = _sounds.get(name)
    if snd is not None:
        try:
            snd.play()
        except Exception:
            pass


def set_enabled(val: bool):
    global _enabled
    _enabled = val


def is_enabled() -> bool:
    return _enabled
