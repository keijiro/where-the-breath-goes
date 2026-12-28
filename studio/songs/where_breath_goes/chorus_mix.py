"""Fader, centre EQ and reverb rides for the three full choruses."""
from functools import cache, partial

import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d

from studio.mix import db
from studio.render import PRE, SR

# Fader, centre low-mid and presence gains in dB, relative to the verse mix.
# Keep the rhythm section and the stereo edges of the instruments intact.
RIDES = {
    "vocal":         ( 1.10,  0.0,  0.0),
    "harmony_low":   (-1.65,  0.0, -0.8),
    "harmony_high":  (-1.35,  0.0, -0.7),
    "piano":         (-0.55, -2.7, -1.8),
    "pad":           (-1.60, -1.4, -0.8),
    "choir":         (-1.80, -1.0, -1.2),
    "celli":         (-0.35, -1.4,  0.0),
    "violas":        (-0.50, -1.2, -1.0),
    "violins":       (-0.40,  0.0, -1.6),
    "violins_2":     (-0.40,  0.0, -1.2),
    "guitar":        (-0.40,  0.0, -1.7),
    "vibes":         (-0.30,  0.0, -1.2),
}


# Chorus strength, extra lift on the last word, opening gain and high shelf (dB).
# The last chorus already has a long crescendo in track.py.
ENTRIES = {
    "サビ1": (0.85, 1.00, -0.75, -2.4),
    "サビ2": (1.00, 0.90, -0.65, -2.1),
    "大サビ": (1.20, 0.00, -0.40, -1.6),
}


def smooth(t, start, end):
    u = np.clip((t - start) / (end - start), 0, 1)
    return u * u * (3 - 2 * u)


def install(section, lead):
    windows = []
    for (bar, label), (end, _) in zip(section.marks, section.marks[1:]):
        if label in ENTRIES:
            a, b = (section.time((n - 1) * section.meter) + PRE for n in (bar, end))
            beat = 60 / section.bpm((bar - 1) * section.meter)
            windows.append((a, b, beat, label))

    @cache
    def curves(a, b, beat, label):
        strength, lift, opening, shelf = ENTRIES[label]
        i, j = max(0, round((a - 12 * beat) * SR)), round((b + 0.45) * SR)
        t = np.arange(i, j) / SR - a
        tail = np.interp(t, [b - a - 0.08, b - a + 0.45], [1, 0])
        # Bring the voices closer over two bars. Let the instruments follow in
        # the final two beats so the previous phrase still has its full backing.
        voices = strength * smooth(t, -8 * beat, 1.5 * beat) * tail
        band = strength * smooth(t, -2 * beat, 0) * tail

        # Keep the break between the two phrases. Make the gain and timbre
        # handoff in the breath before the opening consonant of "きれいだ".
        handoff = smooth(t, -0.48 * beat, -0.12 * beat)
        word = smooth(t, -5 * beat, -3.6 * beat) * (1 - handoff)
        entry = handoff * (1 - smooth(t, 0, 8 * beat))
        gain = lift * word + opening * entry
        treble = 0.8 * lift * word + shelf * entry
        if label == "大サビ":
            # Shape the existing crescendo across 私も / 世界に / なる so
            # the jump doesn't simply move back a bar to the sustained なる.
            rise = smooth(t, -12 * beat, -7 * beat)
            settle = smooth(t, -5.5 * beat, -3.5 * beat)
            gain += 1.05 * rise - 1.6 * settle + 0.55 * handoff
            treble += 0.8 * rise * (1 - handoff)

        # Smooth over syllables so the accompaniment recovers in phrase gaps.
        active = np.zeros(len(t))
        for start, stop, *_ in lead.played:
            if start < b and stop > a - 8 * beat:
                first = max(0, round((start - 0.16) * SR) - i)
                last = round((stop + 0.09) * SR) - i
                active[first:last] = 1
        return slice(i, j), voices, band, uniform_filter1d(active, round(0.19 * SR)), gain, treble

    def automate(x, reverb, name):
        level, low, presence = RIDES[name]
        send = x * reverb
        for window in windows:
            span, voices, band, active, gain, treble = curves(*window)
            fade = voices if name in ("vocal", "harmony_low", "harmony_high") else band
            y = x[span]
            if name == "vocal":
                # Filter the lead alone, keeping the original take and its timing.
                hp = signal.butter(2, 1550, btype="highpass", fs=SR, output="sos")
                y += signal.sosfiltfilt(hp, y, axis=0) * (db(treble) - 1)[:, None]
                y *= db(gain)[:, None]
            if low or presence:
                depth = fade * active
                mid = y.mean(axis=1)
                for amount, limits in ((low, (225, 570)), (presence, (800, 4400))):
                    if amount:
                        sos = signal.butter(2, limits, btype="bandpass", fs=SR, output="sos")
                        cut = signal.sosfiltfilt(sos, mid) * (db(amount * depth) - 1)
                        y += cut[:, None]
            y *= db(level * fade)[:, None]
            send[span] = y * db(-3.5 * fade)[:, None] * reverb
        return send

    for part in section.parts:
        if part.name in RIDES:
            part.mix["automation"] = partial(automate, name=part.name)
