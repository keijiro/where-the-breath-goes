"""Mix layer: EQ, dynamics, space and mastering in numpy. Parts are balanced by loudness, not by ear."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pyloudnorm as pyln
from scipy import signal
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from . import voicevox
from .render import PRE, SR, read_stem
from .voice import sing

db = lambda g: 10 ** (g / 20)
_meter = pyln.Meter(SR)


def lufs(x):
    if len(x) < SR * 0.5:
        x = np.pad(x, ((0, int(SR * 0.5)), (0, 0)))
    with np.errstate(divide="ignore"):
        v = _meter.integrated_loudness(x)
    return v if np.isfinite(v) else -70.0


# ---- EQ ----------------------------------------------------------------------------------------------------
def _biquad(kind, f, gain=0.0, q=0.707):
    w, a = 2 * np.pi * f / SR, 10 ** (gain / 40)
    c, al = np.cos(w), np.sin(w) / (2 * q)
    if kind == "hp":
        b, d = [(1 + c) / 2, -(1 + c), (1 + c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == "lp":
        b, d = [(1 - c) / 2, 1 - c, (1 - c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == "pk":
        b, d = [1 + al * a, -2 * c, 1 - al * a], [1 + al / a, -2 * c, 1 - al / a]
    else:
        s = 2 * np.sqrt(a) * al
        k = 1 if kind == "ls" else -1
        b = [a * ((a + 1) - k * (a - 1) * c + s), 2 * k * a * ((a - 1) - k * (a + 1) * c), a * ((a + 1) - k * (a - 1) * c - s)]
        d = [(a + 1) + k * (a - 1) * c + s, -2 * k * ((a - 1) + k * (a + 1) * c), (a + 1) + k * (a - 1) * c - s]
    return np.array([*b, *d]) / d[0]


def eq(x, bands):
    """bands: ("hp", 80) ("lp", 9000) ("pk", 2500, +2, q) ("ls", 200, -3) ("hs", 8000, +2)"""
    if not bands:
        return x
    return signal.sosfilt(np.array([_biquad(*b) for b in bands]), x, axis=0)


# ---- dynamics ----------------------------------------------------------------------------------------------
def comp(x, thr=-18, ratio=3, att=0.008, rel=0.12, makeup=0.0, knee=6.0):
    n = 32
    m = len(x) // n + 1
    p = np.pad(np.abs(x).max(axis=1), (0, m * n - len(x))).reshape(m, n).max(axis=1)
    lev = 20 * np.log10(p + 1e-9)
    over = lev - thr
    gr = np.where(over <= -knee / 2, 0, np.where(over >= knee / 2, over, (over + knee / 2) ** 2 / (2 * knee))) * (1 / ratio - 1)
    a, r = np.exp(-n / SR / att), np.exp(-n / SR / rel)
    out, g = np.empty(m), 0.0
    for i, t in enumerate(gr):
        k = a if t < g else r
        g = k * g + (1 - k) * t
        out[i] = g
    gain = np.interp(np.arange(len(x)), np.arange(m) * n, out)
    return x * db(gain + makeup)[:, None]


def drive(x, amount):
    """Soft saturation at 2x oversampling. amount in dB of push into the curve."""
    if not amount:
        return x
    ref = np.sqrt(np.mean(x ** 2) + 1e-12) * 4
    y = signal.resample_poly(x / ref, 2, 1, axis=0) * db(amount)
    y = np.tanh(y) / db(amount * 0.6)
    return signal.resample_poly(y, 1, 2, axis=0)[:len(x)] * ref


def limit(x, ceiling=-1.0, look=0.004, rel=0.08):
    """Look-ahead limiter working on 4x oversampled peaks."""
    c = db(ceiling)
    pk = np.abs(signal.resample_poly(x, 4, 1, axis=0)).max(axis=1)[:len(x) * 4].reshape(-1, 4).max(axis=1)
    pk = np.maximum(pk, np.abs(x).max(axis=1))
    need = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    n = int(look * SR)
    hold = -maximum_filter1d(-need, 2 * n + 1)
    # smooth release in the control domain, then a box for the attack
    step = 48
    m = len(hold) // step + 1
    low = np.pad(hold, (0, m * step - len(hold)), constant_values=1).reshape(m, step).min(axis=1)
    k, g, out = np.exp(-step / SR / rel), 1.0, np.empty(m)
    for i, t in enumerate(low):
        g = t if t < g else k * g + (1 - k) * t
        out[i] = g
    env = np.minimum(np.repeat(out, step)[:len(hold)], hold)
    env = uniform_filter1d(env, n)
    y = x * env[:, None]
    return np.clip(y, -c, c)


def duck(x, times, depth, rel=0.16):
    """Side-chain pump: dip the gain at each time (seconds in the stem) and let it recover."""
    t = np.arange(len(x)) / SR
    g = np.ones(len(x))
    for a in times:
        i, j = int(max(0, a - 0.004) * SR), int(min(t[-1], a + rel * 2.5) * SR)
        if j > i:
            u = (t[i:j] - a) / rel
            g[i:j] = np.minimum(g[i:j], 1 - depth * np.where(u < 0, 1, np.exp(-np.maximum(u, 0) ** 1.6 * 1.8)))
    return x * g[:, None]


# ---- colour and movement -----------------------------------------------------------------------------------
def chorus(x, amount, rate=0.55, depth=0.0022, base=0.011):
    if not amount:
        return x
    n = np.arange(len(x), dtype=float)
    wet = np.zeros_like(x)
    for c in (0, 1):
        for v in (0, 1):
            lfo = np.sin(2 * np.pi * (rate * (1 + 0.27 * v)) * n / SR + np.pi * (c * 0.5 + v))
            wet[:, c] += np.interp(n - SR * (base + 0.006 * v + depth * lfo), n, x[:, c], left=0) * 0.5
    return x * (1 - amount * 0.35) + wet * amount


def sweep(x, pts, res=0.6, hp=False):
    """Time-varying low-pass (or high-pass): pts = [(seconds, cutoff_hz), ...] interpolated in octaves."""
    nper = 1024
    f, t, z = signal.stft(x.T, SR, nperseg=nper, noverlap=nper * 3 // 4)
    fc = 2 ** np.interp(t, [p[0] for p in pts], [np.log2(p[1]) for p in pts])
    r = np.log2(np.maximum(f, 1)[:, None] / fc[None, :])
    m = 1 / np.sqrt(1 + 2.0 ** (np.clip(-r if hp else r, -8, 8) * 7)) * (1 + res * np.exp(-(r / 0.22) ** 2))
    _, y = signal.istft(z * m[None], SR, nperseg=nper, noverlap=nper * 3 // 4)
    y = y.T
    return np.pad(y, ((0, max(0, len(x) - len(y))), (0, 0)))[:len(x)]


def crush(x, hold=4, bits=6):
    """Sample-and-hold plus quantising: an honest 8-bit console."""
    pk = np.abs(x).max() + 1e-9
    y = np.repeat(x[::hold], hold, axis=0)[:len(x)] / pk
    q = 2 ** (bits - 1)
    return np.round(y * q) / q * pk


def tape_stop(x, start, dur):
    """Slow playback to a standstill between start and start+dur (seconds), silence afterwards."""
    a, n = int(start * SR), int(dur * SR)
    u = np.arange(n) / n
    pos = a + n * (u - u ** 2 / 2)
    y = np.zeros_like(x)
    y[:a] = x[:a]
    for c in (0, 1):
        y[a:a + n, c] = np.interp(pos, np.arange(len(x)), x[:, c]) * (1 - u ** 6)
    return y


def pan_width(x, pan, width):
    m, s = x.mean(axis=1), (x[:, 0] - x[:, 1]) / 2 * width
    a = (pan + 1) * np.pi / 4
    l, r = np.cos(a) * np.sqrt(2), np.sin(a) * np.sqrt(2)
    return np.stack([m * l + s * min(1, l), m * r - s * min(1, r)], axis=1)


# ---- space -------------------------------------------------------------------------------------------------
SPACES = {   # RT60 low, mid, high, air; pre-delay; early reflection spread; early level
    "hall": (2.6, 2.3, 1.5, 0.8, 0.028, 0.075, 0.55),
    "cathedral": (3.8, 3.4, 2.0, 0.9, 0.035, 0.10, 0.4),
    "chamber": (1.3, 1.25, 0.9, 0.55, 0.012, 0.045, 0.8),
    "club": (0.75, 0.8, 0.65, 0.4, 0.008, 0.030, 1.0),
    "plate": (1.5, 1.7, 1.5, 1.0, 0.018, 0.020, 0.3),
    "room": (0.45, 0.45, 0.4, 0.3, 0.004, 0.018, 1.0),
}


@lru_cache
def impulse(space):
    lo, mid, hi, air, pre, spread, early = SPACES[space]
    rng = np.random.default_rng(56)
    n = int(max(lo, mid) * 1.15 * SR)
    t = np.arange(n) / SR
    noise = rng.normal(size=(n, 2))
    edges, ir = [90, 350, 2500, 7000], np.zeros((n, 2))
    for i, rt in enumerate((lo, mid, hi, air)):
        band = [edges[i], edges[i + 1]] if i < 3 else [edges[i], 15000]
        sos = signal.butter(2, band, "bandpass", fs=SR, output="sos")
        ir += signal.sosfilt(sos, noise, axis=0) * (10 ** (-3 * t / rt))[:, None]
    ir *= (1 - np.exp(-t / (spread * 0.5)))[:, None]
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    er = np.zeros((n, 2))
    for c in (0, 1):
        for d in np.sort(rng.uniform(0.15, 1, 9)) * spread:
            er[int(d * SR), c] += rng.choice([-1, 1]) * (1 - 0.7 * d / spread)
    er = eq(er, [("lp", 7000), ("hp", 200)])
    er /= np.sqrt((er ** 2).sum(axis=0))
    out = ir + er * early * 0.6
    out = np.pad(out, ((int(pre * SR), 0), (0, 0)))
    return out / np.sqrt((out ** 2).sum(axis=0))


def reverb(x, space):
    ir = impulse(space)
    m = eq(x, [("hp", 160)])
    cross = np.stack([m[:, 0] * 0.8 + m[:, 1] * 0.2, m[:, 1] * 0.8 + m[:, 0] * 0.2], axis=1)
    return signal.fftconvolve(cross, ir, axes=0)


def echo(x, seconds, feedback, amount, tone=(300, 4500)):
    """Ping-pong delay."""
    y = np.zeros((len(x) + int(seconds * SR * 8), 2))
    src = eq(np.repeat(x.mean(axis=1)[:, None], 2, axis=1), [("hp", tone[0]), ("lp", tone[1])])
    for k in range(1, 8):
        g = amount * feedback ** (k - 1)
        if g < 0.01:
            break
        i = int(k * seconds * SR)
        side = np.array([1.0, 0.25]) if k % 2 else np.array([0.25, 1.0])
        y[i:i + len(x)] += src * g * side
    return y


def throw(x, spans, seconds, feedback, amount, tone=(400, 4200), tuck=0.6):
    """Delay throw: only what sounds inside the spans [(start, end), ...] (seconds of the stem) is sent to the echo.
    The repeats step back by `tuck` while the source sounds, and bloom in its rests. Returns a longer buffer."""
    gate = np.zeros(len(x))
    for a, b in spans:
        gate[max(0, int(a * SR)):max(0, int(b * SR))] = 1
    y = echo(x * uniform_filter1d(gate, int(0.04 * SR))[:, None], seconds, feedback, amount, tone)
    env = uniform_filter1d(np.abs(x).max(axis=1), int(0.12 * SR))
    env = np.clip(env / (np.percentile(env[env > env.max() * 0.05], 60) + 1e-9), 0, 1)
    y[:len(x)] *= (1 - tuck * env)[:, None]
    y[:len(x)] += x
    return y


def octave_up(x, grain=4096):
    """Granular pitch shift by an octave. Flutters on its own; meant to be heard through a long reverb."""
    src = np.pad(eq(x, [("lp", 9000), ("lp", 9000)]), ((0, 2 * grain), (0, 0)))
    w, y = np.hanning(grain)[:, None], np.zeros((len(x) + grain, 2))
    for i in range(0, len(x), grain // 2):
        y[i:i + grain] += src[i:i + 2 * grain:2] * w
    return y[:len(x)]


def shimmer(x, amount, space="cathedral"):
    """Reverb whose tail glows an octave above the source."""
    wet = reverb(eq(octave_up(x), [("hp", 500), ("lp", 7500)]), space) * amount
    wet[:len(x)] += x
    return wet


def add(dst, src, at=0):
    a, b = max(0, at), min(len(dst), at + len(src))
    if b > a:
        dst[a:b] += src[a - at:b - at]


# ---- section and song --------------------------------------------------------------------------------------
def mix_section(sec, stems):
    """-> (stereo buffer starting PRE seconds before the downbeat, {part: processed stem}, the same without vocals)"""
    n = int((sec.seconds + PRE + 9) * SR)
    dry, send, solo = np.zeros((2, n, 2)), np.zeros((2, n, 2)), {}
    kicks = [PRE + e[0] for p in sec.parts if p.name.startswith("kick") for e in p.events() if e[2] == "on"]
    for p in sec.parts:
        if p.name not in stems:
            continue
        m, x = p.mix, read_stem(stems[p.name])
        sung = [(a + PRE, b + PRE, q, k.lyric) for a, b, q, _, k in getattr(p, "played", []) if k.lyric]
        if sung and m.get("singer") and voicevox.available():
            x = voicevox.sing([(a + PRE, b + PRE, q, k.lyric, k.v) for a, b, q, _, k in p.played if k.lyric],
                              len(x), m["singer"], m.get("tune"))
        elif sung:
            if m.get("singer"):
                print(f"!! {p.name}: VOICEVOX is not installed (see README), using the formant guide vocal")
            x = sing(x, sung)
        x = eq(x, m["eq"])
        if m["comp"]:
            x = x / (np.abs(x).max() + 1e-9) * 0.7
            x = comp(x, *m["comp"])
        x = chorus(drive(x, m["drive"]), m["chorus"])
        for f in m["fx"]:
            x = f(x)
        x = pan_width(x, m["pan"], m["width"])
        x = x * db(m["level"] - 20 - lufs(x))
        if m["duck"]:
            x = duck(x, kicks, m["duck"])
        buf = np.zeros((n, 2))
        add(buf, x)
        if m["delay"]:
            beats, fb, amt = m["delay"]
            add(buf, echo(x, beats * 60 / sec.bpm(sec.beats / 2), fb, amt))
        k = int(bool(m.get("vocal")))
        # Apply section-specific rides after loudness matching and before summing.
        automate = m.get("automation")
        send[k] += automate(buf, m["rev"]) if automate else buf * m["rev"]
        dry[k] += buf
        solo[p.name] = buf.astype(np.float32)
    both = []
    for k in (0, 1):
        o = dry[k].copy()
        if send[k].any():
            add(o, reverb(send[k], sec.space) * sec.wet)
        both.append(o)
    out, band = both[0] + both[1], both[0]
    for f in sec.bus:
        out, band = f(out), f(band)
    body = out[int(PRE * SR):int((PRE + sec.seconds) * SR)]
    g = db(sec.loud - lufs(body))
    return out * g, {k: v * np.float32(g) for k, v in solo.items()}, band * g


def assemble(sections, mixes):
    """Lay the sections on one timeline; reverb tails ring across the joins."""
    offs, t = [], 0.6
    for s in sections:
        offs.append(t)
        t += s.seconds
    out = np.zeros((int((t + 3.5) * SR), 2))
    for o, m in zip(offs, mixes):
        add(out, m, int((o - PRE) * SR))
    return out, offs


def master(x, target=-14.0, ceiling=-1.0):
    x = eq(x, [("hp", 28), ("pk", 280, -1.2, 0.8), ("hs", 9500, 1.5)])
    for _ in range(3):       # gain into the limiter until the integrated loudness lands on the target
        y = limit(x, ceiling)
        x = x * db(target - lufs(y))
    y = limit(x, ceiling)
    f = int(3.0 * SR)
    y[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
    return y
