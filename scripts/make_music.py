"""Compose the page's signature instrumental bed (original, royalty-free).
D minor, 96 BPM, progression Dm - Bb - F - C. Output: assets/music/zubda-theme.wav (~64 s)."""
import numpy as np, wave, sys
SR = 44100; BPM = 96; BEAT = 60 / BPM; BAR = 4 * BEAT
BARS = 26
N = int(SR * BAR * BARS) + SR
rng = np.random.default_rng(7)
out = np.zeros((N, 2))

def hz(m): return 440 * 2 ** ((m - 69) / 12)

def tone(m, dur, harm, att=0.01, rel=0.3, decay=None, detune=0.0):
    n = int(SR * (dur + rel)); t = np.arange(n) / SR
    f = hz(m)
    s = sum(a * np.sin(2 * np.pi * f * (k + 1) * (1 + detune) * t + rng.uniform(0, 6.28)) for k, a in enumerate(harm))
    env = np.minimum(1, t / att)
    if decay: env *= np.exp(-t / decay)
    env *= np.clip((dur + rel - t) / rel, 0, 1)
    return s * env

def add(x, start, gain=1.0, pan=0.0):
    i = int(start * SR); x = x[: N - i]
    out[i:i + len(x), 0] += x * gain * (1 - pan) / 2 * 2 ** 0.5
    out[i:i + len(x), 1] += x * gain * (1 + pan) / 2 * 2 ** 0.5

# chords as MIDI (root, voicing)
prog = [(38, [62, 65, 69, 72]), (34, [62, 65, 70, 74]), (41, [60, 65, 69, 72]), (36, [60, 64, 67, 72])]
pad_h = [1, .5, .3, .18, .1, .06]
pluck_h = [1, .6, .35, .2, .12, .08, .05]
bass_h = [1, .35, .12]
for b in range(BARS):
    root, ch = prog[b % 4]; t0 = b * BAR
    sec = 0 if b < 2 else (1 if b < 4 else 2)   # intro build
    # warm pad (two slightly detuned layers, panned)
    for m in ch:
        add(tone(m, BAR, pad_h, att=0.6, rel=0.8), t0, 0.028, -0.4)
        add(tone(m, BAR, pad_h, att=0.6, rel=0.8, detune=0.004), t0, 0.028, 0.4)
    # bass
    if sec >= 1:
        for k in range(4):
            add(tone(root, BEAT * 0.9, bass_h, att=0.005, rel=0.08, decay=0.5), t0 + k * BEAT, 0.20)
    # pluck arpeggio in 8ths
    if sec >= 1:
        pat = [0, 2, 1, 3, 2, 1, 3, 2]
        for k in range(8):
            m = ch[pat[k]] + 12
            add(tone(m, 0.2, pluck_h, att=0.003, rel=0.25, decay=0.18), t0 + k * BEAT / 2, 0.06, 0.25 if k % 2 else -0.25)
    # drums
    if sec >= 2:
        for k in range(4):
            tt = np.arange(int(0.25 * SR)) / SR
            if k in (0, 2):  # soft kick
                f = 50 + 70 * np.exp(-tt / 0.03)
                add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.12), t0 + k * BEAT, 0.45)
            else:            # brushed clap/snare
                nz = rng.standard_normal(len(tt)); nz = np.convolve(nz, [1, -1], 'same')
                add(nz * np.exp(-tt / 0.05), t0 + k * BEAT, 0.035)
        for k in range(8):   # hats
            tt = np.arange(int(0.06 * SR)) / SR
            nz = np.diff(rng.standard_normal(len(tt) + 1))
            add(nz * np.exp(-tt / 0.012), t0 + k * BEAT / 2, 0.018 if k % 2 else 0.01, 0.3)

# gentle sidechain pump on everything
t = np.arange(N) / SR
pump = 1 - 0.18 * np.exp(-((t % BEAT) / 0.12))
out *= pump[:, None]
# simple stereo echo (dotted 8th) for space
d = int(SR * BEAT * 0.75)
echo = np.zeros_like(out); echo[d:] = out[:-d] * 0.22
out += echo[:, ::-1]
out /= np.max(np.abs(out)) / 0.89
out = np.int16(out * 32767)
path = sys.argv[1] if len(sys.argv) > 1 else 'assets/music/zubda-theme.wav'
with wave.open(path, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print(path, N / SR, 's')
