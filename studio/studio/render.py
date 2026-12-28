"""Render layer: every Part becomes its own MIDI file and its own SpessaSynth Core stem (cached by content hash)."""
from __future__ import annotations

import hashlib
import io
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

import mido
import numpy as np
import soundfile as sf

from .score import Part, Section

ROOT = Path(__file__).resolve().parent.parent
SF2 = ROOT / "soundfonts" / "GeneralUser-GS.sf2"
CACHE = ROOT / "build" / "stems"
RENDERER = Path(__file__).with_name("spessa.mjs")
SR = 48000
PRE = 0.25      # seconds of pre-roll in each stem, so that humanised notes may start early
TAIL = 5.0
PPQ = 4800      # stems are written at a fixed 120 bpm: 9600 ticks per second


def _setup(part: Part, ch):
    bank, prog = part.patch
    m = mido.Message
    out = []
    if not part.drum:
        out.append(m("control_change", channel=ch, control=0, value=bank))
    out += [m("program_change", channel=ch, program=prog),
            m("control_change", channel=ch, control=7, value=100),
            m("control_change", channel=ch, control=10, value=64),
            m("control_change", channel=ch, control=11, value=100 if part.expr else 127),
            m("control_change", channel=ch, control=91, value=0),
            m("control_change", channel=ch, control=93, value=0)]
    for c, v in ((101, 0), (100, 0), (6, part.bendrange), (38, 0), (101, 127), (100, 127)):
        out.append(m("control_change", channel=ch, control=c, value=v))
    out += [m("control_change", channel=ch, control=c, value=v) for c, v in part.static_cc.items()]
    return out


def _message(e, ch):
    _, _, kind, a, b = e
    if kind == "on":
        return mido.Message("note_on", channel=ch, note=a, velocity=b)
    if kind == "off":
        return mido.Message("note_off", channel=ch, note=a, velocity=0)
    if kind == "cc":
        return mido.Message("control_change", channel=ch, control=a, value=b)
    return mido.Message("pitchwheel", channel=ch, pitch=max(-8192, min(8191, a)))


def stem_midi(part: Part) -> bytes:
    ch = 9 if part.drum else 0
    mid = mido.MidiFile(type=0, ticks_per_beat=PPQ)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=500000))
    tr.extend(_setup(part, ch))
    now = 0
    for e in part.events():
        tick = max(now, int((e[0] + PRE) * PPQ * 2))
        tr.append(_message(e, ch).copy(time=tick - now))
        now = tick
    tr.append(mido.MetaMessage("end_of_track", time=int(TAIL * PPQ * 2)))
    buf = io.BytesIO()
    mid.save(file=buf)
    return buf.getvalue()


@cache
def _engine_key():
    digest = hashlib.sha256(str(SR).encode())
    for path in (RENDERER, ROOT / "package-lock.json", SF2):
        digest.update(path.read_bytes())
    return digest.digest()


def _stem_path(part: Part):
    data = stem_midi(part)
    key = hashlib.sha256(_engine_key() + data).hexdigest()[:16]
    CACHE.mkdir(parents=True, exist_ok=True)
    wav = CACHE / f"{part.section.name}.{part.name}.{key}.wav"
    if not wav.exists():
        mid = wav.with_suffix(".mid")
        mid.write_bytes(data)
        with TemporaryDirectory(dir=CACHE) as tmp:
            output = Path(tmp) / "stem.wav"
            result = subprocess.run(["node", RENDERER, SF2, mid, output, str(SR)],
                                    stdout=subprocess.PIPE, text=True, check=True)
            print(f"   {part.name}: {result.stdout.strip()}", flush=True)
            output.replace(wav)
    return wav


def read_stem(path):
    x, sr = sf.read(path, always_2d=True)
    if sr != SR or x.shape[1] != 2:
        raise ValueError(f"Unexpected stem format: {path}")
    return x


def render_part(part: Part):
    return read_stem(_stem_path(part))


def render(section: Section):
    # Read one stem at a time in the mixer, avoiding a second full set of buffers.
    parts = [p for p in section.parts if p.notes]
    with ThreadPoolExecutor(4) as ex:
        return dict(zip([p.name for p in parts], ex.map(_stem_path, parts)))


def full_midi(sections, offsets, path):
    """The whole song as one ordinary multitrack MIDI file with a real tempo map (for DAWs and notation)."""
    ppq = 960
    mid = mido.MidiFile(type=1, ticks_per_beat=ppq, charset="utf-8")
    meta = mido.MidiTrack()
    mid.tracks.append(meta)
    base, tempo_ev = 0.0, []
    for s in sections:
        tempo_ev.append((base, mido.MetaMessage("marker", text=s.title)))
        num, den = (int(s.meter), 4) if s.meter == int(s.meter) else (int(s.meter * 2), 8)
        tempo_ev.append((base, mido.MetaMessage("time_signature", numerator=num, denominator=den)))
        step = s.beats if len(s.tempo_pts) == 1 else 0.5
        for b in np.arange(0, s.beats, step):
            tempo_ev.append((base + b, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(s.bpm(b + step / 2)))))
        s._base = base
        base += np.ceil(s.beats + s.gap * s.bpm(s.beats) / 60)
    now = 0
    for b, msg in tempo_ev:
        t = int(round(b * ppq))
        meta.append(msg.copy(time=t - now))
        now = t
    for s in sections:
        free = [c for c in range(16) if c != 9]
        kits, n = [], 0
        for p in (q for q in s.parts if q.notes):
            if p.drum:                       # one port per kit, and a new port for every 15 instruments
                if p.patch not in kits:
                    kits.append(p.patch)
                ch, port = 9, kits.index(p.patch)
            else:
                ch, port, n = free[n % 15], n // 15, n + 1
            tr = mido.MidiTrack()
            mid.tracks.append(tr)
            tr.append(mido.MetaMessage("track_name", name=f"{s.title} - {p.name}"))
            tr.append(mido.MetaMessage("midi_port", port=port))
            now = 0
            start = int(s._base * ppq)
            for msg in _setup(p, ch):
                tr.append(msg.copy(time=start - now))
                now = start
            evs = p.events()
            evs = sorted(evs + [(x[0], 2.5, "lyric", x[4].lyric, 0) for x in p.played if x[4].lyric], key=lambda e: (e[0], e[1]))
            for e in evs:
                t = max(now, int((s._base + s.beat(max(0, e[0]))) * ppq))
                msg = mido.MetaMessage("lyrics", text=e[3]) if e[2] == "lyric" else _message(e, ch)
                tr.append(msg.copy(time=t - now))
                now = t
    mid.save(path)
