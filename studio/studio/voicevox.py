"""A real singer: VOICEVOX Song (voicevox_core) sings the parts that name one in mix["singer"].

A "singing teacher" (style 6000) turns the score into phonemes, pitch and volume; the singer's own style turns those into
sound. Phrases are rendered one by one and cached. Models live in voicevox/ (see README). Generated audio must be credited.
"""
from __future__ import annotations

import hashlib
import io
from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy import signal

from .render import ROOT, SR
from .voice import phoneme

HOME = ROOT / "voicevox"
CACHE = ROOT / "build" / "voice"
MODEL = HOME / "models" / "vvms" / "s0.vvm"      # from VVM 0.17.1; later s0 files lack the teacher, s1 needs a newer core
VERSION = "core0.17.2-vvm0.17.1-1"               # part of the cache key: raise it when model or method change
TEACHER = 6000
CEILING = 79        # the teacher's phrasing falls apart above G5, and the singer turns to noise
FPS = 93.75
PAD = 0.3           # seconds of rest around a phrase: room for the first consonant and the release
BREATH = 0.25       # a longer gap starts a new phrase
JOIN = 0.07         # a shorter gap is sung through
# name: (style id, key range adjustment: the teacher sings this much higher, as in the VOICEVOX editor)
SINGERS = {"四国めたん": (3002, -4), "四国めたん（ヒソヒソ）": (3037, -4), "四国めたん（セクシー）": (3004, -4),
           "春日部つむぎ": (3008, -2), "雨晴はう": (3010, 0), "九州そら（あまあま）": (3015, -2)}
VOWELS = dict(a="ア", i="イ", u="ウ", e="エ", o="オ", N="ン")
SPELL = {"を": "オ", "ヲ": "オ", "づ": "ズ", "ヅ": "ズ", "ぢ": "ジ", "ヂ": "ジ"}      # kana the core refuses


def available():
    if not MODEL.exists():
        return False
    try:
        import voicevox_core  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(1)
def _engine():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    lib = next((HOME / "onnxruntime" / "lib").glob("libvoicevox_onnxruntime.*"))
    syn = Synthesizer(Onnxruntime.load_once(filename=str(lib)), OpenJtalk(next((HOME / "dict").glob("open_jtalk*"))),
                      acceleration_mode="CPU", cpu_num_threads=6)
    with VoiceModelFile.open(MODEL) as m:
        syn.load_voice_model(m)
    return syn


def phrases(notes):
    """[(start, end, midi pitch, mora, dynamic)] in seconds -> monophonic phrases, tiny gaps closed, long marks spelt out."""
    ns, last = [list(n) for n in sorted(notes)], "a"
    for n in ns:
        c, v = phoneme(n[3], last)
        n[3] = VOWELS[last] if n[3] == "ー" else SPELL.get(n[3], n[3])
        last = last if c == "Q" else v
    for a, b in zip(ns, ns[1:]):
        if b[0] - a[1] < JOIN:
            a[1] = b[0]
    out = [ns[:1]]
    for a, b in zip(ns, ns[1:]):
        if b[0] - a[1] > BREATH:
            out.append([])
        out[-1].append(b)
    return out


def _phrase(score, gain, style, adj, tune=None):
    """score: [(frames, mora, pitch or None)] -> mono audio at SR"""
    # Teacher predictions vary between runs. Key by the tuning version so
    # repeated mixes reuse the same take, just as for unedited phrases.
    params = (VERSION, score, [round(g, 4) for g in gain], style, adj)
    if tune:
        params += (tune[0],)
    key = hashlib.sha256(repr(params).encode()).hexdigest()[:20]
    path = CACHE / f"{key}.wav"
    if not path.exists():
        from voicevox_core import Note, Score
        q = _engine().create_sing_frame_audio_query(
            Score([Note(d, m) if p is None else Note(d, m, key=p - adj) for d, m, p in score]), TEACHER)
        q.f0 = [f * 2 ** (adj / 12) for f in q.f0]
        if tune:
            tune[1](q, score)
        g = np.convolve(np.pad(np.repeat(gain, [s[0] for s in score]), 4, mode="edge"), np.ones(9) / 9, "valid")
        q.volume = [float(a * b) for a, b in zip(q.volume, g, strict=True)]
        wav = _engine().frame_synthesis(q, style)
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(wav)
        tmp.replace(path)
    x, sr = sf.read(io.BytesIO(path.read_bytes()), always_2d=True)
    k = np.gcd(SR, sr)
    return signal.resample_poly(x.mean(axis=1), SR // k, sr // k)


def sing(notes, n, singer, tune=None):
    """notes: [(start, end, midi pitch, mora, dynamic)] in seconds of the stem -> stereo stem of n samples.
    Optional tune is a (version, edit) pair. edit(query, score) edits phonemes, pitch and volume before score dynamics.
    tune can also select a pair by phrase start time (seconds in the stem).
    For layered vocals, singer(start, render) can combine render(name) takes of the same phrase.
    """
    out = np.zeros(n)
    for ph in phrases(notes):
        # frames are counted from the start of the stem, so that rounding never accumulates
        f0 = round((ph[0][0] - PAD) * FPS)
        score, gain, pos = [], [], 0
        for a, b, p, mora, v in ph:
            i = max(pos, round(a * FPS) - f0)
            j = max(i + 2, round(b * FPS) - f0)
            if i > pos:
                score.append((i - pos, "", None))
                gain.append(gain[-1] if gain else v / 100)
            score.append((j - i, mora, p))
            gain.append(v / 100)
            pos = j
        score.append((round(PAD * FPS), "", None))
        gain.append(gain[-1])
        start = ph[0][0]
        edit = tune(start) if callable(tune) else tune

        def render(name):
            style, adj = SINGERS[name]
            return _phrase(score, gain, style, max(adj, max(x[2] for x in ph) - CEILING), edit)

        y = singer(start, render) if callable(singer) else render(singer)
        s = round(f0 * SR / FPS)
        a, b = max(0, s), min(n, s + len(y))
        out[a:b] += y[a - s:b - s]
    return np.repeat(out[:, None], 2, axis=1)
