"""Original chill lo-fi beds for TikTok posts (no samples, no licence needed).

  python3 lofi.py OUT.wav --seconds 45 --style 1|2|3|4 [--bpm N] [--prog 1-3] [--transpose N] [--seed N]

Style 4 is the upbeat one (Jordan's pick, Dec 4). Give every video its own mix of --bpm (about 90-108),
--prog (which chord progression), --transpose (key) and --seed (groove and arpeggio details) so posts
don't all sound the same.

Electric-piano chords with tremolo, a soft sub bass, a laid-back kick/snare/hat groove with swing,
vinyl crackle and a warm low-pass. Each style is a different progression and tempo.
"""
import argparse, wave
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

SR = 48000
STYLES = {
    # (bpm, chords as MIDI notes [root, voicing...], seed)
    1: (78, [[50, 60, 64, 65, 69], [43, 59, 62, 65, 69], [48, 59, 64, 67, 71], [45, 60, 64, 67, 72]], 3),   # Dm9  G13  Cmaj9  Am9
    2: (72, [[41, 57, 60, 64, 67], [40, 55, 59, 62, 67], [38, 57, 60, 65, 69], [43, 57, 60, 62, 65]], 11),  # Fmaj9 Em7 Dm9 G9sus
    3: (84, [[45, 60, 64, 67, 71], [41, 57, 60, 64, 69], [48, 55, 60, 64, 71], [43, 59, 62, 65, 69]], 23),  # Am9 Fmaj7 Cmaj7 G13
    # 4: style 3's chords, upbeat: faster, 16th hats, busier kick, walking bass, a plucky arpeggio on top
    4: (98, [[45, 60, 64, 67, 71], [41, 57, 60, 64, 69], [48, 55, 60, 64, 71], [43, 59, 62, 65, 69]], 23),
}
UPBEAT = {4}


def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, fc, o=2): return sosfilt(butter(o, fc, 'low', fs=SR, output='sos'), x)
def hp(x, fc, o=2): return sosfilt(butter(o, fc, 'high', fs=SR, output='sos'), x)


def epiano(f, dur, vel):
    t = np.arange(int(dur * SR)) / SR
    mod = np.sin(2 * np.pi * f * 1.0 * t) * 0.9 * np.exp(-t * 2.5)          # soft FM bark
    v = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 0.9)
    v += 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 2.2)
    v *= np.minimum(1, t / 0.008) * np.minimum(1, (dur - t) / 0.25)
    return v * vel


def make(seconds, style, bpm=None, prog=None, transpose=0, seed=None):
    base_bpm, chords, base_seed = STYLES[style]
    if prog: chords = STYLES[prog][1]
    chords = [[n + transpose for n in ch] for ch in chords]
    bpm = bpm or base_bpm
    seed = base_seed if seed is None else seed
    rng = np.random.default_rng(seed)
    N = int(seconds * SR); t = np.arange(N) / SR
    beat = 60 / bpm; bar = beat * 4
    L = np.zeros(N); R = np.zeros(N)

    def add(sig, start, pan=0.5, gain=1.0):
        i0 = int(start * SR)
        if i0 >= N: return
        s = sig[:N - i0] * gain
        L[i0:i0 + len(s)] += s * (1 - pan); R[i0:i0 + len(s)] += s * pan

    nbars = int(np.ceil(seconds / bar))
    for b in range(nbars):
        ch = chords[b % len(chords)]
        t0 = b * bar
        # chords: hit on 1 (slightly strummed), a softer re-hit on the "and" of 3
        for hit, vel in ((0.0, 0.11), (beat * 2.5, 0.07)):
            for k, n in enumerate(ch[1:]):
                add(epiano(hz(n), bar - hit + 0.3, vel * (0.85 + 0.3 * rng.random())), t0 + hit + k * 0.012,
                    pan=0.3 + 0.1 * k)
        # bass: root on 1, fifth/octave pickup on the "and" of 4 (upbeat: an eighth-note line)
        bass = ((0, ch[0] - 12, beat * 2.6), (beat * 3.5, ch[0] - 12 + (7 if b % 2 else 12), beat * 0.45))
        if style in UPBEAT:
            line = [0, 0, 12, 0, 7, 0, 10, 12] if b % 2 else [0, 12, 0, 7, 0, 12, 7, 5]
            bass = tuple((k * beat / 2, ch[0] - 12 + line[k], beat * 0.42) for k in range(8))
        for when, note, ln in bass:
            tt = np.arange(int(ln * SR)) / SR
            v = np.sin(2 * np.pi * hz(note) * tt) * np.minimum(1, tt / 0.01) * np.minimum(1, (ln - tt) / 0.08) * 0.22
            add(v, t0 + when)
        # upbeat: plucky square-ish arpeggio in 16ths, chord tones up an octave
        if style in UPBEAT:
            pat = [1, 2, 3, 4, 3, 2, 4, 3]
            for k in range(16):
                if rng.random() < 0.15: continue
                n = ch[pat[k % 8]] + 12
                ln = 0.18; tt = np.arange(int(ln * SR)) / SR
                f = hz(n)
                v = np.tanh(3 * np.sin(2 * np.pi * f * tt)) * np.exp(-tt * 18) * 0.035
                add(lp(v, 4500), t0 + k * bar / 16, pan=0.25 + 0.5 * (k % 2))
        # drums: lazy boom-bap with swing
        sw = beat * 0.5 * 0.16
        hat_div = 16 if style in UPBEAT else 8
        for k in range(hat_div):
            when = t0 + k * bar / hat_div + (sw * (0.5 if style in UPBEAT else 1) if k % 2 else 0)
            # hats (closed, soft, random velocity)
            if rng.random() > 0.08:
                ln = 0.05; tt = np.arange(int(ln * SR)) / SR
                h = hp(rng.standard_normal(len(tt)), 7000) * np.exp(-tt * 70) * (0.025 + 0.02 * rng.random())
                add(h, when, pan=0.65)
        kicks = (0, beat * 0.75, beat * 2, beat * 2.5) if style in UPBEAT and b % 2 else \
                (0, beat * 1.5, beat * 2.5) if style in UPBEAT else (0, beat * 2.5 if b % 2 else beat * 2)
        for when in kicks:                                                       # kick
            ln = 0.35; tt = np.arange(int(ln * SR)) / SR
            f = 55 + 70 * np.exp(-tt * 30)
            add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9) * 0.35, t0 + when)
        for when in (beat, beat * 3):                                            # snare/rim, laid back
            ln = 0.25; tt = np.arange(int(ln * SR)) / SR
            sn = lp(hp(rng.standard_normal(len(tt)), 1200), 6000) * np.exp(-tt * 22) * (0.13 if style in UPBEAT else 0.09)
            sn += np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 30) * 0.05
            add(sn, t0 + when + 0.02, pan=0.45)

    # tape wobble on everything tonal is approximated by a slow tremolo
    trem = 1 + 0.06 * np.sin(2 * np.pi * 4.2 * t)
    L *= trem; R *= trem
    # vinyl crackle + hiss
    crack = np.zeros(N); idx = rng.integers(0, N, int(seconds * 9))
    crack[idx] = rng.standard_normal(len(idx)) * 0.12
    crack = hp(crack, 1500) + hp(rng.standard_normal(N), 4000) * 0.004
    L += crack; R += np.roll(crack, 300)
    # small room reverb
    irn = int(1.4 * SR); it = np.arange(irn) / SR
    irL = lp(rng.standard_normal(irn) * np.exp(-it * 3.5), 4000); irR = lp(rng.standard_normal(irn) * np.exp(-it * 3.5), 4000)
    irL /= np.sqrt((irL ** 2).sum()); irR /= np.sqrt((irR ** 2).sum())
    L = 0.8 * L + 0.35 * fftconvolve(L, irL)[:N]; R = 0.8 * R + 0.35 * fftconvolve(R, irR)[:N]
    # warm low-pass, fades, normalise
    L = lp(L, 7500); R = lp(R, 7500)
    fade = np.minimum(1, t / 1.0) * np.minimum(1, (seconds - t) / 1.5)
    L *= fade; R *= fade
    peak = max(np.abs(L).max(), np.abs(R).max())
    return np.stack([L, R], 1) * (0.7 / peak)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seconds", type=float, default=45); ap.add_argument("--style", type=int, default=4, choices=STYLES)
    ap.add_argument("--bpm", type=float); ap.add_argument("--prog", type=int, choices=[1, 2, 3])
    ap.add_argument("--transpose", type=int, default=0); ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    data = (make(a.seconds, a.style, a.bpm, a.prog, a.transpose, a.seed) * 32767).astype(np.int16)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
    print("wrote", a.out)


if __name__ == "__main__":
    main()
