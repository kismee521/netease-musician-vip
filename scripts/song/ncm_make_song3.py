# -*- coding: utf-8 -*-
"""生成原创歌曲《宿命結》——青春抒情流行，G大调 76BPM。
全部 numpy/scipy 合成，无任何外部采样，版权干净。
主旋律用共振峰人声合成(元音)演唱，另配钢琴/弦乐/贝斯/鼓。
"""
import numpy as np
from scipy.signal import lfilter, butter

SR = 44100
BPM = 76.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT

rng = np.random.default_rng(20261128)

def m2f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)

def add(buf, t0, wav, gain=1.0):
    i0 = int(round(t0 * SR))
    if i0 < 0:
        wav = wav[-i0:]; i0 = 0
    n = len(wav)
    if i0 + n > len(buf):
        n = len(buf) - i0
        if n <= 0: return
        wav = wav[:n]
    buf[i0:i0+n] += wav * gain

# ---------- 乐器 ----------
def piano(f0, dur, vel=0.5, bright=1.0):
    length = int((min(dur, 3.0) + 0.8) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    B = 0.0004
    for k in range(1, 9):
        fk = f0 * k * np.sqrt(1 + B * k * k)
        if fk > SR / 2 - 500:
            break
        amp = vel * (0.95 / k ** 1.25) * np.exp(-t * (1.1 + k * (0.55 + 0.4 / bright)))
        out += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28))
    atk = 1 - np.exp(-t / 0.004)
    rel = np.exp(-np.maximum(t - dur, 0) * 6.0)
    return out * atk * rel

def pluck(f0, dur, vel=0.4):
    length = int((min(dur, 2.0) + 0.4) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    for k in range(1, 7):
        fk = f0 * k * np.sqrt(1 + 0.0008 * k * k)
        if fk > SR / 2 - 500: break
        amp = vel * (0.8 / k ** 1.1) * np.exp(-t * (3.0 + k * 1.2))
        out += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28))
    atk = 1 - np.exp(-t / 0.003)
    return out * atk

def strings(freqs, dur, vel=0.18):
    length = int((dur + 0.4) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    for f in freqs:
        for det in (-0.007, -0.002, 0.003, 0.008):
            ph = (f * (1 + det) * t) % 1.0
            out += (2 * ph - 1)
    out /= (len(freqs) * 4)
    b, a = butter(2, 2000 / (SR / 2), btype='low')
    out = lfilter(b, a, out)
    atk = np.clip(t / 0.5, 0, 1) ** 2
    rel = np.clip((dur + 0.4 - t) / 0.4, 0, 1)
    return out * vel * atk * rel

def bass(f0, dur, vel=0.5):
    length = int((dur + 0.25) * SR)
    t = np.arange(length) / SR
    out = (np.sin(2*np.pi*f0*t) + 0.35*np.sin(4*np.pi*f0*t) + 0.12*np.sin(6*np.pi*f0*t))
    atk = 1 - np.exp(-t / 0.008)
    rel = np.exp(-np.maximum(t - dur, 0) * 8.0) * np.exp(-t * 0.6)
    return out * vel * atk * rel

def kick(vel=1.0):
    length = int(0.45 * SR); t = np.arange(length)/SR
    f = 90*np.exp(-t*7) + 44
    ph = np.cumsum(2*np.pi*f/SR)
    out = np.sin(ph) * np.exp(-t*5.5)
    out += 0.3*np.exp(-t*80)*np.sin(2*np.pi*1500*t)
    return out * vel * 0.9

def snare(vel=0.6):
    length = int(0.35*SR); t = np.arange(length)/SR
    n = rng.standard_normal(length)
    b,a = butter(2,[180/(SR/2), 6500/(SR/2)], btype='band')
    nn = lfilter(b,a,n)
    out = nn*np.exp(-t*16)*0.9 + 0.35*np.sin(2*np.pi*185*t)*np.exp(-t*22)
    return out*vel

def hat(vel=0.3, open_=False):
    length = int((0.12 if not open_ else 0.35)*SR); t = np.arange(length)/SR
    n = rng.standard_normal(length)
    b,a = butter(4, 7000/(SR/2), btype='high')
    nn = lfilter(b,a,n)
    return nn*np.exp(-t*(60 if not open_ else 12))*vel*0.6

# ---------- 共振峰人声(元音演唱) ----------
FORMANTS = {
    'a': [(800,80,1.0),(1150,90,0.55),(2900,120,0.22)],
    'o': [(500,70,1.0),(850,80,0.5),(2500,120,0.15)],
    'u': [(320,60,1.0),(700,70,0.4),(2300,120,0.1)],
    'e': [(500,70,1.0),(1800,90,0.45),(2500,120,0.15)],
    'i': [(300,60,1.0),(2300,90,0.45),(3000,120,0.2)],
}

def sing(f0, dur, vowel='a', vel=0.5, vib=5.2, breath=0.10):
    length = int((dur + 0.12) * SR)
    t = np.arange(length) / SR
    ramp = np.clip(t / 0.22, 0, 1)
    f = f0 * (1 + 0.014 * np.sin(2*np.pi*vib*t) * ramp)
    # 轻微滑音
    if length > 60:
        f = f * (1 + 0.006*np.exp(-t/0.05))
    phase = np.cumsum(2*np.pi*f/SR)
    src = 2 * ((phase/(2*np.pi)) % 1.0) - 1.0
    src = 0.85*src + breath*rng.standard_normal(length)
    # 轻微低通去掉齿音
    b,a = butter(2, 6500/(SR/2), btype='low')
    src = lfilter(b,a,src)
    out = np.zeros(length)
    for fc, bw, g in FORMANTS[vowel]:
        r = np.exp(-np.pi*bw/SR)
        th = 2*np.pi*fc/SR
        bq = [1-r]; aq = [1, -2*r*np.cos(th), r*r]
        y = lfilter(bq, aq, src)
        out += g * (1-r) * y
    A = int(0.045*SR); out[:A] *= np.linspace(0,1,A)
    R = int(0.11*SR); out[-R:] *= np.linspace(1,0,R)
    pk = np.max(np.abs(out)) + 1e-9
    return out / pk * vel

# ---------- 和声 ----------
CH = {
    'G':   (43, [55,59,62,67]),
    'D':   (50, [54,57,62,66]),
    'Em':  (40, [52,55,59,64]),
    'C':   (48, [52,55,60,64]),
    'Bm':  (47, [59,62,66,71]),
    'Am7': (45, [57,60,64,67]),
}
VERSE = ['G','D','Em','C']
PRE   = ['C','D','Bm','Em']
CHORUS= ['G','D','Em','C']
BRIDGE= ['Em','C','G','D']
OUTRO = ['C','D','G','G']

# 旋律: (bar, beat_offset, midi, dur_beats)
VERSE_MEL = [
 (0,0.0,67,1.0),(0,1.0,69,1.0),(0,2.0,71,1.0),(0,3.0,69,1.0),
 (1,0.5,66,1.0),(1,1.5,69,1.0),(1,2.5,66,1.5),
 (2,0.0,64,1.0),(2,1.0,67,1.0),(2,2.0,69,2.0),
 (3,0.5,67,1.0),(3,1.5,64,1.0),(3,2.5,62,1.5),
 (4,0.0,67,1.0),(4,1.0,69,1.0),(4,2.0,71,1.0),(4,3.0,74,1.0),
 (5,0.5,71,1.0),(5,1.5,69,1.0),(5,2.5,66,1.5),
 (6,0.0,67,1.0),(6,1.0,69,1.0),(6,2.0,71,2.0),
 (7,0.0,69,1.0),(7,1.0,67,1.0),(7,2.0,64,2.0),
]
PRE_MEL = [
 (0,0.0,64,1.0),(0,1.0,67,1.0),(0,2.0,69,2.0),
 (1,0.0,69,1.0),(1,1.0,71,1.0),(1,2.0,74,2.0),
 (2,0.0,71,1.0),(2,1.0,74,1.0),(2,2.0,76,2.0),
 (3,0.0,74,2.0),(3,2.0,71,2.0),
]
CHORUS_MEL = [
 (0,0.0,74,1.0),(0,1.0,71,0.5),(0,1.5,74,0.5),(0,2.0,76,1.0),(0,3.0,74,0.5),(0,3.5,71,0.5),
 (1,0.0,69,1.5),(1,1.5,66,0.5),(1,2.0,69,1.0),(1,3.0,71,1.0),
 (2,0.0,71,1.0),(2,1.0,74,1.0),(2,2.0,71,2.0),
 (3,0.0,69,1.0),(3,1.0,67,1.0),(3,2.0,64,2.0),
 (4,0.0,76,1.0),(4,1.0,74,0.5),(4,1.5,71,0.5),(4,2.0,74,1.0),(4,3.0,76,1.0),
 (5,0.0,78,1.5),(5,1.5,76,0.5),(5,2.0,74,1.0),(5,3.0,71,1.0),
 (6,0.0,74,1.0),(6,1.0,71,1.0),(6,2.0,69,2.0),
 (7,0.0,71,1.0),(7,1.0,69,1.0),(7,2.0,67,2.0),
]
BRIDGE_MEL = [
 (0,0.0,71,2.0),(0,2.0,74,2.0),
 (1,0.0,72,2.0),(1,2.0,71,2.0),
 (2,0.0,74,2.0),(2,2.0,76,2.0),
 (3,0.0,78,3.0),(3,3.0,74,1.0),
]
MELS = {'verse':VERSE_MEL,'verse2':VERSE_MEL,'pre':PRE_MEL,'pre2':PRE_MEL,
        'chorus':CHORUS_MEL,'chorus2':CHORUS_MEL,'chorus3':CHORUS_MEL,'bridge':BRIDGE_MEL}

SECTIONS = [
 ('intro',  4, ['G','D','Em','C']),
 ('verse',  8, VERSE),
 ('pre',    4, PRE),
 ('chorus', 8, CHORUS),
 ('inter',  2, ['C','D']),
 ('verse2', 8, VERSE),
 ('pre2',   4, PRE),
 ('chorus2',8, CHORUS),
 ('bridge', 4, BRIDGE),
 ('chorus3',8, CHORUS),
 ('outro',  4, OUTRO),
]

def build(use_vocal=True):
    total_bars = sum(s[1] for s in SECTIONS)
    total_len = int((total_bars * BAR + 3.0) * SR)
    mix = np.zeros(total_len)
    voc = np.zeros(total_len)

    bar_pos = 0
    for name, nb, prog in SECTIONS:
        for b in range(nb):
            t_bar = (bar_pos + b) * BAR
            chord = prog[b % len(prog)]
            root, notes = CH[chord]
            freqs = [m2f(m) for m in notes]

            full = name.startswith('chorus')
            is_verse = name.startswith('verse')
            is_pre = name.startswith('pre')
            is_bridge = name.startswith('bridge')
            is_intro = name == 'intro'
            is_outro = name == 'outro'

            # 钢琴琶音
            if not full:
                seq = [0,1,2,3,2,1,2,3]
                for i, idx in enumerate(seq):
                    tt = t_bar + i * BEAT/2
                    add(mix, tt, piano(m2f(notes[idx]+12), BEAT*0.9, 0.30), 1.0)
            if full or is_bridge:
                # 和弦柱式
                for m in notes:
                    add(mix, t_bar, piano(m2f(m), BAR*0.98, 0.20), 1.0)
                # 高音琶音
                seq = [0,1,2,3,2,1,2,3]
                for i, idx in enumerate(seq):
                    tt = t_bar + i*BEAT/2
                    add(mix, tt, pluck(m2f(notes[idx]+12), BEAT*0.7, 0.18), 1.0)
            if is_verse or is_pre:
                for i in range(0,4,2):
                    add(mix, t_bar + i*BEAT, piano(m2f(notes[1]+12), BEAT*1.5, 0.16), 1.0)

            # pad
            pvel = 0.10 if is_intro else (0.14 if full else 0.11)
            add(mix, t_bar, strings(freqs, BAR*0.95, pvel), 1.0)

            # 贝斯
            if not is_intro and not is_outro:
                add(mix, t_bar, bass(m2f(root), BEAT*1.9, 0.42), 1.0)
                if full:
                    add(mix, t_bar+2*BEAT, bass(m2f(root), BEAT*1.9, 0.34), 1.0)

            # 鼓
            if full:
                add(mix, t_bar+0*BEAT, kick(0.9), 1.0)
                add(mix, t_bar+2*BEAT, kick(0.8), 1.0)
                add(mix, t_bar+1*BEAT, snare(0.55), 1.0)
                add(mix, t_bar+3*BEAT, snare(0.55), 1.0)
                for i in range(8):
                    add(mix, t_bar+i*BEAT/2, hat(0.22 if i%2 else 0.16), 1.0)
            elif is_pre or is_bridge:
                add(mix, t_bar+0*BEAT, kick(0.7), 1.0)
                add(mix, t_bar+2*BEAT, kick(0.6), 1.0)
                add(mix, t_bar+3*BEAT, snare(0.3), 1.0)
                for i in range(0,8,2):
                    add(mix, t_bar+i*BEAT/2, hat(0.14), 1.0)
            elif is_verse:
                for i in (1,3):
                    add(mix, t_bar+i*BEAT, hat(0.12), 1.0)

            # 旋律(人声)
            mel = MELS.get(name)
            if mel:
                for (mb, off, midi, db) in mel:
                    if mb == b:
                        tt = t_bar + off*BEAT
                        f0 = m2f(midi)
                        vowel = 'a' if midi >= 69 else 'o'
                        vel = 0.55 if full else (0.45 if is_bridge else 0.40)
                        w = sing(f0, db*BEAT*0.94, vowel, vel)
                        add(voc, tt, w, 1.0)
                        # 伴唱和声(五度/三度) 仅在副歌2/3
                        if name in ('chorus2','chorus3') and db >= 1.0:
                            add(voc, tt, sing(m2f(midi+ (4 if midi<=72 else -3)), db*BEAT*0.9, 'o', 0.18), 1.0)

        bar_pos += nb

    # --- 混响(人声) Schroeder ---
    def reverb(x, decay=0.78, mixamt=0.30):
        wet = np.zeros_like(x)
        for d, g in [(1257,0.78),(1623,0.76),(1956,0.74),(2411,0.72)]:
            a = np.r_[1.0, np.zeros(d-1), -g]      # y[n] = x[n] + g*y[n-D]
            wet += lfilter([1.0], a, x)
        wet /= 4
        for d, g in [(556,0.6),(441,0.6)]:
            a = np.r_[1.0, np.zeros(d-1), -g]
            b = np.r_[-g, np.zeros(d-1), 1.0]
            wet = lfilter(b, a, wet)
        return x*(1-mixamt) + wet*mixamt

    voc_w = reverb(voc, mixamt=0.32)
    if use_vocal:
        mix = mix + voc_w * 1.0

    # 母带: 去直流, 软限幅
    mix -= np.mean(mix)
    # 简单峰值归一
    pk = np.max(np.abs(mix)) + 1e-9
    mix = mix / pk * 0.92
    # 软饱和
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.95
    return mix, voc

if __name__ == '__main__':
    import time, os, wave
    t0 = time.time()
    mix, voc = build()
    print('build secs', round(time.time()-t0,1), 'len', len(mix)/SR, 'peak', float(np.max(np.abs(mix))), 'nan', bool(np.isnan(mix).any()))
    out = r'D:\dsh\ncm_song\sumingjie.wav'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    data = (np.clip(mix, -1, 1) * 32767).astype('<i2')
    stereo = np.column_stack([data, data]).reshape(-1)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(stereo.tobytes())
    print('wrote', out, os.path.getsize(out)//1024, 'KB')
