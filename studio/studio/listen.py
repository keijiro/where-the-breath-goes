"""Score diagnostics, audio measurements, piano rolls and mastering overview."""
from __future__ import annotations

import numpy as np
from scipy import signal

from . import harmony
from .mix import lufs
from .render import PRE, SR
from .score import name

BANDS = [("sub", 20, 60), ("bass", 60, 200), ("lowmid", 200, 500), ("mid", 500, 2000), ("himid", 2000, 6000), ("air", 6000, 16000)]


def balance(x):
    f, p = signal.welch(x.mean(axis=1), SR, nperseg=8192)
    tot = p[(f > 20) & (f < 16000)].sum()
    return {n: 10 * np.log10(p[(f >= a) & (f < b)].sum() / tot + 1e-9) for n, a, b in BANDS}


def _pitched(sec):
    for p in sec.parts:
        if not p.drum and not p.mix.get("ignore"):
            for n in p.notes:
                yield p, n


def clashes(sec, min_beats=0.45):
    """Long notes outside the written chord's scale, and minor-ninth/semitone rubs between parts."""
    out, seen = [], set()
    notes = sorted(((p.name, n) for p, n in _pitched(sec)), key=lambda x: x[1].t)
    for pn, n in notes:
        if not sec.chart:
            break
        # judge a note by the chord it spends most of its time in
        best = max(sec.chart, key=lambda c: min(n.t + n.d, c[0] + c[1]) - max(n.t, c[0]))
        sym, ov = best[2], min(n.t + n.d, best[0] + best[1]) - max(n.t, best[0])
        key = (round(n.t, 2), n.p % 12)
        if ov * 60 / sec.bpm(n.t) > 0.24 and n.p % 12 not in harmony.scale(sym) and key not in seen:
            seen.add(key)
            out.append((n.t, f"bar {n.t / sec.meter + 1:6.2f}  {pn:<12} {name(n.p):<4} len {n.d:.2f} is outside {sym}"))
    for i, (a, x) in enumerate(notes):
        for b, y in notes[i + 1:]:
            if y.t >= x.t + x.d:
                break
            iv = abs(x.p - y.p)
            ov = min(x.t + x.d, y.t + y.d) - y.t
            if (iv == 1 or (iv % 12 == 1 and iv < 40)) and ov * 60 / sec.bpm(y.t) > 0.3 and ov >= min_beats:
                lo, hi = (x, y) if x.p < y.p else (y, x)
                sym = sec.chord_at(y.t)
                key = (round(y.t * 2), lo.p % 12, hi.p % 12)
                if key in seen or (sym and lo.p % 12 in harmony.tones(sym) and hi.p % 12 in harmony.tones(sym) and iv != 13):
                    continue
                seen.add(key)
                out.append((y.t, f"bar {y.t / sec.meter + 1:6.2f}  {a}/{b} rub {name(lo.p)}-{name(hi.p)} for {ov:.2f} beats over {sym}"))
    return [m for _, m in sorted(out)]


def parallels(sec, voices):
    """Consecutive perfect fifths and octaves between the given monophonic parts."""
    out = []
    grid = np.arange(0, sec.beats, 0.25)
    lines = {}
    for v in voices:
        part = next(p for p in sec.parts if p.name == v)
        g = np.full(len(grid), -1)
        for n in part.notes:
            g[(grid >= n.t - 1e-6) & (grid < n.t + n.d - 1e-6)] = n.p
        lines[v] = g
    for i, a in enumerate(voices):
        for b in voices[i + 1:]:
            x, y = lines[a], lines[b]
            for k in range(1, len(grid)):
                if min(x[k], y[k], x[k - 1], y[k - 1]) < 0 or x[k] == x[k - 1] or y[k] == y[k - 1]:
                    continue
                p, q = abs(x[k - 1] - y[k - 1]) % 12, abs(x[k] - y[k]) % 12
                if p == q and q in (0, 7):
                    out.append(f"bar {grid[k] / sec.meter + 1:.2f}: {a}/{b} parallel {'octave' if q == 0 else 'fifth'} "
                               f"{name(x[k - 1])}-{name(x[k])} over {name(y[k - 1])}-{name(y[k])}")
    return out


def audibility(solo, lead):
    """How far the lead sits above everything else, measured in the bands where the lead itself lives (dB)."""
    x = solo[lead]
    rest = sum(v for k, v in solo.items() if k != lead)
    f, _, X = signal.stft(x.mean(axis=1), SR, nperseg=4096)
    _, _, R = signal.stft(rest.mean(axis=1), SR, nperseg=4096)
    X, R = np.abs(X) ** 2, np.abs(R) ** 2
    act = X.sum(axis=0) > X.sum(axis=0).max() * 1e-3
    w = X[:, act]
    snr = 10 * np.log10((w + 1e-12) / (R[:, act] + 1e-12))
    band = (f > 180) & (f < 7000)
    top = np.sort(np.where(band[:, None], w, 0), axis=0)[-12:]       # the partials the ear follows
    thr = top[0]
    vals = [np.average(snr[band, j][w[band, j] >= thr[j]]) for j in range(w.shape[1]) if thr[j] > 0]
    return float(np.median(vals)) if vals else float("nan")


def intonation(x, notes):
    """Pitch of every longer sung note against the score, measured by autocorrelation -> [(start, pitch, mora, cents or None)]"""
    n, out = 4096, []
    win = np.hanning(n)
    rw = np.fft.irfft(np.abs(np.fft.rfft(win, 4 * n)) ** 2)[:600]
    x = x.mean(axis=1)
    for a, b, p, mora in notes:
        c = int((a + b) / 2 * SR)
        s = x[c - n // 2:c + n // 2]
        if b - a < 0.17 or mora in "っッ" or len(s) < n:
            continue
        r = np.fft.irfft(np.abs(np.fft.rfft((s - s.mean()) * win, 4 * n)) ** 2)[:600] / rw
        f = 440 * 2 ** ((p - 69) / 12)
        lo, hi = max(2, int(SR / f / 2.3)), min(598, int(SR / f * 2.3))
        k = np.arange(lo, hi)
        k = k[(r[k] > r[k - 1]) & (r[k] >= r[k + 1])]
        k = k[r[k] > 0.88 * r[k].max()] if len(k) else k
        if not len(k) or r[k[0]] < 0.3 * r[0]:
            out.append((a, p, mora, None))
            continue
        i = k[0]
        d = 0.5 * (r[i - 1] - r[i + 1]) / (r[i - 1] - 2 * r[i] + r[i + 1])
        out.append((a, p, mora, 1200 * np.log2(SR / (i + d) / f)))
    return out


def report(sec, mix, solo):
    a, b = int(PRE * SR), int((PRE + sec.seconds) * SR)
    body = mix[a:b]
    bal = balance(body)
    corr = np.corrcoef(body[:, 0], body[:, 1])[0, 1]
    st = 3 * SR
    short = [lufs(body[i:i + st]) for i in range(0, max(1, len(body) - st + 1), SR)]
    out = [f"== {sec.title}  ({sec.bars} bars, {sec.seconds:.1f} s)",
           f"   loudness {lufs(body):.1f} LUFS, short-term {min(short):.1f}..{max(short):.1f}, "
           f"peak {20 * np.log10(np.abs(body).max()):.1f} dB, L/R corr {corr:.2f}",
           "   balance  " + "  ".join(f"{k} {v:.1f}" for k, v in bal.items())]
    lev = sorted(((lufs(v[a:b]), k) for k, v in solo.items()), reverse=True)
    out.append("   stems    " + "  ".join(f"{k} {v:.0f}" for v, k in lev))
    for p in sec.parts:
        if p.mix.get("singer") and p.name in solo:
            ck = intonation(solo[p.name], [(a + PRE, b + PRE, q, n.lyric) for a, b, q, _, n in p.played if n.lyric])
            off = [c for c in ck if c[3] is None or abs(c[3]) > 100]
            out.append(f"   singer   {p.name}: {len(ck)} notes measured, median error "
                       f"{np.median([abs(c[3]) for c in ck if c[3] is not None]):.0f} cents, {len(off)} beyond a semitone or unpitched")
            out += [f"            bar {sec.beat(a - PRE) / sec.meter + 1:6.2f}  {name(q)} {m} "
                    + ("no clear pitch" if c is None else f"{c:+.0f} cents") for a, q, m, c in off[:20]]
    leads = [p.name for p in sec.parts if p.mix.get("lead") and p.name in solo]
    if not sec.marks:
        out += [f"   lead     {k}: {audibility(solo, k):+.1f} dB over the rest" for k in leads]
    for i, (bar, label) in enumerate(sec.marks):
        end = sec.marks[i + 1][0] if i + 1 < len(sec.marks) else sec.bars + 1
        u, v = (int((PRE + sec.time((x - 1) * sec.meter)) * SR) for x in (bar, end))
        cut = {k: s[u:v] for k, s in solo.items() if np.abs(s[u:v]).max() > 1e-4}
        lev = sorted(((lufs(s), k) for k, s in cut.items()), reverse=True)
        lead = "  ".join(f"{k} {audibility(cut, k):+.1f}" for k in leads if k in cut and lufs(cut[k]) > -40)
        out.append(f"   [{bar:3d}-{end - 1:3d}] {label:<14} {lufs(mix[u:v]):6.1f} LUFS  "
                   + " ".join(f"{k} {x:.0f}" for k, x in balance(mix[u:v]).items()) + f"  | lead {lead or '-'}")
        out.append("        " + "  ".join(f"{k} {x:.0f}" for x, k in lev[:16]))
    return "\n".join(out)


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["font.family"] = ["Hiragino Sans", "DejaVu Sans"]       # section names may be Japanese
    import matplotlib.pyplot as plt
    return plt


def roll(sec, path, first=1, last=None):
    """Piano roll of one section (or bars first..last of it), one colour per part, chord symbols on top."""
    plt = _plt()
    last = last or sec.bars
    b0, b1 = (first - 1) * sec.meter, last * sec.meter
    here = lambda p: any(b0 - 1e-6 <= n.t < b1 for n in p.notes)
    parts = [p for p in sec.parts if here(p) and not p.drum]
    drums = [p for p in sec.parts if here(p) and p.drum]
    inside = lambda p: [n for n in p.notes if b0 - 1e-6 <= n.t < b1]
    fig, (ax, dx) = plt.subplots(2, 1, figsize=(26, 13), height_ratios=[6, 1], sharex=True)
    cols = plt.get_cmap("tab20").colors
    for i, p in enumerate(parts):
        for n in inside(p):
            ax.barh(n.p, n.d * 0.94, left=n.t, height=0.8, color=cols[i % 20], alpha=0.35 + 0.6 * n.v / 127)
        ax.plot([], [], color=cols[i % 20], lw=6, label=p.name)
    for i, p in enumerate(drums):
        dx.scatter([n.t for n in inside(p)], [i] * len(inside(p)), s=[n.v ** 2 / 130 for n in inside(p)], marker="|", color="k")
    dx.set_yticks(range(len(drums)), [p.name for p in drums])
    lo = min([n.p for p in parts for n in inside(p)] or [40])
    hi = max([n.p for p in parts for n in inside(p)] or [80])
    ax.set_yticks([p for p in range(lo, hi + 1) if p % 12 in (0, 4, 7)], [name(p) for p in range(lo, hi + 1) if p % 12 in (0, 4, 7)])
    ax.set_ylim(lo - 1, hi + 4)
    for b in range(first - 1, last + 1):
        ax.axvline(b * sec.meter, color="0.6", lw=0.8)
        dx.axvline(b * sec.meter, color="0.6", lw=0.8)
    for t, d, s in sec.chart:
        if b0 <= t < b1:
            ax.text(t + 0.05, hi + 2.4, s, fontsize=9)
    ax.set_xlim(b0, b1)
    dx.set_xticks([b * sec.meter for b in range(first - 1, last)], range(first, last + 1))
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="lower right", ncols=6, fontsize=9)
    ax.set_title(sec.title)
    fig.tight_layout()
    fig.savefig(path, dpi=60)
    plt.close(fig)


def overview(x, marks, path):
    """Waveform, short-term loudness and spectrogram of the finished master."""
    plt = _plt()
    t = np.arange(len(x)) / SR
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(26, 14), height_ratios=[1, 1, 2.6], sharex=True)
    k = SR // 100
    m = np.abs(x[:len(x) // k * k]).max(axis=1).reshape(-1, k).max(axis=1)
    a.fill_between(np.arange(len(m)) / 100, -m, m, color="tab:blue")
    a.set_ylabel("peak")
    st = int(1.5 * SR)
    ts = np.arange(st, len(x) - st, SR // 4)
    b.plot(ts / SR, [lufs(x[i - st:i + st]) for i in ts])
    b.set_ylim(-40, -5)
    b.grid(alpha=0.3)
    b.set_ylabel("short-term LUFS")
    f, tt, z = signal.stft(x.mean(axis=1), SR, nperseg=8192, noverlap=8192 - 2400)
    s = 20 * np.log10(np.abs(z) + 1e-7)
    c.pcolormesh(tt[::4], f[2:2800], s[2:2800, ::4], vmin=-95, vmax=-25, cmap="magma", shading="auto")
    c.set_yscale("log")
    c.set_ylim(30, 16000)
    for ax in (a, b, c):
        for o, n in marks:
            ax.axvline(o, color="lime" if ax is c else "0.4", lw=1)
    for o, n in marks:
        a.text(o + 0.3, a.get_ylim()[1] * 0.98, n, fontsize=10, va="top")
    c.set_xlim(0, t[-1])
    fig.tight_layout()
    fig.savefig(path, dpi=60)
    plt.close(fig)
