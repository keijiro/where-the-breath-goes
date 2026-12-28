"""VOICEVOX phrasing, vocal timbre and lead effects for 息のゆくえ."""
from functools import partial

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, uniform_filter1d

from studio import voicevox
from studio.voice import phoneme
from studio.mix import add, chorus, db, eq, reverb, throw
from studio.render import PRE, SR
from studio.voicevox import FPS, PAD

from .song import SINGER


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def tune(q, score, *, depth, rate, soft=0):
    # Each mora here has one vowel. Consonants borrow frames from the previous
    # note, so use the actual vowel boundaries for both pitch and dynamics.
    vowels = []
    end = 0
    for ph in q.phonemes:
        start, end = end, end + ph.frame_length
        if ph.phoneme in ("a", "i", "u", "e", "o"):
            vowels.append((start, end))
    notes = [(m, p) for _, m, p in score if p is not None]
    words = "".join(m for m, _ in notes)
    # Phrase-specific rides (dB), counted from the first mora. Keep quiet
    # pickups audible and ease back the strong open vowels on the downbeats.
    rides = {
        "そらに": {0: 1.4, 1: 0.7},
        "ひかりがとどいて": {0: 2.7, 3: -1.3},
        "きれいだせかいわ": {7: -1.6},
        "いきしてここにいる": {4: -1, 5: -1, 7: 2.4, 8: -1},
        "とける": {2: 1.2},
    }.get(words, {})
    raw = 69 + 12 * np.log2(np.maximum(q.f0, 1) / 440)
    pitch = np.full(len(raw), float(notes[0][1]))
    volume = np.maximum(q.volume, 0)
    # The k in 綺麗だ and 凍える can be just two frames long. Borrow
    # time from the initial rest without moving the vowel off the beat.
    pause, onset = q.phonemes[:2]
    if pause.phoneme == "pau" and onset.phoneme in ("k", "t", "f", "h"):
        length = 6 if onset.phoneme == "k" else 5
        if onset.frame_length < length:
            a = vowels[0][0]
            pause.frame_length = a - length
            onset.frame_length = length
            volume[a - length:a] = np.linspace(0.004, 0.078, length)

    inflection = np.zeros_like(raw)
    for i, ((a, b), (_, key)) in enumerate(zip(vowels, notes, strict=True)):
        # Place the transition in the consonant, or just after the beat on
        # adjacent vowels. A small scoop starts each new breath.
        prev = vowels[i - 1][1] if i else 0
        fresh = a - prev >= 15
        pitch[(prev + a) // 2 + 1:] = key
        t = (np.arange(b - a) + 0.5) / FPS
        left = (b - a) / FPS - t
        if fresh:
            inflection[a:b] -= (0.82 - 0.35 * soft) * (1 - ease(t / 0.145))

        # Let a held note settle before opening into a narrow, gradual vibrato.
        release = i == len(notes) - 1 or vowels[i + 1][0] - b >= 15
        phase = (rate + 0.04 * (key - 69)) * t + 0.08 * t**2
        if soft >= 0.4 and b - a > 0.60 * FPS:
            # Keep a steady attack, then vary the speed and depth slightly
            # to avoid another regular pulse in the quiet sustains.
            phase += 0.043 * np.sin(2 * np.pi * 0.86 * t + i)
            wave = np.sin(2 * np.pi * phase) * (0.92 + 0.12 * np.sin(5 * t + key))
            inflection[a:b] += 0.16 * wave * ease((t - 0.19) / 0.53) * ease(left / 0.21)
        else:
            wave = np.sin(2 * np.pi * phase)
            inflection[a:b] += depth * wave * ease((t - 0.36 - 0.2 * soft) / 0.55) * ease(left / 0.18)
        if release:
            inflection[a:b] -= 0.26 * (1 - ease(left / 0.23))

        # Even out the vowel bodies, keeping consonants and breath noise intact.
        # The score's dynamics are applied separately by the singer.
        body = volume[a:b]
        strength = ease(t / 0.055) * ease(left / (0.14 if release else 0.055))
        centre = np.median(body)
        target = 0.15 * (max(centre, 0.02) / 0.15)**0.45
        swell = 0.93 + 0.18 * np.sin(np.pi * t / (t + left))
        target *= 10 ** (rides.get(i, 0) / 20)
        body += strength * (target * swell - body) * 0.83
        # Ease into the vowel, especially after a rest. Leave the consonant
        # audible. The pitch stays steady even as the voice recedes.
        if soft:
            attack = 0.16 if fresh else 0.085
            body *= 1 - soft * (0.42 if fresh else 0.18) * (1 - ease(t / attack))
            if release:
                body *= 1 - 0.36 * soft * (1 - ease(left / min(0.95, (b - a) / FPS * 0.65)))
        if release:
            # The final いる lasts nearly four seconds. Let it fall away
            # into the reverb over a full beat.
            fade = min(0.8, 0.24 * (b - a) / FPS)
            body *= 0.32 + 0.68 * ease(left / fade)

    pitch = gaussian_filter1d(pitch, 0.039 * FPS)
    # Retain small variations from the teacher, suppress wide scoops and
    # upward pitch spikes on releases. All offsets above are in semitones.
    detail = gaussian_filter1d(np.clip(raw - pitch, -1, 1), 1.8)
    pitch += gaussian_filter1d(inflection, 1) + 0.15 * detail
    q.f0 = np.where(np.array(q.f0) > 0, 440 * 2 ** ((pitch - 69) / 12), 0).tolist()
    q.volume = (volume * (1 - 0.19 * soft)).tolist()


# Bump the take number when editing the performance curves above.
TAKE = "where-breath-goes-2"


def softness_at(start, rides):
    times, _, softness = zip(*rides)
    return round(float(np.interp(start, times, softness)), 2)


def diffuse_air(x, seed):
    """Retain the changing energy and colour of the breath, not its repeated waveform."""
    # At a fixed pitch the whisper decoder can repeat at multiples of
    # one synthesis frame. Smooth the spectral envelope across adjacent
    # frames and excite it with fresh, unit-variance noise.
    n, hop = 1024, 240
    rng = np.random.default_rng(seed)
    _, _, z = signal.stft(x, SR, nperseg=n, noverlap=n - hop)
    _, _, noise = signal.stft(rng.standard_normal(len(x)), SR, nperseg=n, noverlap=n - hop)
    power = gaussian_filter1d(abs(z)**2, 2.5, axis=0)
    power = gaussian_filter1d(power, 4, axis=1)
    # Hann-windowed white noise has expected bin power 1.5/n.
    air = noise * np.sqrt(power * n / 1.5)
    return signal.istft(air, SR, nperseg=n, noverlap=n - hop)[1][:len(x)]


def sustain_mask(t, spans):
    """Crossfade inside vowels only, leaving transitions and releases intact."""
    mask = np.zeros_like(t)
    for a, b in spans:
        i, j = np.searchsorted(t, [a, b])
        u = t[i:j]
        mask[i:j] = ease((u - a - 0.09) / 0.16) * ease((b - u - 0.04) / 0.12)
    return mask


def smooth_sustains(breath, start, spans, amount, seed=0):
    first = round((start - PAD) * FPS)
    mask = sustain_mask(first / FPS + np.arange(len(breath)) / SR, spans)
    if not mask.any():
        return breath
    blend = amount * mask
    return np.sqrt(1 - blend**2) * breath + blend * diffuse_air(breath, first + seed)


def whisper(clear, hushed, soft, start, spans, seed=0):
    # Keep the pitched core from the normal style. Let only the airy part
    # of ヒソヒソ carry over, so even very quiet vowels stay in tune.
    cut = signal.butter(2, 1350, "highpass", fs=SR, output="sos")
    top = signal.sosfiltfilt(cut, clear)
    breath = signal.sosfiltfilt(cut, hushed)
    win = int(0.04 * SR)
    core = uniform_filter1d((clear - top)**2, win)
    air = uniform_filter1d(breath**2, win)
    voiced = np.clip(core / (core + 0.75 * air + 0.00003), 0, 1)
    # Let the breath outlast the bright harmonics on the declining vowel.
    crest = maximum_filter1d(core, int(0.28 * SR))
    tail = np.clip(1 - core / (crest + 0.00003), 0, 1)
    amount = soft * voiced * (1 + 0.25 * tail)
    breath = smooth_sustains(breath, start, spans, 0.97, seed)
    return clear - (0.22 * soft + 0.52 * amount) * top + (0.22 * soft + 0.4 * amount) * breath


def sing_soft(start, render, *, rides, spans, seed=0):
    # Change delivery at breaths only. Use the intermediate style to
    # bridge the more intimate verses and the open, clear choruses.
    # Each voice needs its own seed: the same noise twice is not a second breath.
    soft = softness_at(start, rides)
    if soft >= 0.7:
        return whisper(render(SINGER), render(SINGER + "（ヒソヒソ）"), soft, start, spans, seed)
    if soft >= 0.4:
        # This style already contains both tone and air. Keep the
        # harmonics below the sibilance band intact.
        x = render(SINGER + "（セクシー）")
        air = signal.sosfiltfilt(signal.butter(3, 4700, "highpass", fs=SR, output="sos"), x)
        return x - air + smooth_sustains(air, start, spans, 0.90, seed)
    return render(SINGER)


def tune_lead(start, *, rides):
    soft = softness_at(start, rides)
    edit = partial(tune, soft=soft, depth=0.14 - 0.085 * soft, rate=4.75 - 0.28 * soft)
    version = 2 if soft >= 0.4 else 1
    return (TAKE + f"-soft{version}-{soft:.2f}", edit)


def tune_harmony(start, *, rides, rate=5.05):
    # Narrow vibrato at a speed of its own, so that the voices do not pulse together.
    soft = softness_at(start, rides)
    return (TAKE + f"-harmony1-{soft:.2f}-{rate}", partial(tune, soft=soft, depth=0.07, rate=rate))


def ride(x, rides):
    """Section levels of a harmony voice."""
    times, gains, _ = zip(*rides)
    return x * db(np.interp(np.arange(len(x)) / SR, times, gains))[:, None]


def double_vowels(x, notes, rides):
    """A separate Metan take, heard only inside the quiet sustains."""
    if not voicevox.available():
        return
    line = []
    for a, b, key, _, note in notes:
        if note.d >= 1 and softness_at(a + PRE, rides) >= 0.4:
            _, vowel = phoneme(note.lyric, "a")
            line.append((a + PRE, b + PRE, key, voicevox.VOWELS[vowel], note.v))
    if not line:
        return
    # Slightly faster, independently phased vibrato. No consonant doubling.
    edit = (TAKE + "-double", partial(tune, soft=0.26, depth=0.11, rate=5.17))
    take = voicevox.sing(line, len(x), SINGER, edit)[:, 0]
    take = eq(take, [("hp", 550), ("lp", 4800)])
    for a, b, *_ in line:
        i, j = round(a * SR), round(b * SR)
        t = np.arange(i, j) / SR
        mask = sustain_mask(t, [(a, b)])
        # A quiet stereo chorus on the double alone. Keep the main voice
        # centred, with the delays fully faded before the next consonant.
        for c, delay, rate in [(0, 0.018, 0.43), (1, 0.033, 0.57)]:
            lag = delay + 0.0014 * np.sin(2 * np.pi * rate * t + c * np.pi)
            wet = np.interp(t - lag, t, take[i:j], left=0)
            x[i:j, c] += wet * mask * 0.14 * softness_at(a, rides)


def lead_mix(x, rides, held, beat, notes):
    """Tame the bright vowels, then widen the lead and add space."""

    # The voice is mono up to this point. Use a zero-phase split so only the
    # forward 2–4 kHz partials are pulled back when they dominate a vowel.
    dry = x[:, 0]
    band = signal.sosfiltfilt(signal.butter(2, [2200, 4300], "bandpass", fs=SR, output="sos"), dry)
    window = int(0.048 * SR)
    power = uniform_filter1d(dry**2, window)
    bright = uniform_filter1d(band**2, window)
    excess = np.clip((bright - 0.085 * power) / (power + 0.0004), 0, 0.29)
    dry = dry - band * uniform_filter1d(1.35 * excess, window)
    times, gains, softness = zip(*rides)
    t = np.arange(len(x)) / SR
    # A little less edge in the quiet phrases. Leave the air band open.
    warm = signal.sosfiltfilt(signal.butter(2, [1050, 4600], "bandpass", fs=SR, output="sos"), dry)
    dry -= warm * (0.31 * np.interp(t, times, softness))
    x = np.repeat(dry[:, None], 2, axis=1)
    double_vowels(x, notes, rides)
    x *= db(np.interp(t, times, gains))[:, None]

    # Widen the lead after the mono processing. Leave the sibilants centred.
    body = eq(x, [("hp", 240), ("lp", 5800)])
    x += chorus(body, 0.42, rate=0.36, depth=0.0028, base=0.019) - body

    # Let the hall open up in the quiet phrases. Keep the dotted-quarter
    # repeats on held vowels and duck them under the next line.
    send = x * (1 + 0.45 * np.interp(t, times, softness)**2)[:, None]
    hall = reverb(eq(send, [("hp", 320), ("lp", 6500)]), "hall")
    y = throw(send, held, 1.5 * beat, 0.54, 0.48, tone=(460, 3600), tuck=0.72)
    y[:len(x)] += x - send
    add(y, hall * 0.34, int(0.034 * SR))
    return y
