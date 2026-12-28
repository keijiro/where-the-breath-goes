"""Build a song: uv run python -m studio.build songs/<name> [--only track] [--check]

--only   render just these sections (written to build/<song>/<section>.wav)
--check  score analysis only, no audio
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import soundfile as sf

from . import listen, mix, render, voicevox

ROOT = render.ROOT


def _one(mod, out, check):
    sec = importlib.import_module(mod).make()
    log = []
    if sec.marks:
        for i, (bar, _) in enumerate(sec.marks):
            end = sec.marks[i + 1][0] - 1 if i + 1 < len(sec.marks) else sec.bars
            listen.roll(sec, out / f"{sec.name}.roll{i:02d}.png", bar, end)
    else:
        listen.roll(sec, out / f"{sec.name}.roll.png")
    log += [f"   {c}" for c in listen.clashes(sec)[:60]]
    if check:
        return sec.name, None, "\n".join([f"== {sec.title} ({sec.seconds:.1f} s)", *log])
    if any(p.mix.get("singer") for p in sec.parts) and not voicevox.available():
        raise RuntimeError("This score requires VOICEVOX Core and s0.vvm. See README.md.")
    m, solo, band = mix.mix_section(sec, render.render(sec))
    sf.write(out / f"{sec.name}.wav", m, render.SR, subtype="FLOAT")
    sf.write(out / f"{sec.name}.band.wav", band, render.SR, subtype="FLOAT")
    return sec.name, out / f"{sec.name}.wav", "\n".join([listen.report(sec, m, solo), *log])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song")
    ap.add_argument("--only", default="")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "build" / "mpl"))
    t0 = time.time()
    sys.path.insert(0, str(ROOT))
    pkg = Path(a.song).as_posix().strip("/").replace("/", ".")
    song = importlib.import_module(f"{pkg}.song")
    out = ROOT / "build" / song.NAME
    out.mkdir(parents=True, exist_ok=True)
    names = [s for s in song.SECTIONS if not a.only or s in a.only.split(",")]
    with ProcessPoolExecutor(5) as ex:
        res = list(ex.map(_one, [f"{pkg}.{n}" for n in names], [out] * len(names), [a.check] * len(names)))
    for _, _, log in res:
        print(log)
    if a.check:
        return
    if a.only and not all((out / f"{n}.wav").exists() for n in song.SECTIONS):
        print(f"-- {time.time() - t0:.1f} s (partial build)")
        return
    # a complete set of sections is mastered into the deliverables
    secs = [importlib.import_module(f"{pkg}.{n}").make() for n in song.SECTIONS]
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    skip = getattr(song, "SKIP", 0.0)           # seconds trimmed from the front (a silent pickup bar)
    versions = [("", "")] + ([(".band", "-offvocal")] if getattr(song, "OFFVOCAL", False) else [])
    for src, suffix in versions[::-1]:
        raw, offs = mix.assemble(secs, [sf.read(out / f"{s.name}{src}.wav")[0] for s in secs])
        offs = [o - skip for o in offs]
        y = mix.master(raw[int(skip * render.SR):], song.LOUDNESS, getattr(song, "CEILING", -1.0))
        wav = dist / f"{song.NAME}{suffix}.wav"
        credit = f" / Vocal: {song.VOCAL}" if hasattr(song, "VOCAL") and not suffix else ""
        sf.write(wav, y, render.SR, subtype="PCM_24")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "320k",
                        "-metadata", f"title={song.TITLE}{' (off vocal)' if suffix else ''}", "-metadata", f"artist={song.ARTIST}",
                        "-metadata", f"comment={song.COMMENT}{credit}", wav.with_suffix(".mp3")], check=True)
    render.full_midi(secs, offs, dist / f"{song.NAME}.mid")
    marks = [(max(0.0, o + s.time((bar - 1) * s.meter)), label) for o, s in zip(offs, secs) for bar, label in (s.marks or [(1, s.title)])]
    (out / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1))
    listen.overview(y, marks, out / "overview.png")
    print(f"== master  {len(y) / render.SR:.1f} s, {mix.lufs(y):.1f} LUFS, balance "
          + "  ".join(f"{k} {v:.1f}" for k, v in listen.balance(y).items()))
    for o, n in marks:
        print(f"   {int(o // 60)}:{o % 60:04.1f}  {n}")
    print(f"-- {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
