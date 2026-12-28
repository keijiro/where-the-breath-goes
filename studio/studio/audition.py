"""Audition the patches a song uses: sounding pitch, tuning and attack time, measured from a single rendered note.

usage: uv run python -m studio.audition songs/where_breath_goes
"""
from __future__ import annotations

import importlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .render import PRE, ROOT, SR, render_part
from .score import Section, name


def f0(x, expect):
    """Autocorrelation pitch near the expected note: -> offset in semitones (searches +-2 octaves)."""
    x = x - x.mean()
    n = len(x)
    ac = np.fft.irfft(np.abs(np.fft.rfft(x * np.hanning(n), 2 * n)) ** 2)[:n]
    ac /= ac[0] + 1e-12
    e = 440 * 2 ** ((expect - 69) / 12)
    lags = np.arange(max(8, int(SR / (e * 4.3))), min(n - 2, int(SR / (e / 4.3))))
    v = ac[lags] * n / (n - lags)
    good = [i for i in range(1, len(v) - 1) if v[i] > v[i - 1] and v[i] >= v[i + 1] and v[i] > 0.93 * v.max()]
    i = good[0] if good else int(v.argmax())
    a, b, c = ac[lags[i] - 1], ac[lags[i]], ac[lags[i] + 1]
    lag = lags[i] + 0.5 * (a - c) / (a - 2 * b + c + 1e-12)
    return 12 * np.log2(SR / lag / e)


def audition(patch, p, vel):
    s = Section("audition", bars=2, tempo=120)
    part = s.part(f"{patch[0]}_{patch[1]}_{p}_{vel}", patch, human=(0, 0), accent=0, gate=1.0)
    part.add(0, 6, p, vel)
    x = render_part(part).mean(axis=1)
    i = int(PRE * SR)
    win = 240
    e = np.sqrt(np.convolve(x[i:i + SR] ** 2, np.ones(win) / win, "same"))
    att = np.argmax(e > 0.5 * e[:SR // 2].max()) / SR * 1000
    return att, f0(x[i + int(0.12 * SR):i + int(0.42 * SR)], p)


def main():
    sys.path.insert(0, str(ROOT))
    pkg = Path(sys.argv[1]).as_posix().strip("/").replace("/", ".")
    song = importlib.import_module(f"{pkg}.song")
    jobs = {}
    for m in song.SECTIONS:
        for q in importlib.import_module(f"{pkg}.{m}").make().parts:
            if q.notes and not (q.drum or q.mix.get("ignore") or q.mix.get("singer")):
                p = int(np.median([n.p for n in q.notes]))
                v = int(np.median([n.v for n in q.notes]))
                jobs[f"{m}.{q.name}"] = (q.patch, p, 50 + int(v * .55) if q.expr else v, q.push)
    with ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda j: audition(*j[:3]), jobs.values()))
    for (k, (patch, p, v, push)), (att, off) in sorted(zip(jobs.items(), res), key=lambda r: -r[1][0]):
        flag = "  <-- pitch" if abs(off) > 0.35 else ""
        print(f"{k:<28} {patch[0]:>3}:{patch[1]:03d} {name(p):<4} v{v:<4} attack {att:4.0f} ms  pitch {off:+6.2f} st{flag}")


if __name__ == "__main__":
    main()
