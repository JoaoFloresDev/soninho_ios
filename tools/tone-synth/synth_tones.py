#!/usr/bin/python3
"""Procedural wake tones for Sunrise.

Every sound the app ships is synthesized here from code (no samples, no
downloaded audio), so the app owns all of it. Output: one seamless 29 s loop
per tone, mono, 44.1 kHz, written as WAV and converted to IMA4 CAF (the
format iOS notification sounds accept) into soninho/Resources/Sounds/.

Design rules for a wake tone:
- soft attacks, no square/saw edges, nothing above ~8 kHz that hisses;
- steady level across the file (the app ramps the volume, not the file);
- the same loudness for every tone (RMS target) so switching tones in the
  picker does not jump in volume;
- the end crossfades into the start, so a looping player never clicks.

Run: /usr/bin/python3 tools/tone-synth/synth_tones.py
Needs numpy (the macOS system Python has it) and afconvert (macOS).
"""

import os
import subprocess
import sys
import wave

import numpy as np

# MARK: - Constants
SR = 44100
LOOP_SECONDS = 29.0          # notification sounds must stay under 30 s
XFADE_SECONDS = 2.0          # tail blended into the head for a seamless loop
TARGET_RMS_DB = -17.0        # A-weighted: same perceived level for every tone
PEAK_CEILING = 0.89          # -1 dBFS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "soninho", "Resources", "Sounds")


# MARK: - Helpers
def n_samples(seconds):
    return int(round(seconds * SR))


def time_axis(seconds):
    return np.arange(n_samples(seconds)) / SR


def note_hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12.0)


def shaped_noise(rng, count, slope=0.0, low=20.0, high=16000.0):
    """Noise with a 1/f^slope spectrum, band-limited with soft edges."""
    spectrum = np.fft.rfft(rng.standard_normal(count))
    freqs = np.fft.rfftfreq(count, 1.0 / SR)
    freqs[0] = 1.0
    gain = freqs ** (-slope / 2.0)
    gain *= 1.0 / (1.0 + (low / freqs) ** 4)    # soft high-pass
    gain *= 1.0 / (1.0 + (freqs / high) ** 4)   # soft low-pass
    out = np.fft.irfft(spectrum * gain, count)
    return out / (np.max(np.abs(out)) + 1e-9)


def smooth(signal, width):
    """Moving-average low-pass (width in samples) — distance / softness."""
    if width <= 1:
        return signal
    kernel = np.ones(width) / width
    return np.convolve(signal, kernel, mode="same")


def place(buffer, start_seconds, sound):
    """Adds `sound` into `buffer` at a time, wrapping past the end so events
    near the loop point continue at the start (keeps the loop seamless)."""
    start = n_samples(start_seconds) % len(buffer)
    end = start + len(sound)
    if end <= len(buffer):
        buffer[start:end] += sound
    else:
        first = len(buffer) - start
        buffer[start:] += sound[:first]
        rest = sound[first:]
        buffer[: len(rest)] += rest[: len(buffer)]


def attack_env(t, attack):
    return np.clip(t / max(attack, 1e-4), 0.0, 1.0) ** 2


def modal_tone(freq, seconds, partials, attack=0.004, brightness=1.0):
    """Struck/plucked tone: list of (ratio, amplitude, decay_seconds)."""
    t = time_axis(seconds)
    out = np.zeros_like(t)
    for ratio, amp, decay in partials:
        f = freq * ratio
        if f > 9000:
            continue
        amp = amp * (brightness if ratio > 1.5 else 1.0)
        out += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / decay)
    out *= attack_env(t, attack)
    tail = min(n_samples(0.05), len(out))
    out[-tail:] *= np.linspace(1, 0, tail)
    return out


def piano_note(freq, seconds, velocity=0.6):
    """Soft upright-piano note: two slightly detuned strings, inharmonic
    partials, softer hammer (fewer highs) at low velocity."""
    t = time_axis(seconds)
    inharm = 0.00035
    out = np.zeros_like(t)
    for n in range(1, 9):
        f = n * freq * np.sqrt(1 + inharm * n * n)
        if f > 7000:
            break
        amp = (velocity ** (n * 0.6)) / (n ** 1.2)
        decay_fast = 0.9 / (1 + 0.5 * (n - 1))
        decay_slow = 4.0 / (1 + 0.35 * (n - 1))
        env = 0.65 * np.exp(-t / decay_fast) + 0.35 * np.exp(-t / decay_slow)
        out += amp * env * (np.sin(2 * np.pi * f * 0.9996 * t) + np.sin(2 * np.pi * f * 1.0004 * t)) * 0.5
    out *= attack_env(t, 0.006)
    tail = n_samples(0.12)
    out[-tail:] *= np.linspace(1, 0, tail)
    return out


def pluck(freq, seconds, position=0.18):
    """Harp-like plucked string, additive: partial amplitudes from the pluck
    position, higher partials dying faster."""
    t = time_axis(seconds)
    out = np.zeros_like(t)
    for n in range(1, 13):
        f = n * freq
        if f > 8000:
            break
        amp = abs(np.sin(n * np.pi * position)) / (n ** 1.6)
        decay = 2.8 / (1 + 0.55 * (n - 1))
        out += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / decay)
    out *= attack_env(t, 0.003)
    tail = n_samples(0.08)
    out[-tail:] *= np.linspace(1, 0, tail)
    return out


def bird_call(rng, contour, seconds, harmonic=0.08):
    """One call: frequency contour (Hz over normalized time) with a smooth
    amplitude envelope. Integrating the frequency keeps the phase continuous."""
    count = n_samples(seconds)
    u = np.linspace(0, 1, count)
    freq = contour(u)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.sin(np.pi * u) ** 1.5
    tone = np.sin(phase) + harmonic * np.sin(2 * phase)
    return tone * env


# MARK: - Bird Library
def bird_phrase(rng, base):
    """A short song made of a few call shapes around a base pitch."""
    kind = rng.integers(0, 5)
    calls = []
    if kind == 0:   # two-note whistle (rising then falling)
        calls.append((0.0, bird_call(rng, lambda u: base * (1 + 0.35 * np.sin(np.pi * u)), 0.32)))
        calls.append((0.42, bird_call(rng, lambda u: base * (1.25 - 0.3 * u), 0.28)))
    elif kind == 1:  # soft trill
        notes = rng.integers(6, 11)
        for i in range(notes):
            f = base * (1.1 + 0.05 * np.sin(i))
            calls.append((i * 0.075, bird_call(rng, lambda u, f=f: f * (1 + 0.12 * u), 0.055)))
    elif kind == 2:  # descending chips
        for i in range(rng.integers(3, 6)):
            f = base * (1.5 - 0.12 * i)
            calls.append((i * 0.16, bird_call(rng, lambda u, f=f: f * (1.15 - 0.3 * u), 0.07)))
    elif kind == 3:  # warble
        calls.append((0.0, bird_call(
            rng, lambda u: base * (1.05 + 0.08 * u) + 0.09 * base * np.sin(2 * np.pi * 22 * u * 0.55), 0.55)))
    else:            # slow glide (cardinal-like)
        for i in range(rng.integers(2, 4)):
            calls.append((i * 0.38, bird_call(rng, lambda u: base * (1.4 - 0.55 * u), 0.3, harmonic=0.04)))
    length = max(start + len(sig) / SR for start, sig in calls) + 0.05
    out = np.zeros(n_samples(length))
    for start, sig in calls:
        s = n_samples(start)
        out[s:s + len(sig)] += sig
    return out


def dawn_chorus(rng, buffer_seconds, birds, density):
    """Several birds at different distances calling now and then."""
    total = np.zeros(n_samples(buffer_seconds))
    for base, level, softness in birds:
        t = rng.uniform(0, 2.0)
        while t < buffer_seconds:
            phrase = bird_phrase(rng, base * rng.uniform(0.95, 1.05)) * level
            place(total, t, smooth(phrase, softness))
            t += len(phrase) / SR + rng.uniform(1.0, 3.2) / density
    return total


# MARK: - Tones
def tone_sunrise(rng, seconds):
    """Default, the gentlest: a warm slow-moving pad (four chords, one per
    quarter of the loop) with a few soft bell notes on top."""
    t = time_axis(seconds)
    chords = [
        [48, 55, 64, 71, 74],   # Cmaj9
        [41, 53, 60, 64, 67],   # Fmaj7
        [45, 52, 60, 64, 71],   # Am(add9)
        [43, 50, 59, 62, 69],   # G6/9
    ]
    segment = LOOP_SECONDS / len(chords)
    out = np.zeros_like(t)
    for index, chord in enumerate(chords):
        center = (index + 0.5) * segment
        # Raised-cosine window per chord, wide enough to overlap neighbours,
        # evaluated on the circle so the last chord flows into the first.
        distance = np.abs(((t - center + LOOP_SECONDS / 2) % LOOP_SECONDS) - LOOP_SECONDS / 2)
        window = np.clip(1 - distance / (segment * 1.05), 0, 1)
        window = np.sin(window * np.pi / 2) ** 2
        voices = np.zeros_like(t)
        for v, midi in enumerate(chord):
            f = note_hz(midi)
            lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.07 + 0.02 * v) * t + v)
            for detune in (-0.003, 0.0, 0.003):
                voices += np.sin(2 * np.pi * f * (1 + detune) * t + v) * lfo / 3
            voices += 0.12 * np.sin(2 * np.pi * 2 * f * t) * lfo
        out += voices * window
    out /= np.max(np.abs(out)) + 1e-9
    bells = np.zeros_like(t)
    pentatonic = [72, 74, 76, 79, 81, 84]
    position = 1.2
    while position < seconds:
        midi = pentatonic[rng.integers(0, len(pentatonic))]
        bell = modal_tone(note_hz(midi), 3.2, [(1, 1.0, 1.6), (2.0, 0.18, 0.7), (3.01, 0.05, 0.3)], attack=0.02)
        place(bells, position, bell * rng.uniform(0.25, 0.4))
        position += rng.uniform(2.2, 3.4)
    return out * 0.8 + bells


def tone_birds(rng, seconds):
    """Morning birdsong: three birds near and far over a hush of air."""
    chorus = dawn_chorus(rng, seconds, birds=[
        (2500, 0.9, 4),     # close, clear
        (3100, 0.55, 7),    # mid distance
        (2000, 0.35, 12),   # far, softer and duller
    ], density=1.0)
    air = shaped_noise(rng, len(chorus), slope=1.0, low=300, high=4000) * 0.03
    return chorus + air


def tone_ocean(rng, seconds):
    """Waves on a beach: low surf that swells and breaks every 7-10 s."""
    count = n_samples(seconds)
    t = np.arange(count) / SR
    body = shaped_noise(rng, count, slope=1.6, low=40, high=1800)
    foam = shaped_noise(rng, count, slope=0.8, low=900, high=7000)
    # Wave periods add up to exactly one loop and the shape is evaluated on
    # the loop's circle, so the surf is in the same state at both ends.
    periods = [7.6, 6.9, 7.8, 6.7]
    circle = t % LOOP_SECONDS
    swell = np.zeros(count)
    position = 0.0
    for period in periods:
        rise = period * 0.62
        u = (circle - position) % LOOP_SECONDS
        up = np.clip(u / rise, 0, 1)
        down = np.where(u > rise, np.exp(-(u - rise) / (period * 0.22)), 1.0)
        swell = np.maximum(swell, (np.sin(up * np.pi / 2) ** 2) * down * rng.uniform(0.75, 1.0))
        position += period
    swell = smooth(swell, n_samples(0.08))
    return body * (0.3 + 0.7 * swell) + foam * 0.5 * swell ** 3


def tone_gentle(rng, seconds):
    """Music box / kalimba lullaby: soft tines in a slow pentatonic tune."""
    tune = [72, 76, 79, 76, 74, 72, 69, 72, 74, 76, 79, 81, 79, 76, 74, 72]
    out = np.zeros(n_samples(seconds))
    beat = seconds / (len(tune) * 2)
    for i, midi in enumerate(tune * 2):
        tine = modal_tone(note_hz(midi), 2.4, [(1, 1.0, 0.9), (5.95, 0.10, 0.12), (2.0, 0.06, 0.4)], attack=0.003)
        place(out, i * beat, tine * (0.85 if i % 2 else 1.0))
    return out


def tone_piano(rng, seconds):
    """Soft piano: a calm right-hand line over broken chords, 66 bpm."""
    beat = 60 / 66
    bars = [  # (left-hand broken chord, right-hand melody notes per beat)
        ([48, 55, 64], [72, None, 76, 74]),
        ([45, 52, 60], [72, None, 69, None]),
        ([41, 48, 57], [69, 72, 77, 76]),
        ([43, 50, 59], [74, None, 71, None]),
        ([48, 55, 64], [76, None, 79, 77]),
        ([45, 52, 60], [76, None, 72, None]),
        ([41, 48, 57], [74, 72, 69, 72]),
        ([43, 50, 59], [71, None, 67, None]),
    ]
    out = np.zeros(n_samples(seconds))
    position = 0.0
    while position < seconds:
        for chord, melody in bars:
            for k, midi in enumerate(chord):
                place(out, position + k * beat * 0.5, piano_note(note_hz(midi), 3.0, velocity=0.45) * 0.55)
            for k, midi in enumerate(melody):
                if midi is not None:
                    place(out, position + k * beat, piano_note(note_hz(midi), 2.6, velocity=0.5) * 0.8)
            position += 4 * beat
            if position >= seconds:
                break
    return out


def tone_forest(rng, seconds):
    """Forest morning: breeze in the leaves with a few distant birds."""
    count = n_samples(seconds)
    t = np.arange(count) / SR
    breeze = shaped_noise(rng, count, slope=1.4, low=80, high=1200)
    leaves = shaped_noise(rng, count, slope=0.6, low=1500, high=6000)
    gust = 0.55 + 0.25 * np.sin(2 * np.pi * 2 / LOOP_SECONDS * t + 1.0) + 0.2 * np.sin(2 * np.pi * 4 / LOOP_SECONDS * t)
    birds = dawn_chorus(rng, seconds, birds=[(2800, 0.45, 9), (2200, 0.3, 14)], density=0.55)
    return breeze * gust * 0.45 + leaves * gust ** 3 * 0.12 + birds


def tone_chimes(rng, seconds):
    """Wind chimes: tubular partials, struck in loose clusters, long ring."""
    notes = [74, 76, 78, 81, 83, 86]   # D major pentatonic
    out = np.zeros(n_samples(seconds))
    position = 0.3
    while position < seconds:
        cluster = rng.integers(1, 4)
        for c in range(cluster):
            midi = notes[rng.integers(0, len(notes))]
            chime = modal_tone(note_hz(midi), 4.5,
                               [(1, 1.0, 2.2), (2.76, 0.35, 0.9), (5.40, 0.12, 0.35), (8.93, 0.04, 0.15)],
                               attack=0.008)
            place(out, position + c * rng.uniform(0.12, 0.3), chime * rng.uniform(0.45, 0.8))
        position += rng.uniform(1.1, 2.4)
    air = shaped_noise(rng, len(out), slope=1.5, low=100, high=900) * 0.04
    return out + air


def tone_harp(rng, seconds):
    """Harp: slow rising arpeggios over C - Am - F - G."""
    chords = [[48, 55, 60, 64, 67, 72], [45, 52, 57, 60, 64, 69],
              [41, 48, 53, 57, 60, 65], [43, 50, 55, 59, 62, 67]]
    out = np.zeros(n_samples(seconds))
    step = 0.3
    bar = seconds / 8
    for b in range(8):
        chord = chords[b % len(chords)]
        for k, midi in enumerate(chord):
            place(out, b * bar + k * step, pluck(note_hz(midi), 3.4) * (0.7 + 0.05 * k))
    return out


def tone_rain(rng, seconds):
    """Soft rain on leaves: a steady wash with light droplets."""
    count = n_samples(seconds)
    t = np.arange(count) / SR
    wash = shaped_noise(rng, count, slope=1.1, low=200, high=5000)
    wash *= 0.85 + 0.15 * np.sin(2 * np.pi * 3 / LOOP_SECONDS * t)
    drops = np.zeros(count)
    for _ in range(int(seconds * 14)):
        f = rng.uniform(1800, 4200)
        length = rng.uniform(0.008, 0.02)
        tt = time_axis(length)
        drop = np.sin(2 * np.pi * f * tt * (1 - 0.3 * tt / length)) * np.exp(-tt / (length * 0.3))
        place(drops, rng.uniform(0, seconds), drop * rng.uniform(0.05, 0.25))
    return wash * 0.6 + smooth(drops, 3)


def tone_marimba(rng, seconds):
    """Warm marimba: soft mallets, a slow pentatonic melody with a bass."""
    melody = [67, 69, 72, 74, 72, 69, 67, 64, 67, 69, 72, 76, 74, 72, 69, 72]
    bass = [48, 45, 41, 43]
    out = np.zeros(n_samples(seconds))
    beat = seconds / 32
    partials = [(1, 1.0, 0.9), (3.93, 0.18, 0.18), (9.2, 0.03, 0.05)]
    for i in range(32):
        midi = melody[i % len(melody)]
        place(out, i * beat, modal_tone(note_hz(midi), 2.0, partials, attack=0.004) * 0.75)
        if i % 8 == 0:
            low = bass[(i // 8) % len(bass)]
            place(out, i * beat, modal_tone(note_hz(low), 2.6, partials, attack=0.006) * 0.6)
    return out


TONES = {
    "sunrise": tone_sunrise,
    "birds": tone_birds,
    "ocean": tone_ocean,
    "gentle": tone_gentle,
    "piano": tone_piano,
    "forest": tone_forest,
    "chimes": tone_chimes,
    "harp": tone_harp,
    "rain": tone_rain,
    "marimba": tone_marimba,
}


# MARK: - Mastering
def loopable(raw):
    """`raw` is LOOP + XFADE seconds; blend its tail over its head with an
    equal-power crossfade so sample N-1 flows into sample 0."""
    loop = n_samples(LOOP_SECONDS)
    fade = n_samples(XFADE_SECONDS)
    out = raw[:loop].copy()
    tail = raw[loop:loop + fade]
    ramp = np.linspace(0, np.pi / 2, len(tail))
    out[: len(tail)] = out[: len(tail)] * np.sin(ramp) + tail * np.cos(ramp)
    return out


def a_weighted_rms(signal):
    """RMS after an A-weighting curve: the ear hears 3 kHz birds far louder
    than a 200 Hz pad at the same plain RMS, so tones are matched on this."""
    spectrum = np.fft.rfft(signal)
    f = np.fft.rfftfreq(len(signal), 1.0 / SR)
    f2 = f ** 2
    ra = (12194 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    ra = ra / ra[np.argmin(np.abs(f - 1000))]
    weighted = np.fft.irfft(spectrum * ra, len(signal))
    return np.sqrt(np.mean(weighted ** 2)) + 1e-12


def master(signal):
    signal = signal - np.mean(signal)
    signal = signal * (10 ** (TARGET_RMS_DB / 20) / a_weighted_rms(signal))
    # Soft-knee limiter above -6 dBFS: only rare peaks are touched.
    knee = 0.5
    over = np.abs(signal) > knee
    compressed = knee + (1 - knee) * np.tanh((np.abs(signal) - knee) / (1 - knee))
    signal = np.where(over, np.sign(signal) * compressed, signal)
    peak = np.max(np.abs(signal))
    if peak > PEAK_CEILING:
        signal *= PEAK_CEILING / peak
    return signal


def write_wav(path, signal):
    pcm = np.clip(signal, -1, 1)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(pcm.tobytes())


def stats(signal):
    rms = a_weighted_rms(signal)
    spectrum = np.abs(np.fft.rfft(signal))
    freqs = np.fft.rfftfreq(len(signal), 1.0 / SR)
    centroid = float(np.sum(freqs * spectrum) / (np.sum(spectrum) + 1e-12))
    # Loop seam as a multiple of the file's own typical sample step: <= ~1
    # means the jump from the last sample to the first is inaudible.
    typical = float(np.percentile(np.abs(np.diff(signal)), 99)) + 1e-12
    seam = abs(float(signal[-1] - signal[0])) / typical
    return 20 * np.log10(rms + 1e-12), 20 * np.log10(np.max(np.abs(signal)) + 1e-12), centroid, seam


# MARK: - Main
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    only = set(sys.argv[1:])
    for index, (name, generator) in enumerate(TONES.items()):
        if only and name not in only:
            continue
        rng = np.random.default_rng(1000 + index)
        raw = generator(rng, LOOP_SECONDS + XFADE_SECONDS)
        signal = master(loopable(raw))
        wav_path = os.path.join(OUT_DIR, f"{name}_alarm.wav")
        caf_path = os.path.join(OUT_DIR, f"{name}_alarm.caf")
        write_wav(wav_path, signal)
        subprocess.run(["afconvert", "-f", "caff", "-d", "ima4", wav_path, caf_path], check=True)
        os.remove(wav_path)
        rms_db, peak_db, centroid, seam = stats(signal)
        print(f"{name:8s} rms(A) {rms_db:6.1f} dBFS  peak {peak_db:5.1f} dBFS  centroid {centroid:6.0f} Hz  "
              f"seam/p99 step {seam:.2f}  -> {os.path.relpath(caf_path, ROOT)}")


if __name__ == "__main__":
    main()
