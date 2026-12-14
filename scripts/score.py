"""Programmed instrumental bed and foley with a narration-first mix."""

import math
from functools import lru_cache

import numpy as np
from scipy import signal
from scipy.io import wavfile
from speech import read

cache = lru_cache(None)
sr = 24000


def n(t):
    return int(round(t * sr))


def domain(t):
    return np.arange(n(t), dtype=np.float32) / sr


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


pi = math.pi
sin = np.sin
exp = np.exp
rng = np.random.default_rng(907)


def noise(t, h, l):
    return signal.sosfilt(
        signal.butter(2, [h, l], btype="bandpass", fs=sr, output="sos"), rng.normal(size=n(t))
    ).astype("f")


@cache
def tone(k, m):
    f0 = hz(m)
    if k == "keys":
        t = domain(2.72)
        z = t * (2 * pi * f0)
        env = (1 - exp(-t * 140)) * exp(-2.39 * t)
        x = env * (
            sin(z + 0.47 * sin(2 * z) * exp(-t * 7))
            + 0.22 * sin(2.002 * z) * exp(-t * 2.7)
            + 0.095 * sin(3.008 * z) * exp(-t * 3)
            + 0.19 * sin(0.9961 * z)
        ) + 0.047 * noise(2.72, 710, 2600) * exp(-t * 67)
    elif k == "pad":
        t = domain(3.9)
        z = t * (2 * pi * f0)
        env = np.minimum(1, t / 0.58) * np.minimum(1, (3.9 - t) / 1.31)
        x = env * (
            sin(z + 0.14 * sin(2 * z)) * 0.65
            + 0.3 * sin(1.0021 * z)
            + 0.27 * sin(0.997 * z)
            + 0.13 * sin(2.001 * z)
        )
    elif k == "low":
        t = domain(1.88)
        z = t * (2 * pi * f0)
        x = (sin(z + 0.41 * sin(z)) + 0.21 * sin(2 * z)) * exp(-1.61 * t) * (1 - exp(-28 * t))
    elif k == "dink":
        t = domain(0.84)
        z = t * (2 * pi * f0)
        x = (
            (sin(z) + 0.34 * sin(2.79 * z) * exp(-t * 16) + 0.13 * sin(4.09 * z) * exp(-t * 31))
            * exp(-7.3 * t)
            * (1 - exp(-870 * t))
        )
    elif k == "ping":
        t = domain(1.5)
        z = t * (2 * pi * f0)
        x = (
            (sin(z) + 0.26 * sin(2.001 * z) * exp(-4 * t) + 0.18 * sin(z * 1.005))
            * exp(-3.65 * t)
            * (1 - exp(-210 * t))
        )
    elif k == "hat":
        t = domain(0.124)
        x = noise(0.124, 5650, 9500) * exp(-t * 52)
    elif k == "kick":
        t = domain(0.49)
        x = sin(2 * pi * (53 * t + 1.87 * (1 - exp(-t * 44)))) * exp(-10 * t) * (1 - exp(-640 * t))
    elif k == "tok":
        t = domain(0.14)
        x = (
            0.76 * noise(0.14, 550, 3400)
            + 0.7 * sin(2 * pi * 428 * t)
            + 0.32 * sin(2 * pi * 802 * t)
        ) * exp(-t * 57)
    elif k == "clack":
        t = domain(0.254)
        x = (
            1.68 * noise(0.254, 246, 3908) + sin(2 * pi * 165 * t) + 0.4 * sin(2 * pi * 94 * t)
        ) * exp(-t * 27)
    elif k == "turn":
        t = domain(0.58)
        x = (noise(0.58, 385, 2300) * 0.62 + noise(0.58, 97, 510) * 2.6) * sin(pi * t / 0.58) ** 3
    elif k == "snare":
        t = domain(0.28)
        x = (noise(0.28, 1300, 5200) + 0.4 * sin(t * 2 * pi * 238)) * exp(-t * 28)
    return x.astype("f")


def note(t, k, m, a, pan=0):
    i = n(t)
    sig = tone(k, m)
    if i < 0 or i >= length:
        return
    stop = min(i + len(sig), length)
    x = sig[: stop - i] * a
    score[i:stop, 0] += x * np.sqrt(1 - pan)
    score[i:stop, 1] += x * np.sqrt(1 + pan)


def fx(t, k, m, a, pan=0):
    i = n(t)
    sig = tone(k, m)
    stop = min(i + len(sig), length)
    if i < 0 or i >= length:
        return
    x = sig[: stop - i] * a
    effects[i:stop, 0] += x * np.sqrt(1 - pan)
    effects[i:stop, 1] += x * np.sqrt(1 + pan)


def db(x):
    return round(10 * np.log10(1e-10 + (x * x).mean()), 2)


def mix(doc, out, music, voiced):
    global length, score, effects
    t = doc["length"]
    order = range(len(doc["scenes"]))
    poses = [s["at"] for s in doc["scenes"]]
    length = n(t)
    vo = np.zeros(length, "f")
    score = np.zeros((length, 2), "f")
    effects = np.zeros_like(score)
    for s in doc["scenes"]:
        for j, b in enumerate(s["beats"]):
            at = s["at"] + b["start"]
            if voiced:
                x = read(b["wav"])
                x = signal.sosfilt(signal.butter(2, 78, "highpass", fs=sr, output="sos"), x).astype(
                    "f"
                )
                x = x * (0.124 / max(0.01, np.sqrt(np.mean(x * x))))
                x = np.tanh(1.22 * x) / 1.12
                x[:120] *= np.linspace(0, 1, 120)
                x[-290:] *= np.linspace(1, 0, 290)
                vo[n(at) : n(at) + len(x)] = x
            if music and j:
                fx(at + 0.038, "dink", [69, 73, 76, 81][j % 4], 0.021, 0.12 * (-1) ** j)
    # A quiet, syncopated motif resolving into the major ninth
    chord = [
        (38, [50, 57, 61, 64, 69]),
        (45, [52, 57, 59, 61, 64]),
        (40, [52, 56, 59, 66, 71]),
        (42, [49, 57, 61, 64, 69]),
        (35, [50, 54, 57, 61, 66]),
        (38, [52, 54, 57, 61, 69]),
        (45, [52, 57, 61, 64, 71]),
        (40, [52, 57, 59, 64, 68]),
    ]
    beat = 60 / 98
    bar = beat * 4
    for j in range(int(t / bar) + 1):
        a = j * bar + 0.06
        bass, ch = chord[[0, 1, 2, 3, 4, 5, 6, 7, 0, 3, 1, 2, 4, 5, 7, 6][j % 16]]
        if a >= t - 5.8:
            break
        sec = order[np.searchsorted([poses[i] for i in order], a, side="right") - 1]
        quiet = doc["scenes"][sec]["type"] in ["hero", "evidence"]
        energy = 0.8 if quiet else 1.0
        for k, key in enumerate(ch[:-1]):
            note(a + 0.052 * k, "pad", key, 0.0105 * energy, [-0.4, -0.79, 0.65, 0.3][k])
        note(a, "low", bass, 0.024 * energy)
        if not quiet and j % 4 != 3:
            note(a + beat * 2.54, "low", bass + 7, 0.010)
        pat = [
            [(0, 1), (1.5, 3), (2, 2), (3.25, 4)],
            [(0, 0), (0.75, 2), (2.5, 1)],
            [(0.5, 4), (1, 3), (2.25, 2), (3.5, 1)],
            [(0, 3), (2.5, 1)],
        ][j % 4]
        for k, (b, key) in enumerate(pat):
            if quiet and k % 2:
                continue
            note(
                a + b * beat,
                "keys",
                ch[key] + (12 if (j // 4 % 3 == 0 and key < 3) else 0),
                (0.019 if not k else 0.013) * energy,
                [-0.26, 0.24, -0.42, 0.51][k],
            )
        if j % 4 == 0:
            note(a, "ping", ch[3] + 12, 0.011, -0.2)
        if quiet or j % 8 == 7:
            continue
        for b in [[0, 2.50], [0, 2, 3.33], [0, 1.5, 2.55], [0, 2]][j % 4]:
            note(a + b * beat, "kick", 0, 0.026 * energy)
        for b in [1, 3]:
            note(a + b * beat, "snare", 0, 0.009 * energy, 0.12)
        for b in [0, 0.5, 1.55, 2, 2.5, 3.55]:
            note(
                a + b * beat, "hat", 0, (0.0058 if b % 1 else 0.0036) * energy, (-1) ** int(b) * 0.4
            )
    for j, (at, m) in enumerate(zip([5.4, 4.7, 3.9, 3.3, 2.7, 2.43], [50, 57, 61, 64, 69, 76])):
        note(t - at, "keys", m, 0.022 if j < 4 else 0.032, 0.16 * (j - 2.5))
    for key in [50, 57, 61, 64]:
        note(t - 4.1, "pad", key, 0.012)
    note(t - 3.97, "low", 38, 0.021)

    for i in order:
        if i:
            fx(poses[i] - 0.42, "turn", 0, 0.038, -0.06)
            fx(poses[i] + 0.031, "dink", 69 if i % 2 else 73, 0.032, 0.08)
    fx(0.23, "ping", 81, 0.043, -0.15)
    fx(0.39, "ping", 76, 0.036, 0.16)
    for delay, g in [(0.287, 0.14), (0.443, 0.085), (0.793, 0.05)]:
        score[n(delay) :, 0] += score[: -n(delay), 1] * g
        score[n(delay) :, 1] += score[: -n(delay), 0] * g

    if music:
        score *= min(4.0, (0.017 if voiced else 0.057) / max(1e-6, np.sqrt(np.mean(score**2))))
        tail = min(length, n(1.38))
        score[-tail:] *= np.linspace(1, 0, tail)[:, None]
        dry = score + effects
    else:
        dry = np.zeros_like(score)
    final = dry + vo[:, None]
    final *= min(1.15, 0.84 / max(np.max(abs(final)), 0.01))
    print(
        "Voice, instrumental, mix dBFS and peak amplitude:",
        db(vo),
        db(dry),
        db(final),
        abs(final).max(),
    )
    wavfile.write(out / "mix.wav", sr, (final * 32767).astype("<i2"))
    del score, effects
