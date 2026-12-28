import unittest

import numpy as np

from songs.where_breath_goes.chorus_mix import install
from studio.mix import db
from studio.render import PRE, SR
from studio.score import Section


class ChorusMixTests(unittest.TestCase):
    def test_piano_mids_follow_vocal_phrases(self):
        section = Section("test", bars=4, tempo=120, marks=[(1, "1B"), (2, "サビ2"), (4, "間奏")])
        lead = section.part("vocal", (1, 81), human=(0, 0))
        lead.add(4, 3, 72)
        lead.events()
        piano = section.part("piano", (0, 0))
        kick = section.part("kick", (128, 8), drum=True, rev=0)
        install(section, lead)
        self.assertNotIn("automation", kick.mix)

        t = np.arange(8 * SR) / SR - PRE
        tone = np.sin(2 * np.pi * 360 * t)
        stereo = np.column_stack((tone * 1.5, tone * 0.5))
        x = stereo.copy()
        wet = piano.mix["automation"](x, 0.4)
        # At 120 bpm the band transition begins two beats before bar 2.
        outside = (t < 1.0) | (t > 6.5)
        np.testing.assert_array_equal(x[outside], stereo[outside])
        np.testing.assert_array_equal(wet[outside], 0.4 * stereo[outside])

        # Measure the side signal to isolate the fader from the centre EQ.
        for time, fraction in [(1.25, 0.15625), (1.5, 0.5), (1.75, 0.84375)]:
            i = round((time + PRE) * SR) + 8
            self.assertAlmostEqual((x[i, 0] - x[i, 1]) / tone[i], db(-0.55 * fraction), places=4)

        sung = (t > 2.4) & (t < 3.1)
        pause = (t > 4) & (t < 5)
        mid = x.mean(axis=1)
        self.assertLess(mid[sung].std(), 0.8 * mid[pause].std())
        np.testing.assert_allclose((x[:, 0] - x[:, 1])[sung], tone[sung] * db(-0.55), atol=1e-12)
        np.testing.assert_allclose(wet[sung], x[sung] * db(-3.5) * 0.4)

    def test_vocal_entry_preserves_chorus_body(self):
        section = Section("test", bars=10, tempo=120, marks=[(1, "1B"), (5, "サビ1"), (9, "間奏")])
        lead = section.part("vocal", (1, 81), human=(0, 0))
        lead.add(16, 8, 72)
        lead.events()
        install(section, lead)
        t = np.arange(20 * SR) / SR - PRE
        # Compare a low and high partial on the same ride.
        original = np.column_stack([np.sin(2 * np.pi * hz * t) for hz in (320, 3800)])
        x = original.copy()
        send = lead.mix["automation"](x, 0.3)
        np.testing.assert_array_equal(x[t < 4], original[t < 4])
        before = (t > 6.5) & (t < 7.5)
        self.assertGreater(x[before, 0].std(), original[before, 0].std())
        opening = (t > 8) & (t < 8.5)
        self.assertLess(x[opening, 1].std(), x[opening, 0].std())
        body = (t > 12) & (t < 15)
        np.testing.assert_allclose(x[body], original[body] * db(1.1 * 0.85), atol=1e-12)
        np.testing.assert_allclose(send[body], x[body] * db(-3.5 * 0.85) * 0.3, atol=1e-12)
