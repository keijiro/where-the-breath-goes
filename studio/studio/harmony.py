"""Chord symbols, rootless voicings with voice leading, and a walking-bass generator."""
from __future__ import annotations

import random
import re

STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)

# quality -> (chord tones, scale, two rootless/colour voicings)
Q = {
    "": ([0, 4, 7], [0, 2, 4, 5, 7, 9, 11], [[4, 7, 12], [7, 12, 16]]),
    "add9": ([0, 2, 4, 7], [0, 2, 4, 5, 7, 9, 11], [[4, 7, 14], [7, 14, 16]]),
    "6": ([0, 4, 7, 9], [0, 2, 4, 5, 7, 9, 11], [[4, 7, 9, 14], [9, 14, 16, 19]]),
    "maj7": ([0, 4, 7, 11], [0, 2, 4, 6, 7, 9, 11], [[4, 7, 11, 14], [11, 14, 16, 19]]),
    "maj9": ([0, 2, 4, 7, 11], [0, 2, 4, 6, 7, 9, 11], [[4, 7, 11, 14], [11, 14, 16, 19]]),
    "maj7#11": ([0, 4, 6, 7, 11], [0, 2, 4, 6, 7, 9, 11], [[4, 6, 11, 14], [11, 14, 16, 18]]),
    "m": ([0, 3, 7], [0, 2, 3, 5, 7, 8, 9, 10], [[3, 7, 12], [7, 12, 15]]),
    "m6": ([0, 3, 7, 9], [0, 2, 3, 5, 7, 9, 11], [[3, 7, 9, 14], [9, 14, 15, 19]]),
    "min6": ([0, 3, 7, 9], [0, 2, 3, 5, 7, 9, 11], [[3, 7, 9, 12], [9, 12, 15, 19]]),       # m6 without the ninth
    "m7": ([0, 3, 7, 10], [0, 2, 3, 5, 7, 9, 10], [[3, 7, 10, 12], [10, 12, 15, 19]]),
    "m9": ([0, 2, 3, 7, 10], [0, 2, 3, 5, 7, 9, 10], [[3, 7, 10, 14], [10, 14, 15, 19]]),
    "m11": ([0, 2, 3, 5, 7, 10], [0, 2, 3, 5, 7, 9, 10], [[3, 5, 10, 14], [10, 14, 17, 19]]),
    "m7b5": ([0, 3, 6, 10], [0, 1, 3, 5, 6, 8, 10], [[3, 6, 10, 12], [10, 12, 15, 18]]),
    "dim7": ([0, 3, 6, 9], [0, 2, 3, 5, 6, 8, 9, 11], [[3, 6, 9, 12], [9, 12, 15, 18]]),
    "7": ([0, 4, 7, 10], [0, 2, 4, 5, 7, 9, 10], [[4, 7, 10, 12], [10, 12, 16, 19]]),
    "9": ([0, 2, 4, 7, 10], [0, 2, 4, 5, 7, 9, 10], [[4, 7, 10, 14], [10, 14, 16, 19]]),
    "13": ([0, 2, 4, 7, 9, 10], [0, 2, 4, 5, 7, 9, 10], [[4, 9, 10, 14], [10, 14, 16, 21]]),
    "7#11": ([0, 2, 4, 6, 7, 9, 10], [0, 2, 4, 6, 7, 9, 10], [[4, 9, 10, 14], [10, 14, 16, 18]]),
    "7b9": ([0, 1, 4, 7, 10], [0, 1, 3, 4, 5, 7, 8, 10], [[4, 8, 10, 13], [10, 13, 16, 20]]),
    "7alt": ([0, 1, 3, 4, 8, 10], [0, 1, 3, 4, 6, 7, 8, 10], [[4, 8, 10, 15], [10, 15, 16, 20]]),
    "7sus": ([0, 5, 7, 10], [0, 2, 5, 7, 9, 10], [[5, 10, 14, 19], [10, 14, 17, 21]]),
    "13sus": ([0, 2, 5, 7, 9, 10], [0, 2, 5, 7, 9, 10], [[5, 9, 10, 14], [10, 14, 17, 21]]),
    "aug": ([0, 4, 8], [0, 2, 4, 6, 8, 10], [[0, 4, 8, 12], [4, 8, 12, 16]]),
    "sus4": ([0, 5, 7], [0, 2, 4, 5, 7, 9, 10], [[5, 7, 12], [7, 12, 17]]),
    "5": ([0, 7], [0, 2, 3, 4, 5, 7, 8, 9, 10], [[0, 7, 12], [7, 12, 19]]),
}


def parse(sym):
    """'Gm7b5/Db' -> (root pc, quality, bass pc)"""
    body, _, bass = sym.partition("/")
    m = re.match(r"([A-G])([#b]?)(.*)", body)
    pc = lambda n, a: (STEP[n] + {"#": 1, "b": -1, "": 0}[a]) % 12
    root = pc(m[1], m[2])
    if m[3] not in Q:
        raise ValueError(f"unknown chord quality {m[3]!r} in {sym!r}")
    b = pc(bass[0], bass[1:]) if bass else root
    return root, m[3], b


def transpose(sym, k):
    r, q, b = parse(sym)
    n = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    return n[(r + k) % 12] + q + (f"/{n[(b + k) % 12]}" if b != r else "")


def tones(sym):
    r, q, b = parse(sym)
    return {(r + i) % 12 for i in Q[q][0]} | {b}


def scale(sym):
    r, q, b = parse(sym)
    return {(r + i) % 12 for i in Q[q][1]} | {b}


def voicing(sym, prev=None, centre=62, lo=50, hi=76):
    """Pick the rootless voicing that moves least from the previous one."""
    r, q, _ = parse(sym)
    best = None
    for form in Q[q][2]:
        for o in range(2, 8):
            v = [12 * o + r + i for i in form]
            if min(v) < lo or max(v) > hi:
                continue
            mid = sum(v) / len(v)
            cost = 0.35 * abs(mid - centre)
            if prev:
                a, b = sorted(prev), sorted(v)
                n = min(len(a), len(b))
                cost += sum(abs(x - y) for x, y in zip(a[-n:], b[-n:])) / n + 0.8 * abs(b[-1] - a[-1])
            if best is None or cost < best[0]:
                best = (cost, v)
    if best is None:
        raise ValueError(f"no voicing for {sym} within {lo}-{hi}")
    return best[1]


def walk(chart, lo=31, hi=52, seed=1, start=None):
    """Walking bass: chart = [(beat, dur, symbol)]. Roots on arrivals, chord tones inside, chromatic approaches."""
    rng = random.Random(seed)
    out, last, direction = [], start or 43, 1

    def near(pc, ref):
        c = [p for p in range(lo, hi + 1) if p % 12 == pc]
        return min(c, key=lambda p: (abs(p - ref), rng.random()))

    for i, (t, d, sym) in enumerate(chart):
        r, q, b = parse(sym)
        nxt = parse(chart[(i + 1) % len(chart)][2])[2]
        n = int(round(d))
        cur = near(b, last)
        line = [cur]
        target = near(nxt, cur + direction * 5)
        if target == cur:
            opts = [p for p in range(lo, hi + 1) if p % 12 == nxt and p != cur]
            target = min(opts, key=lambda p: abs(p - cur)) if opts and nxt != b else cur
        ct = Q[q][0]
        sc = sorted(Q[q][1])
        for k in range(1, n):
            left = n - k
            if left == 1:      # approach note into the next arrival
                opts = [target - 1, target + 1, target + 2 if (target + 2 - r) % 12 in sc else target - 1]
                opts = [o for o in opts if lo <= o <= hi and o != line[-1]] or [target + 1]
                line.append(min(opts, key=lambda p: abs(p - line[-1]) + rng.random() * 2.5))
            else:
                want = line[-1] + (target - line[-1]) / left
                pool = [p for p in range(max(lo, line[-1] - 7), min(hi, line[-1] + 7) + 1)
                        if (p - r) % 12 in (ct if k % 2 == 0 else sc) and p != line[-1] and (len(line) < 2 or p != line[-2])]
                pool = pool or [line[-1] + 2]
                line.append(min(pool, key=lambda p: abs(p - want) * 0.7 + (abs(p - line[-1]) > 5) * 2 + rng.random() * 2.2))
        out += [(t + k, p) for k, p in enumerate(line)]
        direction = 1 if target > line[-1] else -1
        if line[-1] > hi - 4:
            direction = -1
        if line[-1] < lo + 4:
            direction = 1
        last = line[-1]
    return out
