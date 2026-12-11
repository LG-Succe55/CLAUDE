"""Procedural score for the continuation (film time 8.6 s -> 45 s), in A1's C-minor world.

Writes: <out>_music.wav (continuation score only, film-time aligned from 0 s)
        and the full 45 s mix with A1's original audio: <out>_full.wav
"""
import sys, math
import numpy as np
from scipy import signal

SR = 48000
DUR = 45.0
N = int(SR * DUR)
rng = np.random.default_rng(11)
A1_RAW, OUT = sys.argv[1], sys.argv[2]
# hub reveal and exchange-ripple times exported by render_cont.py --cues-out (optional 3rd arg)
import json
CUES = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {'reveals': [[0, 11.9], [1, 24.35], [2, 16.65], [3, 20.05]], 'emits': []}
CUE = {h: t for h, t in CUES['reveals']}

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'])}
def m(name):  # 'Eb4' -> midi
    p, o = name[:-1], int(name[-1]); return 12 * (o + 1) + NOTE[p]

t = np.arange(N) / SR
L = np.zeros(N); R = np.zeros(N)

def env_adsr(n, a, r, sustain_len):
    e = np.ones(n)
    na = max(1, int(a * SR)); nr = max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na) ** 1.5
    if nr < n: e[-nr:] *= np.linspace(1, 0, nr) ** 2
    return e

def add(sig, start, gain=1.0, pan=0.0):
    i0 = int(start * SR)
    if i0 >= N: return
    sig = sig[:N - i0]
    gl = math.cos((pan + 1) * math.pi / 4); gr = math.sin((pan + 1) * math.pi / 4)
    if sig.ndim == 1:
        L[i0:i0 + len(sig)] += sig * gain * gl; R[i0:i0 + len(sig)] += sig * gain * gr
    else:
        L[i0:i0 + len(sig)] += sig[:, 0] * gain; R[i0:i0 + len(sig)] += sig[:, 1] * gain

# --------------------------------------------------------------- pad (detuned saws, slow filter)
def saw(f, n, phase=0.0):
    ph = (phase + f * np.arange(n) / SR) % 1.0
    return 2 * ph - 1

def pad_voice(notes, start, end, a=1.6, r=2.2, cut0=500, cut1=500, gain=0.06, width=0.5):
    n = int((end - start + r) * SR)
    out = np.zeros((n, 2))
    for k, nm in enumerate(notes):
        f0 = midi(m(nm))
        for d, pan in ((-0.09, -width), (0.0, 0.0), (0.085, width)):
            f = f0 * 2 ** (d / 12)
            s = saw(f, n, rng.random()) * 0.33
            out[:, 0] += s * (1 - pan) / 2; out[:, 1] += s * (1 + pan) / 2
    # time-varying low-pass in blocks
    blk = 2048
    cut = np.linspace(cut0, cut1, n // blk + 1)
    sos_state = [None, None]
    y = np.zeros_like(out)
    for b in range(0, n, blk):
        sos = signal.butter(2, min(cut[b // blk], SR * 0.45), fs=SR, output='sos')
        for ch in range(2):
            if sos_state[ch] is None: sos_state[ch] = signal.sosfilt_zi(sos) * 0
            y[b:b + blk, ch], sos_state[ch] = signal.sosfilt(sos, out[b:b + blk, ch], zi=sos_state[ch])
    e = env_adsr(n, a, r, 0)[:, None]
    add(y * e * gain / max(1, len(notes)) * 3, start)

def sine_pad(notes, start, end, a=2.0, r=2.5, gain=0.05):
    n = int((end - start + r) * SR)
    tt = np.arange(n) / SR
    s = np.zeros(n)
    for nm in notes:
        f = midi(m(nm))
        s += np.sin(2 * np.pi * f * tt + rng.random() * 6) * (1 + 0.003 * np.sin(2 * np.pi * 0.2 * tt))
    add(s * env_adsr(n, a, r, 0) * gain / len(notes) * 2, start, pan=0.0)

# chords (film time)
CH = [
    (8.1, CUE[2], ['C2', 'G2', 'C3', 'Eb3', 'G3', 'D4']),
    (CUE[2], CUE[3], ['Ab1', 'Eb2', 'Ab2', 'C3', 'Eb3', 'G3']),
    (CUE[3], CUE[1], ['F1', 'C2', 'F2', 'Ab2', 'C3', 'Eb3', 'G3']),
    (CUE[1], 27.0, ['Eb2', 'Bb2', 'Eb3', 'G3', 'Bb3', 'D4']),
    (27.0, 29.5, ['Ab1', 'Eb2', 'Ab2', 'C3', 'Eb3', 'Bb3']),
    (29.5, 32.0, ['Bb1', 'F2', 'Bb2', 'Eb3', 'F3', 'C4']),
    (32.0, 34.0, ['C2', 'G2', 'C3', 'Eb3', 'G3', 'D4']),
    (34.0, 36.0, ['Ab1', 'Eb2', 'Ab2', 'C3', 'Eb3', 'G3']),
    (36.0, 38.4, ['F1', 'C2', 'F2', 'Ab2', 'C3', 'F3', 'Ab3']),
    (38.4, 39.8, ['Bb1', 'F2', 'Bb2', 'Eb3', 'F3', 'Bb3']),
    (39.8, 41.0, ['Bb1', 'F2', 'Bb2', 'D3', 'F3', 'Bb3', 'D4']),
    (41.0, 45.0, ['C1', 'C2', 'G2', 'C3', 'E3', 'G3', 'C4', 'E4', 'D5']),
]
def intensity(tt):
    pts = [(8.6, 0.55), (12, 0.6), (CUE[2], 0.7), (CUE[1], 0.8), (27, 0.85), (32, 1.25), (32.8, 0.7),
           (34, 0.8), (36, 0.9), (39, 1.25), (41, 1.55), (43, 1.1), (45, 0.7)]
    xs, ys = zip(*pts); return float(np.interp(tt, xs, ys))
for (a, b, notes) in CH:
    k = intensity((a + b) / 2)
    cut0 = 650 + 900 * (k - 0.5); cut1 = 650 + 900 * (intensity(b) - 0.5)
    if a == 41.0: cut0, cut1 = 2600, 900
    pad_voice(notes, a, b + 0.35, a=1.2 if a > 8.7 else 0.9, r=2.4 if a < 41 else 3.2,
              cut0=cut0, cut1=cut1, gain=0.11 * k)
    sine_pad([n for n in notes if int(n[-1]) <= 3][:3], a, b + 0.35, a=1.0, r=2.0, gain=0.07 * k)

# --------------------------------------------------------------- bells at hub reveals (FM)
def bell(f, dur=4.0, idx=2.2):
    n = int(dur * SR); tt = np.arange(n) / SR
    mod = np.sin(2 * np.pi * f * 3.5 * tt) * idx * np.exp(-tt * 3)
    s = np.sin(2 * np.pi * f * tt + mod) * np.exp(-tt * 1.4)
    return s * np.minimum(1, tt / 0.004)
for tt_, nm, pan in ((CUE[0], 'G5', -0.2), (CUE[2], 'Eb5', 0.25), (CUE[3], 'C5', -0.3), (CUE[1], 'Bb5', 0.3)):
    add(bell(midi(m(nm))), tt_, 0.05, pan)
    add(bell(midi(m(nm)) * 2, 2.5, 1.0), tt_ + 0.02, 0.018, -pan)

# soft chimes when a hub passes the exchange on (the co-dependence ripples in the wide shot)
HUB_NOTE = {0: 'G5', 1: 'Bb5', 2: 'Eb5', 3: 'C5'}
for te, h in CUES['emits']:
    add(bell(midi(m(HUB_NOTE[h])), 2.5, 1.4), te, 0.022, [-0.35, 0.3, -0.15, 0.4][h])
# the light spreading to the other eleven hubs: a quiet rising sparkle, one note per hub
_SPARK = ['C5', 'Eb5', 'F5', 'G5', 'Bb5', 'C6', 'Eb6', 'F6', 'G6', 'Bb6', 'C7']
for i_, (ti, k) in enumerate(CUES.get('ignites', [])):
    add(bell(midi(m(_SPARK[i_ % len(_SPARK)])), 1.6, 1.0), ti, 0.013, -0.6 + 1.2 * (i_ % 2))
# a clearer bell as each hub is spotlit inside the forming AI mark
for ts, h in CUES.get('spots', []):
    add(bell(midi(m(HUB_NOTE[h])) * 0.5, 3.5, 1.6), ts, 0.040, [-0.35, 0.3, -0.15, 0.4][h])
# --------------------------------------------------------------- arpeggio (information pulses)
BEAT = 60 / 96
def pluck(f, dur=0.5):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.12 * np.sin(6 * np.pi * f * tt))
    return s * np.exp(-tt * 7) * np.minimum(1, tt / 0.003)
def chord_at(tt):
    for a, b, notes in CH:
        if a <= tt < b: return notes
    return CH[-1][2]
k = 0
tt_ = CUE[2]
while tt_ < 32.6:
    notes = [n for n in chord_at(tt_) if int(n[-1]) >= 3]
    nm = notes[[0, 2, 1, 3, 2, 4, 1, 3][k % 8] % len(notes)]
    f = midi(m(nm) + 12)
    g = 0.022 * (0.6 + 0.8 * min(1, max(0, (tt_ - CUE[2]) / (32.6 - CUE[2])))) * (1 - max(0, (tt_ - 31.6)) / 1.0)
    add(pluck(f), tt_, g, -0.45 if k % 2 else 0.45)
    k += 1
    step = BEAT / 2 if tt_ < 27 else BEAT / 4 if tt_ > 29.5 else BEAT / 3
    tt_ += step

# --------------------------------------------------------------- sub pulse from Manufacturing; builds in pullback
def thump(f0=55, dur=0.6):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = f0 * (1 + 0.9 * np.exp(-tt * 30))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-tt * 6)
tt_ = CUE[3]; k = 0
while tt_ < 32.0:
    g = 0.16 * (0.5 + 0.5 * min(1, max(0, (tt_ - 20.6) / 11)))
    add(thump(), tt_, g)
    tt_ += BEAT * (2 if tt_ < 27 else 1)

# --------------------------------------------------------------- risers / transitions / impacts
def noise_swell(dur, f0, f1, curve=2.0):
    n = int(dur * SR)
    x = rng.standard_normal((n, 2))
    blk = 2048; y = np.zeros_like(x); zi = [None, None]
    for b in range(0, n, blk):
        u = b / n
        fc = f0 * (f1 / f0) ** u
        sos = signal.butter(2, [max(30, fc * 0.6), min(SR * 0.45, fc * 1.6)], btype='band', fs=SR, output='sos')
        for ch in range(2):
            if zi[ch] is None: zi[ch] = signal.sosfilt_zi(sos) * 0
            y[b:b + blk, ch], zi[ch] = signal.sosfilt(sos, x[b:b + blk, ch], zi=zi[ch])
    e = (np.linspace(0, 1, n) ** curve)[:, None]
    return y * e
add(noise_swell(1.6, 300, 2600), 8.9, 0.05)                  # push into the hub
s = noise_swell(1.2, 2600, 400, 0.5)[::-1].copy(); add(s * np.linspace(1, 0, len(s))[:, None] ** 2, 10.5, 0.03)
add(noise_swell(5.0, 200, 5000, 2.6), 27.0, 0.07)            # pullback build
def boom(f0=42, dur=4.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = f0 * (1 + 1.5 * np.exp(-tt * 12))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.3) * np.minimum(1, tt / 0.01)
add(boom(44, 3.5), 32.0, 0.20)                                # revelation lands
add(bell(midi(m('C6')), 4.0, 1.4), 34.0, 0.03, 0.15)          # INTELLIGENCE AMPLIFIED
add(noise_swell(4.8, 250, 6000, 2.2), 36.2, 0.06)            # transformation crescendo
add(boom(36, 5.0), 41.0, 0.30)                                # resolution
for nm, pan in (('C5', -0.3), ('G5', 0.3), ('E6', 0.0)):
    add(bell(midi(m(nm)), 5.0, 1.2), 41.0, 0.03, pan)

# --------------------------------------------------------------- data sparkle (A1's high texture; info pulses)
def blip(f, dur=0.12):
    n = int(dur * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * f * tt) * np.exp(-tt * 40) * np.minimum(1, tt / 0.002)
tt_ = 9.0
while tt_ < 35.0:
    dens = 0.10 if tt_ < 27 else 0.06
    f = rng.uniform(3500, 9500)
    add(blip(f), tt_, 0.010 * rng.uniform(0.4, 1.0) * (1 - max(0, tt_ - 33) / 2), rng.uniform(-0.8, 0.8))
    tt_ += rng.exponential(dens)
air = noise_swell(36.0, 6000, 6000, 0.0)
air *= (np.clip((np.arange(len(air)) / SR) / 1.5, 0, 1) * np.clip((36.0 - np.arange(len(air)) / SR) / 3, 0, 1))[:, None]
add(air, 9.0, 0.010)

# --------------------------------------------------------------- reverb (synthetic hall)
ir_n = int(3.8 * SR)
ir_t = np.arange(ir_n) / SR
ir = rng.standard_normal((ir_n, 2)) * np.exp(-ir_t * 1.9)[:, None]
ir[:, 0] = signal.sosfilt(signal.butter(1, 5000, fs=SR, output='sos'), ir[:, 0])
ir[:, 1] = signal.sosfilt(signal.butter(1, 5000, fs=SR, output='sos'), ir[:, 1])
ir /= np.sqrt((ir ** 2).sum(0))
dry = np.stack([L, R], 1)
wet = np.stack([signal.fftconvolve(dry[:, c], ir[:, c])[:N] for c in range(2)], 1)
music = dry * 0.75 + wet * 0.55
# master: gentle tail fade, high-pass rumble, soft clip
music = signal.sosfilt(signal.butter(2, 28, btype='high', fs=SR, output='sos'), music, axis=0)
fade = np.ones(N); fe = int(1.6 * SR); fade[-fe:] = np.linspace(1, 0, fe) ** 1.5
music *= fade[:, None]
music[: int(8.1 * SR)] = 0

# --------------------------------------------------------------- A1 original audio (0 - 9.41 s), crossfaded
a1 = np.fromfile(A1_RAW, dtype=np.float32).reshape(-1, 2).astype(np.float64)
a1 = signal.resample_poly(a1, 3, 2, axis=0)          # 32k -> 48k
full = np.zeros((N, 2))
n1 = min(len(a1), N)
g = np.ones(n1); x0 = int(8.9 * SR)
g[x0:] = np.linspace(1, 0, n1 - x0) ** 1.2
full[:n1] += a1[:n1] * g[:, None]
# level-match the score to A1 (A1 ~ -19 dBFS RMS)
def rms_db(x): return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)
seg = music[int(12 * SR):int(18 * SR)]
target = rms_db(a1[int(3 * SR):int(8 * SR)])
music *= 10 ** ((target + 0.5 - rms_db(seg)) / 20)
full += music
peak = np.abs(full).max()
lim = 0.89
full = np.tanh(full / lim) * lim if peak > lim else full
print('A1 rms', round(target, 1), 'score 12-18s', round(rms_db(music[int(12*SR):int(18*SR)]), 1),
      'crescendo 39-41', round(rms_db(full[int(39*SR):int(41*SR)]), 1), 'peak', round(20*np.log10(np.abs(full).max()), 2))
import wave
def write(name, x):
    x = np.clip(x, -1, 1)
    with wave.open(name, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())
write(OUT + '_full.wav', full)
write(OUT + '_music.wav', music)
