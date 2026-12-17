"""Synthesise an original 10 s news-style track and mux it into reel_10s.mp4.

All sound is generated here with numpy (no samples, no third-party audio),
so there is no copyright claim on it. Hits are timed to the reel's animation.
Usage: python3 add_music.py            (reel 1: reel_10s.mp4 -> reel_10s_music.mp4)
       python3 add_music.py reel2|reel3|reel4  (reel 2-4: reelN_10s.mp4 -> reelN_10s_music.mp4)
"""
import subprocess, sys, wave
import numpy as np

# Sync points per reel (seconds): drum drop, big hits, slide-in whooshes, shimmers
CUES = {
    "reel1": dict(src="reel_10s.mp4", out="reel_10s_music.mp4", wav="music.wav", drop=1.5,
                  impacts=(1.5, 4.7), whooshes=(0.85, 2.35, 3.15, 3.95), shimmers=(5.6, 8.2)),
    "reel2": dict(src="reel2_10s.mp4", out="reel2_10s_music.mp4", wav="music2.wav", drop=1.0,
                  impacts=(0.8, 4.8), whooshes=(0.15, 1.55, 1.85, 2.55, 3.25, 3.95, 5.45),
                  shimmers=(6.5, 8.4)),
    "reel3": dict(src="reel3_10s.mp4", out="reel3_10s_music.mp4", wav="music3.wav", drop=2.0,
                  impacts=(1.9, 5.2), whooshes=(0.85, 1.25, 2.45, 3.05, 3.65, 4.25),
                  shimmers=(6.4, 8.3)),
    "reel4": dict(src="reel4_10s.mp4", out="reel4_10s_music.mp4", wav="music4.wav", drop=1.5,
                  impacts=(1.2, 4.4), whooshes=(0.25, 1.85, 2.45, 3.55, 5.15),
                  shimmers=(6.4, 8.3)),
}
C = CUES[sys.argv[1] if len(sys.argv) > 1 else "reel1"]

SR, DUR, BPM = 44100, 10.0, 120
BEAT = 60 / BPM                          # 0.5 s
n = int(SR * DUR)
L = np.zeros(n); R = np.zeros(n)
rng = np.random.default_rng(7)

def add(sig, t, gain=1.0, pan=0.0):
    i = int(t * SR); j = min(n, i + len(sig))
    if i >= n: return
    s = sig[: j - i] * gain
    L[i:j] += s * (1 - pan) ** 0.5 if pan > 0 else s
    R[i:j] += s * (1 + pan) ** 0.5 if pan < 0 else s

def env(length, a=0.005, d=0.3):
    t = np.arange(int(length * SR)) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)

def hz(midi): return 440 * 2 ** ((midi - 69) / 12)

def saw(f, length, detune=(0, 0.12, -0.12)):
    t = np.arange(int(length * SR)) / SR
    return sum(2 * ((t * f * 2 ** (c / 12)) % 1) - 1 for c in detune) / len(detune)

def lowpass(x, k):                       # simple one-pole smoothing
    y = np.empty_like(x); acc = 0.0
    a = k
    for i, v in enumerate(x):
        acc += a * (v - acc); y[i] = acc
    return y

# --- drum voices -----------------------------------------------------------
def kick():
    t = np.arange(int(0.35 * SR)) / SR
    f = 50 + 110 * np.exp(-t / 0.04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)

def snare():
    t = np.arange(int(0.25 * SR)) / SR
    noise = rng.uniform(-1, 1, len(t)) * np.exp(-t / 0.07)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05)
    return 0.7 * noise + 0.4 * tone

def hat():
    t = np.arange(int(0.06 * SR)) / SR
    x = rng.uniform(-1, 1, len(t)); x = x - lowpass(x, 0.3)   # high-passed noise
    return x * np.exp(-t / 0.015)

def impact():                             # cinematic boom + noise crash
    t = np.arange(int(1.6 * SR)) / SR
    boom = np.sin(2 * np.pi * np.cumsum(35 + 80 * np.exp(-t / 0.08)) / SR) * np.exp(-t / 0.5)
    crash = rng.uniform(-1, 1, len(t)); crash = (crash - lowpass(crash, 0.2)) * np.exp(-t / 0.35)
    return 1.0 * boom + 0.35 * crash

def whoosh(length=0.45):
    t = np.arange(int(length * SR)) / SR
    x = rng.uniform(-1, 1, len(t))
    shape = np.sin(np.pi * t / length) ** 2
    return lowpass(x, 0.08) * shape * 3

def riser(length):
    t = np.arange(int(length * SR)) / SR
    x = rng.uniform(-1, 1, len(t)); x = x - lowpass(x, 0.05)
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / length) ** 2) / SR)
    return (0.5 * x + 0.3 * tone) * (t / length) ** 2

# --- harmony: Am  F  C  G  Am (one bar = 2 s) --------------------------------
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62), (57, 60, 64)]
BASS = [45, 41, 48, 43, 45]

for bar, (ch, b) in enumerate(zip(CHORDS, BASS)):
    t0 = bar * 4 * BEAT
    # pad (whole bar, soft attack)
    pad = sum(saw(hz(m), 2.0) for m in ch) / 3
    pad = lowpass(pad, 0.06) * np.minimum(np.arange(len(pad)) / (0.25 * SR), 1)
    add(pad, t0, 0.16 if bar == 0 else 0.12)
    if t0 + 2.0 <= C['drop']: continue
    # driving 8th-note bass + plucked arp from the drop onward
    for k in range(8):
        tb = t0 + k * BEAT / 2
        if tb < C['drop']: continue
        bs = np.sin(2 * np.pi * hz(b) * np.arange(int(0.24 * SR)) / SR)
        add(np.tanh(2.5 * bs) * env(0.24, 0.003, 0.12), tb, 0.30)
        note = ch[k % 3] + 12
        add(lowpass(saw(hz(note), 0.2, (0,)), 0.25) * env(0.2, 0.002, 0.07),
            tb, 0.12, pan=0.35 if k % 2 else -0.35)

# --- drums (from the headline drop at 1.5 s) --------------------------------
k_, s_, h_ = kick(), snare(), hat()
for i in range(int(DUR / (BEAT / 2))):
    t = i * BEAT / 2
    if t < C['drop'] or t > 9.4: continue
    if i % 2 == 0: add(k_, t, 0.9)                       # four-on-the-floor
    if i % 4 == 2: add(s_, t, 0.45)                      # backbeat
    add(h_, t + (0 if i % 2 == 0 else 0), 0.18 if i % 2 else 0.09, pan=0.2)

# --- sound design synced to the animation -----------------------------------
add(riser(max(0.6, C['impacts'][0] - 0.1)), 0.1, 0.35)                               # build to the drop
for t in C['impacts']:                                     # headline pop, CTA pop
    add(impact(), t, 0.75)
for j, t in enumerate(C['whooshes']):                       # slide-ins
    add(whoosh(), t, 0.35, pan=-0.3 if j % 2 == 0 else 0.3)
for t in C['shimmers']:                                     # light sweeps: shimmer
    tt = np.arange(int(0.8 * SR)) / SR
    shimmer = sum(np.sin(2 * np.pi * hz(m) * tt) for m in (81, 84, 88)) / 3
    add(shimmer * np.sin(np.pi * tt / 0.8) ** 2, t, 0.10)
add(impact(), 9.5, 0.4)                                  # final hit under the fade

# --- master: fades, soft clip, normalise ------------------------------------
mix = np.stack([L, R], 1)
t = np.arange(n) / SR
mix *= np.clip(t / 0.05, 0, 1)[:, None] * np.clip((DUR - t) / 0.5, 0, 1)[:, None]
mix = np.tanh(1.2 * mix)
mix /= np.abs(mix).max() / 0.89                         # ~ -1 dBFS peak

with wave.open(C["wav"], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", C["src"], "-i", C["wav"],
                "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-shortest",
                "-aspect", "9:16", "-movflags", "+faststart", C["out"]], check=True)
print("done")
