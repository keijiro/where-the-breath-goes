"""Arrangement. Piano, glass and strings around one voice; the drums play half-time, few strokes in a large space."""
from functools import partial
import random

import numpy as np

from studio import harmony as hm
from studio.mix import add, eq, reverb, shimmer
from studio.render import PRE, SR
from studio.score import Section, pitch

from . import material as m
from . import chorus_mix
from .vocal import lead_mix, ride, sing_soft, tune_harmony, tune_lead

BPM = 84
HOME, UP = -3, -1
FORM = [("イントロ", HOME, m.INTRO), ("1A", HOME, m.VERSE), ("1B", HOME, m.PRE), ("サビ1", HOME, m.CHORUS_A), ("間奏", HOME, m.INTER),
        ("2A", HOME, m.VERSE), ("2B", HOME, m.PRE), ("サビ2", HOME, m.CHORUS_A + "|" + m.CHORUS_B), ("Cメロ", HOME, m.MIDDLE),
        ("落ちサビ", HOME, m.DROP), ("大サビ", UP, m.CHORUS_A + "|" + m.CHORUS_BX), ("タグ", UP, m.TAG), ("アウトロ", UP, m.OUTRO)]


def layout():
    """-> (chart, {label: (first bar, key)}, number of bars)"""
    chart, where, bar = [], {}, 1
    for label, key, ch in FORM:
        where[label] = (bar, key)
        for b in ch.split("|"):
            chart.append(" ".join(hm.transpose(c.partition(":")[0], key) + "".join(c.partition(":")[1:]) for c in b.split()))
            bar += 1
    return " | ".join(chart), where, bar - 1


def in_space(space, amount):
    """An insert reverb of its own, beside the common room of the section."""
    def f(x):
        y = reverb(x, space) * amount
        add(y, x)
        return y
    return f


def make():
    chart, where, bars = layout()
    end = bars * 4
    s = Section("track", title="息のゆくえ", meter=4, bars=bars, space="cathedral", loud=-15, wet=0.75, chart=chart, gap=2.5,
                tempo=[(0, BPM), (end - 42, BPM), (end - 34, 76), (end - 24, 80), (end - 12, 76), (end, 62)],
                bus=[lambda x: eq(x, [("pk", 310, -1.4, 0.8), ("pk", 1150, -0.7, 1), ("hs", 6500, 2.2)])], marks=[(b, n) for n, (b, _) in where.items()])
    rng = random.Random(84)
    beat = 60 / BPM
    sus = dict(expr=True, legato=True, human=(8, 4))
    KIT, ROOM, BRUSH = (128, 2), (128, 8), (128, 40)

    # ---- voices ------------------------------------------------------------------------------------------------------------
    held, spans = [], {}
    # Ease the lead back over bare piano, and bring it forward as strings
    # and drums enter. Start each move before the pickup consonant.
    # The harmony sings from the first word on: two takes hide the grain of one. It is closest in the
    # quiet parts, where the lead is most exposed, and at most as whispery as HUSH to keep a core of tone.
    HUSH = 0.78
    rides, low_rides, high_rides = [], [], []
    # Section, lead gain (dB), softness (0 = clear, 1 = most intimate), gain of the low and of the high voice.
    for label, gain, soft, lg, hg in [
        ("1A", -1.55, 0.92, -1.3, 0), ("1B", -0.1, 0.54, -0.2, 0), ("サビ1", 0.4, 0.32, 0.8, 0),
        ("2A", -0.4, 0.75, -0.6, 0), ("2B", 0.7, 0.43, 0.5, 0.4), ("サビ2", 0.9, 0.25, 0.4, 0.3),
        ("Cメロ", 0.35, 0.53, 0.2, 0), ("落ちサビ", -2.1, 1.0, -1.2, 0), ("大サビ", 1.6, 0.12, 0.6, 1.3),
        ("タグ", 0.25, 0.38, 0.2, 0), ("アウトロ", -1.8, 1.0, -1.8, 0),
    ]:
        t = s.time((where[label][0] - 1) * 4) + PRE
        for r, g, h in ((rides, gain, soft), (low_rides, lg, min(soft, HUSH)), (high_rides, hg, min(soft, HUSH))):
            if r:
                r.append((t - (10 if label == "大サビ" and r is rides else 1.1), *r[-1][1:]))
            r.append((t - 0.15, g, h))
    voice = dict(expr=True, vib=36, glide=60, gate=0.97, accent=2)
    vo = s.part("vocal", (1, 81), level=-2.65, rev=0.26, human=(7, 3), push=4, comp=(-17, 2.1, 0.014, 0.14),
                eq=[("hp", 125), ("pk", 580, -1, 0.85), ("pk", 3100, -1.6, 1.1), ("hs", 7400, 1.8)],
                fx=[lambda x: lead_mix(x, rides, held, beat, vo.played)], **voice)
    lo = s.part("harmony_low", (1, 81), level=-9.5, pan=-0.24, rev=0.4, human=(8, 4), push=10, chorus=0.22,
                eq=[("hp", 170), ("pk", 2600, -2.5, 0.8), ("lp", 9000)], comp=(-18, 2.2), fx=[lambda x: ride(x, low_rides)], **voice)
    hi = s.part("harmony_high", (1, 81), level=-14, pan=0.4, rev=0.58, human=(10, 4), push=10,
                eq=[("hp", 290), ("pk", 1800, -2, 0.8), ("lp", 6500)], comp=(-18, 2.2), fx=[lambda x: ride(x, high_rides)], **voice)
    hi.gate = 1.0  # Keep the wordless あ connected through changes of pitch.
    for i, (p, r) in enumerate(((vo, rides), (lo, low_rides), (hi, high_rides))):
        spans[p.name] = []
        p.mix["vocal"] = True
        p.mix["singer"] = partial(sing_soft, rides=r, spans=spans[p.name], seed=100003 * i)
        p.mix["tune"] = partial(tune_lead, rides=r) if p is vo else partial(tune_harmony, rides=r, rate=5.05 if p is lo else 4.87)
    vo.mix["lead"] = True
    cho = s.part("choir", (0, 52), level=-15.5, rev=0.5, width=1.4, eq=[("hp", 220), ("lp", 7000)], **sus)

    # ---- keys and glass ----------------------------------------------------------------------------------------------------------------
    pno = s.part("piano", (0, 0), level=-6.4, rev=0.29, human=(6, 5), strum=3, width=1.3, eq=[("hp", 70), ("pk", 320, -3, 0.8), ("pk", 1700, -1.4, 1), ("hs", 3500, 4.5)], comp=(-20, 2))
    pm = s.part("piano_tune", (0, 0), level=-8, pan=0.1, rev=0.45, human=(6, 4), width=1.3, delay=(1.5, 0.43, 0.31),
                eq=[("hp", 220), ("pk", 450, -2, 0.8), ("hs", 3000, 6)], fx=[lambda x: shimmer(x, 0.23)])
    bell = s.part("celesta", (0, 8), level=-13, pan=0.35, rev=0.6, human=(6, 5), delay=(0.75, 0.44, 0.37), eq=[("hp", 300), ("hs", 5000, 4)])
    ice = s.part("vibes", (11, 11), level=-16.5, pan=-0.38, rev=0.53, human=(5, 5), gate=0.85,
                 delay=(0.75, 0.32, 0.25), width=1.3, eq=[("hp", 420), ("pk", 2800, -2, 1.2)])
    pad = s.part("pad", (0, 89), level=-14, rev=0.5, width=1.5, eq=[("hp", 180), ("pk", 400, -3, 0.8)], fx=[lambda x: shimmer(x, 0.22)], **sus)
    glass = s.part("glass", (0, 92), level=-18, rev=0.6, width=1.5, eq=[("hp", 400)], **sus)
    gt = s.part("guitar", (8, 27), level=-13.5, pan=-0.48, rev=0.32, human=(6, 6), strum=5,
                delay=(0.75, 0.36, 0.29), eq=[("hp", 220), ("pk", 2350, -1.8, 1)])
    wind = s.part("wind", (11, 122), level=-25, rev=0.3, width=1.6, human=(0, 0), eq=[("hp", 300), ("lp", 5000)])

    # ---- strings -------------------------------------------------------------------------------------------------------------------
    # The highest notes expose the same bright sample on both desks. Crossfade
    # to a darker, quieter sound over the top octave, following the played notes.
    def soften_high_bows(x, part):
        dark = eq(x, [("hs", 1550, -5.5), ("lp", 2850)]) * 0.73
        last, weight = 0, 0
        for start, _, key, _, _ in part.played:
            i = max(last, round((start + PRE) * SR))
            j = min(i + round(0.13 * SR), len(x))
            target = max(0, min(1, (key - 73) / 12))
            if weight:
                x[last:i] += weight * (dark[last:i] - x[last:i])
            ramp = np.linspace(weight, target, j - i, endpoint=False)[:, None]
            x[i:j] += ramp * (dark[i:j] - x[i:j])
            last, weight = j, target
        x[last:] += weight * (dark[last:] - x[last:])
        return x

    v1 = s.part("violins", (0, 49), level=-12, pan=-0.42, rev=0.4, vib=7, width=1.2,
                eq=[("hp", 220), ("pk", 500, -2, 0.8), ("pk", 2150, -3.5, 0.85), ("hs", 3700, -2)], **sus)
    v2 = s.part("violins_2", (0, 49), level=-14.5, pan=0.45, rev=0.4, width=1.2,
                eq=[("hp", 180), ("pk", 2200, -3, 1), ("hs", 3500, -2.5)], **sus)
    for strings in (v1, v2):
        strings.mix["fx"].append(partial(soften_high_bows, part=strings))
    va = s.part("violas", (0, 48), level=-13, pan=0.3, rev=0.45, eq=[("hp", 150), ("hs", 2700, -3)], **sus)
    vc = s.part("celli", (0, 42), level=-12, pan=0.2, rev=0.4, vib=18, eq=[("hp", 70), ("pk", 250, -2, 1)], **sus)

    # ---- low end ------------------------------------------------------------------------------------------------------------------
    ba = s.part("bass", (0, 33), level=-8, rev=0.03, human=(4, 4), gate=0.96, eq=[("hp", 34), ("pk", 800, 2, 0.8)], comp=(-18, 3, 0.006, 0.12), drive=2)
    sub = s.part("sub", (8, 80), level=-14, rev=0, human=(3, 2), gate=0.94, eq=[("hp", 32), ("lp", 125)])

    # ---- drums ----------------------------------------------------------------------------------------------------------------------------
    k1 = s.part("kick", ROOM, drum=True, level=-9.5, rev=0, human=(3, 4),
                eq=[("hp", 32), ("pk", 310, -3, 1), ("hs", 3200, -2.5)], comp=(-15, 3, 0.003, 0.1))
    k2 = s.part("kick_low", (8, 116), level=-19, rev=0, human=(3, 4), eq=[("hp", 38), ("lp", 850)])

    def short_kick(x):
        # The concert bass drum sample itself rings for seconds, even with FX off.
        # Keep the first 75 ms, then taper to silence before the next eighth.
        t = np.arange(round(0.32 * SR)) / SR
        window = 0.5 + 0.5 * np.cos(np.pi * np.clip((t - 0.075) / 0.245, 0, 1))
        out = np.zeros_like(x)
        for start, *_ in k2.played:
            i = int((start + PRE) * SR)
            out[i:i + len(t)] = x[i:i + len(t)] * window[:, None]
        return out

    k2.mix["fx"].append(short_kick)
    # GS drum pitch NRPN: lower just the Room snare by three 50-cent steps.
    sn = s.part("snare", ROOM, drum=True, level=-12.6, rev=0.18, human=(3, 3), push=12,
                cc={99: 24, 98: 38, 6: 61, 101: 127, 100: 127},
                eq=[("hp", 95), ("pk", 420, -2.5, 1.2), ("hs", 3200, -4)],
                comp=(-17, 2.5, 0.003, 0.12), fx=[in_space("chamber", 0.47)])
    brush = s.part("brush", BRUSH, drum=True, level=-15.3, rev=0.26, human=(4, 3), push=-6,
                   eq=[("hp", 205), ("pk", 4500, -3, 1), ("hs", 8500, -2)],
                   fx=[in_space("room", 0.32)])
    rim = s.part("sidestick", KIT, drum=True, level=-17, pan=0.25, rev=0.35, human=(4, 5), delay=(0.75, 0.5, 0.5), eq=[("hp", 300)])
    hh = s.part("hats", ROOM, drum=True, level=-21, pan=0.22, rev=0.09, human=(4, 5),
                eq=[("hp", 950), ("pk", 3600, -5, 3), ("hs", 6500, -3), ("lp", 10500)])

    def soften_hats(x):
        # Ease in the stick transient, leaving the wash and foot pedal audible.
        attack = np.linspace(0.22, 1, round(0.022 * SR))[:, None]
        for start, _, key, _, _ in hh.played:
            if key == 42:
                i = int((start + PRE) * SR)
                x[i:i + len(attack)] *= attack
        return x

    hh.mix["fx"].append(soften_hats)
    rd = s.part("ride", KIT, drum=True, level=-18, pan=-0.3, rev=0.2, human=(4, 6), eq=[("pk", 501, -8, 4), ("pk", 2139, -6, 5), ("hp", 500), ("hs", 7000, -1.5)])
    cy = s.part("cymbals", KIT, drum=True, level=-14.5, pan=-0.15, rev=0.35, eq=[("hp", 300)])
    rev = s.part("reverse", (0, 119), level=-19, rev=0.3, gate=1.0, accent=0, human=(0, 0), eq=[("hp", 500)])
    # SpessaSynth's reverse cymbal peaks 2 ms earlier. Keep the original MIDI timing.
    rev.mix["fx"].append(lambda x: np.pad(x, ((round(0.002 * SR), 0), (0, 0)))[:len(x)])
    tm = s.part("toms", ROOM, drum=True, level=-12.5, rev=0.21, human=(4, 5), width=1.25, fx=[in_space("chamber", 0.38)])
    tk = s.part("taiko", (0, 116), level=-15, rev=0.08, human=(5, 5), eq=[("hp", 40), ("lp", 5000)])

    # Leave room for the layered drums at the top of the bar. Ramp down
    # just before impact, recover before the next eighth, keep the offbeats.
    def kick_space(x, depth):
        t = np.arange(-int(0.016 * SR), int(0.2 * SR)) / SR
        shape = np.interp(t, [-0.016, 0, 0.05, 0.2], [0, 1, 1, 0])
        curve = 1 - depth * (0.5 - 0.5 * np.cos(np.pi * shape))
        for note in k1.notes:
            if note.t % 4 == 0:
                i = round((PRE + s.time(note.t) + t[0]) * SR)
                chunk = x[i:i + len(curve)]
                chunk *= curve[:len(chunk), None]
        return x

    ba.mix["fx"].append(lambda x: kick_space(x, 0.18))
    sub.mix["fx"].append(lambda x: kick_space(x, 0.32))

    for p in (wind, rev, k2, tk):
        p.mix["ignore"] = True                                      # noises: no part of the harmony

    # ================================================ tools ====================================================================================
    sym = lambda t: s.chord_at(min(t, s.beats - 0.01))
    chords = lambda a, z: [c for c in s.chart if (a - 1) * 4 <= c[0] < (z - 1) * 4]
    change = lambda t: next(c[0] + c[1] for c in s.chart if c[0] - 1e-6 <= t < c[0] + c[1] - 1e-6)      # when this chord ends
    low = lambda pc, floor=28: floor + (pc - floor) % 12

    def pads(p, a, z, dyn, centre=66, lo=55, hi=80, pick=None):
        """Sustained, voice-led chords; pick selects one voice so that divisi parts stay independent lines."""
        prev = None
        for t, d, c in chords(a, z):
            prev = hm.voicing(c, prev, centre=centre, lo=lo, hi=hi)
            for n in (prev if pick is None else [prev[pick]]):
                last = p.notes[-1] if p.notes else None
                if pick is not None and last and last.p == n and abs(last.t + last.d - t) < 1e-6:
                    last.d += d
                else:
                    p.add(t, d, n, 84)
        p.dyns.append(((a - 1) * 4, (z - 1) * 4, list(dyn)))

    def arp(p, a, z, pats, vel, centre=68, lo=58, hi=84, step=0.5, ring=1.0):
        """Broken chords: digits pick a voice of the current chord, 4-7 the same an octave higher; vel = (start, end)."""
        prev, last = None, None
        for i, bar in enumerate(range(a, z)):
            pat = pats[i % len(pats)].replace(" ", "")
            for j, c in enumerate(pat):
                if c == ".":
                    continue
                t = (bar - 1) * 4 + j * step
                if sym(t) != last:
                    last = sym(t)
                    prev = hm.voicing(last, prev, centre=centre, lo=lo, hi=hi)
                k = int(c)
                n = prev[k % 4 % len(prev)] + 12 * (k // 4 + (k % 4) // len(prev))
                x = vel[0] + (vel[1] - vel[0]) * (t - (a - 1) * 4) / ((z - a) * 4)
                p.add(t, min(ring, change(t) - t), n, x + (6 if j == 0 else 0) + rng.random() * 5)

    def hits(p, a, z, offsets, vel, centre=62, lo=52, hi=76, d=None):
        """Block chords at the given beats of every bar."""
        prev = None
        for bar in range(a, z):
            on = sorted({*offsets, *(c[0] % 4 for c in chords(bar, bar + 1))})        # every change is struck
            for i, o in enumerate(on):
                t = (bar - 1) * 4 + o
                prev = hm.voicing(sym(t), prev, centre=centre, lo=lo, hi=hi)
                e = d or ((on[i + 1] if i + 1 < len(on) else 4) - o)
                x = vel[0] + (vel[1] - vel[0]) * (bar - a) / max(1, z - a)
                for n in prev:
                    p.add(t, e, n, x - 6 * (i > 0))

    def left(a, z, vel, octave=False):
        """The piano's left hand: roots, held."""
        for t, d, c in chords(a, z):
            r = low(hm.parse(c)[2], 33)
            pno.add(t, d, r, vel)
            if octave:
                pno.add(t, d, r + 12 if r < 38 else r - 12 if r > 44 else r + 12, vel - 8)

    def pedal(p, a, z):
        p.pedal(*[t for t, _, _ in chords(a, z)], (z - 1) * 4)

    def bass(a, z, style, vel=92, deep=True):
        for t, d, c in chords(a, z):
            r = low(hm.parse(c)[2])
            nx = low(hm.parse(sym(t + d + 0.01))[2])
            if style == "long" or d < 2:
                ba.add(t, d, r, vel)
            elif d >= 3:                                            # with the kick: 1, 2+, 3+
                ba.add(t, 1.5, r, vel + 4)
                ba.add(t + 1.5, 1, r, vel - 4)
                ba.add(t + 2.5, d - 3 if d > 3 else .5, r + 12 if r < 36 else r, vel - 2)
                if d > 3:
                    ba.add(t + 3.5, .5, r + 7 if abs(r + 7 - nx) < 8 and (r + 7) % 12 in hm.scale(c) else r, vel - 8)
            else:
                ba.add(t, 1.5, r, vel + 2)
                ba.add(t + 1.5, .5, r + 7 if abs(r + 7 - nx) < 8 and (r + 7) % 12 in hm.scale(c) else r, vel - 8)
            if deep:
                sub.add(t, d, r if r >= 33 else r + 12, vel)

    def groove(a, z, style, vel=1.0):
        for i, b in enumerate(range(a, z)):
            if style == "heart":                                    # a heartbeat, and one dry stroke that echoes
                k1.grid(b, "X.o.............", 36, 82 * vel)
                if i % 2:
                    rim.grid(b, "........x.......", 37, 84 * vel)
                continue
            k1.grid(b, ["X.....x...x.....", "X.....x...x..o.."][i % 2], 36, 98 * vel)
            # Third beat: brush across the head, then the low drum just behind it.
            # Leave more space under the rapid lyric in bar 7 of each chorus.
            t = (b - 1) * 4
            weight = (91, 81, 88, 74, 94, 84, 73, 86)[i % 8] * vel
            sn.add(t + 2, 0.5, 38, weight)
            brush.add(t + 2, 0.5, 39, 0.95 * weight)
            if i in (1, 5):
                brush.add(t + 3.5, 0.25, 38, 53 * vel)
            if i in (3, 7):
                brush.add(t + 1.625, 0.75, 40, 62 * vel)
            if style == "wide" and i in (0, 2, 4):
                brush.add(t + 1.75, 0.18, 38, 47 * vel)
            k2.add((b - 1) * 4, 3, pitch("C2"), 96 * vel)
            if style == "half":
                hh.grid(b, "x.o.x.o...o.x..." if i % 2 else "x.o.x.o...o.x.o.", 42, 70 * vel)
                hh.add(t + 2, 0.2, 44, 48 * vel)
            else:                                                   # wide: ride and low drums
                rd.grid(b, "x.o.x.o.x.o.x.o." if i % 2 else "x...x.o...o.x.o.", 51, 78 * vel)
                tk.grid(b, "X.....x.....o.x." if i % 2 else "X.....x.........", pitch("C2"), 90 * vel)

    def fill(b, vel=1.0):
        """Toms walk down through the second half of a bar."""
        for t, n, v in ((2.5, 48, 84), (3, 45, 92), (3.5, 41, 104)):
            tm.add((b - 1) * 4 + t, .5, n, v * vel)

    def crash(b, v=96, n=49):
        cy.add((b - 1) * 4, 2, n, v)

    def swell(b, v=95):
        """Align the reverse cymbal peak with the downbeat of bar b."""
        # GeneralUser GS, key 60: measured time to peak (10 ms moving RMS).
        peak_seconds = 1.4014
        end = (b - 1) * s.meter
        start = s.beat(s.time(end) - peak_seconds)
        # Hold through the sample tail so note-off does not shift the peak.
        stop = s.beat(s.time(end) + 0.030)
        rev.add(start, stop - start, 60, v)

    def sing(b, text, words, k, dyn, low_line, high=None, soft=1.0):
        vo.mel(b, text, tr=k, lyric=words, dyn=dyn)
        lo.mel(b, low_line, tr=k, lyric=words, dyn=[x * soft for x in dyn])
        if high:
            hi.mel(b, high, tr=k, lyric="あ" * sum(t[0] in "ABCDEFG" for t in high.split()), dyn=[x * soft for x in dyn])

    # ================================================ the song =================================================================================
    # ---- イントロ: a breath in, a breath out ------------------------------------------------------------------------------------------------------
    b, k = where["イントロ"]
    wind.add(0, 60, pitch("E4"), 80)
    wind.curve(11, [(0, 0), (6, 110), (14, 60), (22, 115), (32, 50), (60, 0)])
    pm.mel(b, m.BREATH, tr=k, dyn=(70, 82, 76, 80, 68))
    pads(pad, b, b + 8, (30, 70, 80, 90, 80), centre=60, lo=50, hi=74)
    pads(glass, b + 2, b + 8, (30, 70, 90, 60), centre=72, lo=62, hi=86)
    for bar in range(b + 4, b + 8):
        pno.add((bar - 1) * 4, 4, low(hm.parse(sym((bar - 1) * 4))[2], 33), 62)
    arp(ice, b + 4, b + 8, ["..2.3...", "..3.2..."], (56, 70), centre=80, lo=68, hi=96)
    pedal(pno, b + 4, b + 8)

    # ---- 1A: two voices, piano and air ----------------------------------------------------------------------------------------------------------------
    b, k = where["1A"]
    sing(b, m.V1, m.V1_L, k, (76, 80, 78, 82, 88, 84, 82, 80), m.LV1)
    left(b, b + 8, 64)
    arp(pno, b, b + 8, ["...0.12.", "...1.20."], (56, 66), centre=62, lo=52, hi=76, ring=2)
    pedal(pno, b, b + 8)
    bell.mel(b, m.ANSWER, tr=k, vel=74)
    pads(pad, b, b + 8, (60, 70, 76), centre=60, lo=50, hi=74)
    pads(glass, b + 4, b + 8, (30, 70, 60), centre=72, lo=62, hi=86)
    pads(vc, b + 4, b + 8, (30, 64, 72), centre=52, lo=43, hi=64, pick=0)

    # ---- 1B: the wind goes through ------------------------------------------------------------------------------------------------------------------
    b, k = where["1B"]
    sing(b, m.P, m.P1_L, k, (84, 90, 96, 90), m.LP)
    left(b, b + 4, 70)
    hits(pno, b, b + 3, (0, 1, 2, 3), (62, 78), centre=62)
    hits(pno, b + 3, b + 4, (0,), (76, 76), centre=62)
    pedal(pno, b, b + 4)
    pads(pad, b, b + 4, (76, 90, 100), centre=62, lo=52, hi=76)
    pads(va, b, b + 4, (40, 70, 96, 80), centre=60, lo=52, hi=72, pick=1)
    pads(v2, b, b + 4, (40, 70, 96, 80), centre=68, lo=58, hi=80, pick=-1)
    pads(vc, b, b + 4, (60, 76, 96, 80), centre=52, lo=43, hi=64, pick=0)
    bass(b, b + 4, "long", 78)
    swell(b + 4)

    # ---- choruses ------------------------------------------------------------------------------------------------------------------------------------
    def chorus(b, k, style, vel, line, arps="3.2.1.2.", choir=None):
        z = b + 8
        crash(b, 100 * vel)
        groove(b, z, style, vel)
        bass(b, z, "drive", 94 * vel)
        left(b, z, 80 * vel, octave=True)
        hits(pno, b, z, (0, 1.5, 2.5), (82 * vel, 88 * vel), centre=64, lo=54, hi=78)
        pedal(pno, b, z)
        arp(gt, b, z, [arps, "2.3.1.3."], (74 * vel, 82 * vel), centre=68, lo=58, hi=82)
        pads(pad, b, z, (90, 100, 90), centre=62, lo=52, hi=76)
        v1.mel(b, line, tr=k, dyn=[x * vel for x in (88, 98, 94, 106, 100, 92)])
        pads(v2, b, z, [x * vel for x in (84, 96, 92, 100, 86)], centre=70, lo=60, hi=82, pick=-1)
        pads(va, b, z, [x * vel for x in (84, 96, 92, 100, 86)], centre=62, lo=53, hi=74, pick=1)
        pads(vc, b, z, [x * vel for x in (84, 96, 92, 100, 86)], centre=52, lo=43, hi=64, pick=0)
        if choir:
            pads(cho, b, z, choir, centre=64, lo=55, hi=78)

    b, k = where["サビ1"]
    sing(b, m.CA + m.CA_END, m.CA_L, k, (94, 98, 94, 98, 104, 98, 96, 90), m.LA, soft=0.85)
    chorus(b, k, "half", 0.88, m.STRINGS_A)
    arp(ice, b, b + 8, ["..2.3.1.", "..3.1.2."], (62, 70), centre=80, lo=68, hi=96)

    # ---- 間奏 -----------------------------------------------------------------------------------------------------------------------------------------------
    b, k = where["間奏"]
    crash(b, 76, 57)
    pm.mel(b, m.BREATH_4, tr=k, dyn=(92, 100, 84))
    v1.mel(b, m.BREATH_4, tr=k - 12, dyn=(80, 92, 60))
    groove(b, b + 3, "half", 0.8)
    k1.grid(b + 3, "X...............", 36, 84)
    bass(b, b + 4, "long", 82)
    left(b, b + 4, 72)
    hits(pno, b, b + 4, (0, 2), (70, 60), centre=62)
    pedal(pno, b, b + 4)
    pads(pad, b, b + 4, (90, 80, 60), centre=62, lo=52, hi=76)
    pads(va, b, b + 4, (84, 80, 40), centre=60, lo=52, hi=72, pick=1)
    arp(gt, b, b + 4, ["3.2.1.2.", "2.3.1.3."], (74, 60), centre=68, lo=58, hi=82)

    # ---- 2A: a heartbeat under the snow ----------------------------------------------------------------------------------------------------------------------
    b, k = where["2A"]
    sing(b, m.V2, m.V2_L, k, (82, 86, 84, 88, 94, 90, 88, 86), m.LV2)
    hi.mel(b + 4, m.HV2, tr=k, lyric=m.HV2_L, dyn=(82, 88, 86, 84))
    groove(b, b + 8, "heart")
    bass(b, b + 8, "long", 76)
    left(b, b + 8, 62)
    arp(pno, b, b + 8, ["...0.12.", "...1.20."], (58, 66), centre=62, lo=52, hi=76, ring=2)
    pedal(pno, b, b + 8)
    arp(gt, b, b + 8, ["..1.2.3.", "..3.2.1."], (62, 72), centre=68, lo=58, hi=82)
    bell.mel(b, m.ANSWER, tr=k, vel=78)
    pads(pad, b, b + 8, (66, 76, 84), centre=60, lo=50, hi=74)
    pads(glass, b + 4, b + 8, (40, 70, 60), centre=72, lo=62, hi=86)
    pads(vc, b + 2, b + 8, (30, 70, 80), centre=52, lo=43, hi=64, pick=0)
    pads(va, b + 4, b + 8, (30, 64, 80), centre=60, lo=52, hi=72, pick=1)

    # ---- 2B -----------------------------------------------------------------------------------------------------------------------------------------------------
    b, k = where["2B"]
    sing(b, m.P, m.P2_L, k, (90, 96, 102, 96), m.LP)
    hi.mel(b, m.HP, tr=k, lyric=m.P2_L, dyn=(84, 92, 98, 94))
    left(b, b + 4, 76)
    hits(pno, b, b + 3, (0, 1, 2, 3), (70, 86), centre=62)
    hits(pno, b + 3, b + 4, (0,), (84, 84), centre=62)
    pedal(pno, b, b + 4)
    pads(pad, b, b + 4, (80, 94, 104), centre=62, lo=52, hi=76)
    v1.mel(b, "B5:4 | A5:2 C6 | D6:2 E6 | D6:3 r:1 |", tr=k, dyn=(50, 74, 100, 84))
    pads(v2, b, b + 4, (60, 80, 104, 84), centre=68, lo=58, hi=80, pick=-1)
    pads(va, b, b + 4, (60, 80, 104, 84), centre=60, lo=52, hi=72, pick=1)
    pads(vc, b, b + 4, (70, 84, 104, 84), centre=52, lo=43, hi=64, pick=0)
    bass(b, b + 4, "long", 86)
    for i in range(3):
        k1.grid(b + i, "X...x...X...x...", 36, 66 + 10 * i)
        tk.grid(b + i, "X.......x......." if i < 2 else "X...x...X...x.x.", pitch("C2"), 70 + 10 * i)
    k1.grid(b + 3, "X...............", 36, 96)
    k2.add((b + 2) * 4, 4, pitch("C2"), 100)
    swell(b + 4)

    # ---- サビ2 -------------------------------------------------------------------------------------------------------------------------------------------------------
    b, k = where["サビ2"]
    sing(b, m.CA + m.CA_END, m.CA_L, k, (98, 102, 98, 102, 108, 102, 100, 94), m.LA, soft=0.9)
    sing(b + 8, m.CB, m.CB_L, k, (100, 104, 100, 104, 110, 108, 104, 92), m.LB, m.HIGH_B, soft=0.9)
    chorus(b, k, "half", 0.95, m.STRINGS_A)
    fill(b + 7, 0.9)
    chorus(b + 8, k, "wide", 1.0, m.STRINGS_B, choir=(60, 84, 90, 70))
    arp(ice, b, b + 16, ["..2.3.1.", "..3.1.2."], (66, 78), centre=80, lo=68, hi=96)

    # ---- Cメロ: borrowed chords, low drums gathering --------------------------------------------------------------------------------------------------------------------
    b, k = where["Cメロ"]
    sing(b, m.M, m.M_L, k, (84, 88, 94, 104, 106, 100, 96, 90), m.LM)
    crash(b, 70, 57)
    for i in range(7):
        tk.grid(b + i, ["X.....x.........", "X.....x...x.....", "X.....x...x...x."][min(2, i // 2)], pitch("C2"), 72 + 5 * i)
        k1.grid(b + i, "X...............", 36, 80 + 3 * i)
    for i in range(2, 7):
        tm.grid(b + i, "..x...x...x...x." if i > 3 else "......x.......x.", 41, 56 + 6 * i)
    tm.grid(b + 6, "............o.x.", 45, 96)
    k2.add((b + 6) * 4, 4, pitch("C2"), 104)
    k1.grid(b + 7, "X...............", 36, 96)
    bass(b, b + 8, "long", 86)
    left(b, b + 8, 72, octave=True)
    arp(pno, b, b + 7, ["0.1.2.3.2.3.2.1."], (60, 84), centre=68, lo=57, hi=84, step=0.25, ring=1)
    hits(pno, b + 7, b + 8, (0,), (80, 80), centre=62)
    pedal(pno, b, b + 8)
    v1.mel(b, m.STRINGS_M, tr=k, dyn=(50, 70, 92, 108, 104, 100, 60))
    for p, c, pk in ((v2, 68, -1), (va, 60, 1), (vc, 52, 0)):
        pads(p, b, b + 8, (50, 74, 96, 106, 100, 50), centre=c, lo=c - 10, hi=c + 12, pick=pk)
    pads(cho, b, b + 8, (40, 70, 96, 96, 40), centre=64, lo=55, hi=78)
    pads(pad, b, b + 8, (80, 100, 100, 70), centre=62, lo=52, hi=76)

    # ---- 落ちサビ: two voices in the cold air -------------------------------------------------------------------------------------------------------------------------------------
    b, k = where["落ちサビ"]
    sing(b, m.CA + m.CA_LIFT, m.CA_L, k, (74, 78, 78, 82, 92, 90, 94, 104), m.LA_LIFT)
    left(b, b + 8, 60)
    hits(pno, b, b + 4, (0,), (58, 62), centre=62)
    arp(pno, b + 4, b + 8, ["..0.1.2.", "..2.1.0."], (60, 78), centre=66, lo=54, hi=80, ring=1.5)
    pedal(pno, b, b + 8)
    pads(glass, b, b + 8, (60, 80, 90, 60), centre=74, lo=62, hi=88)
    pads(pad, b + 2, b + 8, (30, 60, 80, 104), centre=60, lo=50, hi=74)
    bell.mel(b, "r:4 | r:2.5 G5:.5 D6:1 | r:4 | r:2.5 B5:.5 E6:1 |", tr=k, vel=70)
    for p, c, pk in ((v2, 68, -1), (va, 60, 1), (vc, 52, 0)):
        pads(p, b + 4, b + 8, (30, 60, 84, 112), centre=c, lo=c - 10, hi=c + 12, pick=pk)
    v1.mel(b + 6, "A5:2 G5:1 A5 | G5:1 A5 B5 D6 |", tr=k, dyn=(50, 84, 114))
    k1.grid(b + 4, "X.o.............", 36, 70, times=3)
    bass(b + 4, b + 8, "long", 78)
    k1.grid(b + 7, "X...x...X.x.X.x.", 36, 92)
    tk.roll(b + 7, 2, 2, "C2", 50, 104, step=0.25)
    brush.roll(b + 7, 2, 2, 38, 36, 94, step=0.25)
    sn.roll(b + 7, 3, 1, 38, 36, 85, step=0.25)
    swell(b + 8)

    # ---- 大サビ, a tone higher ------------------------------------------------------------------------------------------------------------------------------------------------------------
    b, k = where["大サビ"]
    sing(b, m.CA + m.CA_END, m.CX_L, k, (102, 106, 102, 106, 112, 106, 104, 98), m.LA, m.HIGH_A, soft=0.95)
    sing(b + 8, m.CB, m.CB_L, k, (104, 108, 104, 108, 114, 112, 108, 98), m.LB, m.HIGH_B, soft=0.95)
    chorus(b, k, "wide", 1.05, m.STRINGS_A, choir=(84, 96, 90))
    fill(b + 3, 0.85)
    fill(b + 7)
    chorus(b + 8, k, "wide", 1.08, m.STRINGS_B[:-6] + "E6:2 C6 |", choir=(90, 104, 96))
    crash(b + 4, 84, 57), crash(b + 12, 92, 57)
    fill(b + 11, 0.9)
    arp(ice, b, b + 16, ["..2.3.1.", "..3.1.2."], (76, 84), centre=80, lo=68, hi=96)

    # ---- タグ, アウトロ: the band lets go; the breath is gone into the sky -----------------------------------------------------------------------------------------------------------------------
    b, k = where["タグ"]
    sing(b, m.T, m.T_L, k, (98, 90, 88, 84), m.LT)
    crash(b, 86, 57)
    k1.grid(b, "X...............", 36, 96, times=3)
    k2.add((b - 1) * 4, 4, pitch("C2"), 96), k2.add((b + 1) * 4, 4, pitch("C2"), 84)
    bass(b, b + 4, "long", 84)
    left(b, b + 4, 74, octave=True)
    hits(pno, b, b + 2, (0, 1, 2, 3), (80, 62), centre=62)
    arp(pno, b + 2, b + 4, ["..0.1.2.", "..2.1.0."], (62, 52), centre=66, lo=54, hi=80, ring=2)
    pedal(pno, b, b + 4)
    v1.mel(b, "A5:2 D6 | C6:2 Ab5 | G5:4 | _:4 |", tr=k, dyn=(100, 92, 76, 40))
    for p, c, pk in ((v2, 68, -1), (va, 60, 1), (vc, 52, 0)):
        pads(p, b, b + 4, (100, 88, 72, 40), centre=c, lo=c - 10, hi=c + 12, pick=pk)
    pads(cho, b, b + 4, (90, 80, 60, 20), centre=64, lo=55, hi=78)
    b2, k = where["アウトロ"]
    pads(pad, b, b2 + 6, (96, 84, 80, 70, 40), centre=60, lo=50, hi=74)
    pads(glass, b + 2, b2 + 6, (40, 80, 70, 40), centre=72, lo=62, hi=86)
    sing(b2, m.O, m.O_L, k, (78, 76, 72, 66), m.LO)
    pm.mel(b2, "r:2.5 G5:.5 C6:1 | r:2.5 D6:.5 G5:1 | r:2.5 G5:.5 C6:1 | r:2.5 D6:.5 C6:1 | E5:.5 G5 C6:1 D6:2 | G6:4 |", tr=k, dyn=(72, 66, 60, 52))
    left(b2, b2 + 6, 56)
    pedal(pno, b2, b2 + 6)
    wind.add((b2 - 1) * 4, 26, pitch("E4"), 80)
    wind.curve(11, [((b2 - 1) * 4, 0), ((b2 + 1) * 4, 90), ((b2 + 3) * 4, 60), ((b2 + 4) * 4, 100), (end, 0)])

    for n in vo.notes:
        if n.d >= 1.5:
            stop = s.time(n.t + n.d) + PRE
            held.append((stop - 0.68, stop - 0.12))
    for p in (vo, lo, hi):
        spans[p.name] += [(s.time(n.t) + PRE, s.time(n.t + n.d * p.gate) + PRE) for n in p.notes if n.d >= 1]
    chorus_mix.install(s, vo)
    return s
