"""Generates the fork's earcons as 24 kHz mono WAV in res/raw.

The sounds are ours: short, dry blips with a fast attack and an exponential decay, no tail and no
music, each told apart by pitch. They are generated rather than shipped as binaries so the source
of the set is readable and nothing is copied from another screen reader.
"""

import math
import pathlib
import random
import struct
import wave

RATE = 24000
PEAK = 0.20  # about -14 dBFS: audible next to speech, never harsh


def _envelope(count, attack_ms=2.0, curve=3.0):
    attack = max(1, int(RATE * attack_ms / 1000))
    out = []
    for i in range(count):
        if i < attack:
            out.append(i / attack)
        else:
            out.append(math.exp(-curve * (i - attack) / max(1, count - attack)))
    return out


def tone(start_hz, end_hz, ms, harmonics=((1.0, 1.0),), attack_ms=2.0, curve=3.0):
    count = int(RATE * ms / 1000)
    envelope = _envelope(count, attack_ms, curve)
    samples = []
    phase = 0.0
    for i in range(count):
        freq = start_hz + (end_hz - start_hz) * (i / count)
        phase += 2 * math.pi * freq / RATE
        value = sum(level * math.sin(phase * mult) for mult, level in harmonics)
        samples.append(envelope[i] * value)
    return samples


def click(ms, curve=5.0):
    """A filtered noise burst: a key click rather than a tone."""
    random.seed(7)
    count = int(RATE * ms / 1000)
    envelope = _envelope(count, 1.0, curve)
    out, previous_in, previous_out = [], 0.0, 0.0
    for i in range(count):
        value = random.uniform(-1, 1)
        filtered = 0.92 * (previous_out + value - previous_in)
        out.append(envelope[i] * filtered)
        previous_in, previous_out = value, filtered
    return out


SOUNDS = {
    # navigation: the smallest mark that can still be heard
    'sergany_move': tone(950, 900, 25, curve=4.0),
    # focus: brighter and longer than a move, so landing never sounds like moving
    'sergany_focus': tone(1250, 1200, 38, harmonics=((1, 1.0), (2, 0.25)), curve=3.4),
    # activate: a short upward blip
    'sergany_activate': tone(700, 1150, 45, harmonics=((1, 1.0), (2, 0.18)), curve=3.0),
    # entering and leaving a list: two notes, rising then falling
    'sergany_list_start': tone(800, 800, 28, curve=4.5) + tone(1200, 1200, 32, curve=4.0),
    'sergany_list_end': tone(1200, 1200, 28, curve=4.5) + tone(800, 800, 32, curve=4.0),
    # typing: a click, nothing more
    'sergany_typing': click(12),
    # the only low sound in the set
    'sergany_error': tone(230, 210, 85, harmonics=((1, 1.0), (3, 0.3)), attack_ms=1.0, curve=2.2),
    # a selection changing
    'sergany_selection': tone(1500, 1500, 36, harmonics=((1, 1.0), (2, 0.12)), curve=4.2),
    # the edge of a control, and a switch being flipped
    'sergany_edge': tone(1800, 1800, 18, curve=5.0),
    'sergany_toggle': tone(600, 950, 50, harmonics=((1, 1.0), (2, 0.2)), curve=3.0),
}


def generate(destination):
    """Writes every earcon into destination and returns the file names."""
    destination = pathlib.Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    written = []
    for name, samples in SOUNDS.items():
        peak = max(1e-9, max(abs(sample) for sample in samples))
        gain = PEAK / peak
        data = b''.join(
            struct.pack('<h', int(max(-1.0, min(1.0, sample * gain)) * 32767))
            for sample in samples
        )
        path = destination / (name + '.wav')
        with wave.open(str(path), 'wb') as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(RATE)
            handle.writeframes(data)
        written.append(path.name)
    return written


if __name__ == '__main__':
    import sys
    print('\n'.join(generate(sys.argv[1] if len(sys.argv) > 1 else '.')))
