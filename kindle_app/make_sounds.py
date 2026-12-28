"""Synthesizes the alarm sounds (no recordings, so nothing to license or download).

Writes birds.mp3 and insects.mp3 (60 s, getting louder for 20 s) for alarms, and
birds-short.mp3 and insects-short.mp3 (7 s) for the hourly chime. Needs numpy and ffmpeg.
"""
import subprocess
from pathlib import Path

import numpy as np

RATE = 44100
HERE = Path(__file__).parent
rng = np.random.default_rng(7)


def note(freqs, seconds, trill=0.0, depth=0.0):
    """One whistled note gliding through freqs, with a soft second harmonic."""
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    f = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(freqs)), freqs)
    f = f + depth * np.sin(2 * np.pi * trill * t)
    phase = 2 * np.pi * np.cumsum(f) / RATE
    fade = np.minimum(1, np.minimum(t, t[::-1]) / min(0.012, seconds / 3))
    return (np.sin(phase) + 0.18 * np.sin(2 * phase)) * fade * np.sin(np.pi * np.linspace(0.04, 0.96, n)) ** 0.6


def silence(seconds):
    return np.zeros(int(RATE * seconds))


def sparrow():
    return np.concatenate([np.concatenate([note([3300, 4700, 3500], rng.uniform(.05, .08)), silence(rng.uniform(.07, .13))])
                           for _ in range(rng.integers(3, 6))])


def warbler():
    base = rng.uniform(2600, 3000)
    parts = [note([base, base * 1.02], .28), silence(.05)]
    for ratio in ([1.5, 1.1], [1.15, 1.6], [1.6, 1.2, 1.4]):
        parts += [note([base * r for r in ratio], .12), silence(.03)]
    return np.concatenate(parts)


def robin():
    return np.concatenate([np.concatenate([note(rng.uniform(2200, 3600, 3), rng.uniform(.1, .2), 28, 120), silence(.05)])
                           for _ in range(4)])


def tit():
    return np.concatenate([np.concatenate([note([4300, 4200], .11), silence(.03), note([3300, 3250], .14), silence(.06)])
                           for _ in range(3)])


def place(track, sound, at, gain):
    start = int(at * RATE)
    end = min(len(track), start + len(sound))
    if end > start:
        track[start:end] += gain * sound[:end - start]


def echo(track):
    out = track.copy()
    for delay, gain in ((.031, .22), (.067, .15), (.113, .1), (.181, .06)):
        n = int(delay * RATE)
        out[n:] += gain * track[:-n]
    return out


def birds(seconds):
    track = np.zeros(int(RATE * seconds))
    # The nearest bird sings steadily; the others answer from further away.
    for songs, gap, gain in (((warbler, robin), 2.6, .8), ((sparrow, tit), 1.9, .45), ((tit, robin, sparrow), 3.1, .22)):
        at = rng.uniform(0, .4)
        while at < seconds - 1:
            song = songs[rng.integers(len(songs))]()
            place(track, song, at, gain)
            at += len(song) / RATE + rng.uniform(.3, 1) * gap * .6
    return echo(track)


def cricket(seconds, tone, chirps, pulses, offset, gain):
    track = np.zeros(int(RATE * seconds))
    pulse = note([tone * .985, tone], .017)
    at = offset
    while at < seconds - .2:
        for i in range(pulses):
            place(track, pulse, at + i * .028, gain * (.6 + .4 * i / pulses))
        at += 1 / chirps + rng.normal(0, .008)
    return track


def insects(seconds):
    t = np.arange(int(RATE * seconds)) / RATE
    track = (cricket(seconds, 4400, 2.4, 4, .1, .85) + cricket(seconds, 3900, 1.9, 3, .32, .45)
             + cricket(seconds, 4900, 2.9, 3, .2, .25))
    # A bush cricket further off: a steady, slowly swelling buzz.
    buzz = np.sin(2 * np.pi * 5600 * t) * np.maximum(0, np.sin(2 * np.pi * 42 * t)) ** 2
    return echo(track) + .07 * buzz * (.5 + .5 * np.sin(2 * np.pi * t / 9))


def save(name, track, rise):
    track = track / np.max(np.abs(track)) * .89
    t = np.arange(len(track)) / RATE
    if rise:
        track = track * 10 ** (np.minimum(0, -18 + 18 * t / rise) / 20)
    track = track * np.minimum(1, (t[-1] - t) / .4)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(RATE), '-ac', '1', '-i', '-',
                    '-b:a', '96k', '-map_metadata', '-1', str(HERE / (name + '.mp3'))],
                   input=(track * 32767).astype('<i2').tobytes(), check=True)


save('birds', birds(60), 20)
save('insects', insects(60), 20)
save('birds-short', birds(7), 0)
save('insects-short', insects(7), 0)
