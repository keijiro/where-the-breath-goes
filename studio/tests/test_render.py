"""Integration checks using the installed SpessaSynth Core and GeneralUser GS."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import mido
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d

from songs.where_breath_goes.track import make
from studio import mix, render
from studio.score import Section


class RenderTests(unittest.TestCase):
    def synthesize(self, bank, program):
        section = Section("probe", bars=1, tempo=120)
        part = section.part("probe", (bank, program), drum=bank == 128, human=(0, 0), gate=1, accent=0)
        part.add(0, 1, 38 if part.drum else 60, 90)
        with tempfile.TemporaryDirectory() as folder:
            mid = Path(folder) / "probe.mid"
            wav = mid.with_suffix(".wav")
            mid.write_bytes(render.stem_midi(part))
            seconds = mido.MidiFile(mid).length
            result = subprocess.run(["node", render.RENDERER, render.SF2, mid, wav, str(render.SR)],
                                    capture_output=True, text=True, check=True)
            self.assertEqual(sf.info(wav).subtype, "FLOAT")
            samples = render.read_stem(wav)
        self.assertEqual(len(samples), round(seconds * render.SR))
        start = round(render.PRE * render.SR)
        self.assertFalse(samples[:start].any())
        self.assertGreater(np.abs(samples[start:start + render.SR]).max(), 1e-4)
        return result.stdout.strip(), samples

    def test_gs_variation(self):
        gm, square = self.synthesize(0, 80)
        gs, sine = self.synthesize(8, 80)
        self.assertEqual(gm, "0:80 Square Lead")
        self.assertEqual(gs, "8:80 Sine Wave")
        self.assertFalse(np.allclose(square, sine))

    def test_drum_kit(self):
        self.assertEqual(self.synthesize(128, 16)[0], "128:16 Power")

    def test_missing_variation(self):
        with self.assertRaises(subprocess.CalledProcessError) as err:
            self.synthesize(99, 80)
        self.assertIn("Missing GS preset", err.exception.stderr)

    def test_reverse_cymbal(self):
        section = make()
        part = next(p for p in section.parts if p.name == "reverse")
        x = mix.eq(render.render_part(part), part.mix["eq"])
        for fx in part.mix["fx"]:
            x = fx(x)
        for bar in (21, 45, 77):
            i = round((section.time((bar - 1) * 4) + render.PRE) * render.SR)
            power = np.mean(x[i - render.SR:i + render.SR] ** 2, axis=1)
            peak = uniform_filter1d(power, round(render.SR * 0.01)).argmax()
            self.assertLessEqual(abs(peak - render.SR), render.SR * 0.001)


if __name__ == "__main__":
    unittest.main()
