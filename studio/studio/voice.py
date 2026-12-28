"""A singing voice made from a sawtooth stem: vowel formants and consonants follow the lyric of each note.

SpessaSynth Core supplies pitch, vibrato and glides (GeneralUser's plain Saw Wave stands in for the vocal folds); this module is
the mouth. It is a formant synthesiser from the 1980s in spirit: a guide vocal, not a singer.
"""
from __future__ import annotations

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

from .render import SR

#        F1    F2    F3    F4    F5
VOWEL = {"a": (820, 1350, 2850, 3900, 4900), "i": (330, 2650, 3350, 4200, 5100), "u": (400, 1450, 2750, 3900, 4900),
         "e": (530, 2150, 2950, 4000, 4950), "o": (520, 950, 2800, 3900, 4900), "N": (300, 1250, 2600, 3700, 4800)}
WIDTH = (110, 140, 200, 280, 380)
ROWS = {"": "あいうえお", "k": "かきくけこ", "s": "さ_すせそ", "t": "た__てと", "n": "なにぬねの", "h": "はひ_へほ", "m": "まみむめも",
        "r": "らりるれろ", "g": "がぎぐげご", "z": "ざ_ずぜぞ", "d": "だ__でど", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ"}
KANA = {k: (c, v) for c, row in ROWS.items() for k, v in zip(row, "aiueo") if k != "_"}
KANA |= {"し": ("sh", "i"), "ち": ("ch", "i"), "つ": ("ts", "u"), "ふ": ("h", "u"), "じ": ("j", "i"), "や": ("y", "a"), "ゆ": ("y", "u"),
         "よ": ("y", "o"), "わ": ("w", "a"), "を": ("", "o"), "ん": ("", "N"), "ぢ": ("j", "i"), "づ": ("z", "u")}
SMALL = {"ゃ": "a", "ゅ": "u", "ょ": "o"}
# consonant: (closure ms, noise ms, noise level, noise centre Hz, noise width in octaves)
NOISE = {"k": (28, 22, .30, 2300, .7), "t": (30, 16, .30, 5200, .8), "p": (32, 12, .22, 1300, 1.2), "s": (0, 75, .30, 7200, .55), "sh": (0, 78, .34, 3900, .6),
         "ch": (26, 48, .34, 4200, .6), "ts": (26, 42, .30, 7000, .6), "h": (0, 55, .16, 1700, 1.3), "z": (0, 45, .14, 6500, .6), "j": (12, 40, .18, 3800, .6),
         "g": (26, 8, .10, 2000, .8), "d": (26, 8, .10, 4000, .9), "b": (28, 6, .08, 900, 1.2)}
HOP, NPER = 256, 1024


def phoneme(mora, last):
    k = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in mora)
    if k == "ー":
        return "", last
    if k == "っ":
        return "Q", last
    c, v = KANA[k[0]]
    if len(k) > 1:
        v = SMALL.get(k[1], v)
        c = c if c in ("sh", "ch", "j") else c + "y"
    return c, v


def sing(x, notes, seed=5):
    """notes: [(start, end, midi pitch, mora)] in seconds of the stem."""
    f, t, z = signal.stft(x.T, SR, nperseg=NPER, noverlap=NPER - HOP)
    T = len(t)
    form = np.tile(np.log(np.array(VOWEL["a"], float))[:, None], (1, T))
    voiced, dull = np.ones(T), np.zeros(T)
    noise = np.zeros((len(f), T))
    at = lambda s: int(np.clip(round(s * SR / HOP), 0, T - 1))
    lf = np.log2(np.maximum(f, 20))
    last = "a"
    for a, b, p, mora in notes:
        c, v = phoneme(mora, last)
        last = v if v != "N" else last
        F = np.array(VOWEL[v], float)
        F[0] = max(F[0], 440 * 2 ** ((p - 69) / 12) * 1.04)          # singers open the mouth when the pitch passes F1
        F[1] = max(F[1], F[0] * 1.35)
        i, j = at(a - 0.012), at(b + 0.12)
        form[:, i:j] = np.log(F)[:, None]
        dull[i:j] = 0.55 if v == "N" else 0
        if c in ("y", "w") or c.endswith("y") and c != "y":
            G = np.log(np.array(VOWEL["i" if c != "w" else "u"], float))
            k0, k1 = at(a - 0.035), at(a + 0.05)
            form[:, k0:k1] = G[:, None]
        if c == "Q":
            voiced[at(a + (b - a) * 0.45):at(b)] = 0.03
        if c[:1] in ("m", "n"):
            k0, k1 = at(a - 0.055), at(a + 0.006)
            form[:, k0:k1] = np.log(np.array(VOWEL["N"], float))[:, None]
            dull[k0:k1], voiced[k0:k1] = 0.8, 0.5
        if c[:1] == "r":
            voiced[at(a - 0.026):at(a + 0.004)] = 0.3
        k0, k1 = at(a - 0.006), at(a + 0.006)                         # hide the click of the retriggered oscillator
        voiced[k0:k1 + 1] = np.minimum(voiced[k0:k1 + 1], 0.55)
        n = NOISE.get(c.rstrip("y") if c not in NOISE else c)
        if n:
            shut, hiss, lev, fc, w = n
            k0, k1, k2 = at(a - (shut + hiss) / 1000), at(a - hiss / 1000), at(a + 0.008)
            voiced[k0:k2] = 0.5 if c in ("z", "j", "g", "d", "b") else 0.04
            shape = np.exp(-((lf - np.log2(fc)) / w) ** 2)
            noise[:, k1:max(k1 + 1, k2)] += shape[:, None] * lev
    form = np.exp(gaussian_filter1d(form, 2.6, axis=1))
    voiced, dull = gaussian_filter1d(voiced, 1.0), gaussian_filter1d(dull, 2.0)
    H = np.ones((len(f), T))
    for k, w in enumerate(WIDTH):
        F = form[k][None, :]
        r = f[:, None] / F
        H *= 1 / np.sqrt((1 - r ** 2) ** 2 + (r * w * 1.5 / F * (1 + 0.6 * (k > 1))) ** 2)
    H *= np.maximum(f, 200)[:, None] ** 0.35                     # pressed phonation: less spectral tilt than a bare sawtooth
    H *= 1 / (1 + dull[None, :] * np.clip((f[:, None] - 500) / 700, 0, 6))
    src = np.abs(z).mean(axis=0)
    e_in = np.sqrt((src ** 2).sum(axis=0) + 1e-12)
    y = z * H[None]
    e_out = np.sqrt((np.abs(y).mean(axis=0) ** 2).sum(axis=0) + 1e-12)
    y *= (e_in / e_out)[None, None] ** 0.8 * voiced[None, None]       # keep the vowels nearly equal in power
    hold = np.ones(T)                                                 # the patch decays like a synth; a singer holds the note
    for a, b, _, _ in notes:
        i, j = at(a - 0.006), at(b - 0.012)
        if j - i > 3:
            seg = np.maximum(e_in[i:j], 1e-9)
            swell = 1 + 0.12 * np.sin(np.pi * np.linspace(0.1, 0.95, j - i)) * min(1, (b - a) / 0.6)
            hold[i:j] = np.clip((np.median(seg) / seg) ** 0.85, 0.5, 1.7) * swell
    y *= gaussian_filter1d(hold, 1.2)[None, None]
    ref = np.percentile(e_in[e_in > e_in.max() * 0.05], 60)
    rng = np.random.default_rng(seed)
    air = rng.normal(size=(2,) + noise.shape) + 1j * rng.normal(size=(2,) + noise.shape)
    y = y + air * gaussian_filter1d(noise, 0.7, axis=1)[None] * ref / np.sqrt(len(f)) * 2.2
    y = y + air * H[None] / (H ** 2).sum(axis=0)[None, None] ** 0.5 * (e_in * voiced)[None, None] * 0.018      # breath
    _, out = signal.istft(y, SR, nperseg=NPER, noverlap=NPER - HOP)
    out = out.T
    return np.pad(out, ((0, max(0, len(x) - len(out))), (0, 0)))[:len(x)]
