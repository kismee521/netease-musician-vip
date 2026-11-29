# -*- coding: utf-8 -*-
"""
《夏夜的风》v2 —— 更"高级"的一版：D 小调 neo-soul / chillhop 器乐
多声部编曲（Rhodes 电钢 + 弦乐铺底 + 贝斯 + 主旋律 + 琶音铃 + 鼓组），
带摇摆律动、混响、延迟/立体声、软饱和与母线压缩，结构 intro-verse-chorus-bridge-outro。
纯 numpy 合成，无任何采样，版权干净。
输出: D:\\dsh\\ncm_song\\xiaye_v2.wav
"""
import numpy as np, wave, os, math

sr = 44100
bpm = 84.0
spb = 60.0 / bpm          # 秒/拍
bar = 4 * spb             # 秒/小节
rng = np.random.default_rng(20261128)

def m2f(m): return 440.0 * (2.0 ** ((m - 69) / 12.0))

def env(n, a, d, s, r):
    a = max(int(a*sr), 1); d = max(int(d*sr), 1); r = max(int(r*sr), 1)
    if a + d + r > n:
        tot = a + d + r
        a = max(int(a*n/tot), 1); d = max(int(d*n/tot), 1); r = max(n-a-d, 1)
    sus = n - a - d - r
    parts = [np.linspace(0, 1, a, endpoint=False)]
    if d > 0: parts.append(np.linspace(1, s, d, endpoint=False))
    if sus > 0: parts.append(np.full(sus, s))
    if r > 0: parts.append(np.linspace(s, 0, r))
    e = np.concatenate(parts)
    if len(e) < n: e = np.pad(e, (0, n-len(e)))
    return e[:n]

def rhodes(f, dur, vel):
    n = int(dur*sr); t = np.arange(n)/sr
    idx = 1.0*np.exp(-2.6*t)
    mod = np.sin(2*np.pi*f*2.0*t)*idx
    sig = np.sin(2*np.pi*f*t + mod)
    sig += 0.22*np.sin(2*np.pi*2*f*t + 0.3)*np.exp(-3*t)
    sig += 0.10*np.sin(2*np.pi*3*f*t)*np.exp(-5*t)
    e = env(n, 0.004, 0.55, 0.26, 0.7)
    return sig * e * vel

def pad(f, dur, vel):
    n = int(dur*sr); t = np.arange(n)/sr
    sig = np.zeros(n)
    for h in range(1, 7):
        sig += np.sin(2*np.pi*f*h*t + h*0.5)/h
    sig += 0.6*np.sin(2*np.pi*f*1.004*t + 0.7)
    sig += 0.6*np.sin(2*np.pi*f*0.996*t + 1.1)
    e = env(n, 0.7, 0.5, 0.75, 1.3)
    return sig * e * vel * 0.28

def bass(f, dur, vel):
    n = int(dur*sr); t = np.arange(n)/sr
    sig = np.sin(2*np.pi*f*t) + 0.30*np.sin(2*np.pi*2*f*t) + 0.10*np.sin(2*np.pi*3*f*t)
    e = env(n, 0.008, 0.18, 0.72, 0.16)
    return sig * e * vel

def lead(f, dur, vel):
    n = int(dur*sr); t = np.arange(n)/sr
    vib = 0.006*np.sin(2*np.pi*5.4*t)*np.minimum(t/0.35, 1.0)
    fmod = f*(1.0 + vib)
    phase = 2*np.pi*np.cumsum(fmod)/sr
    sig = np.sin(phase) + 0.16*np.sin(2*phase) + 0.06*np.sin(3*phase)
    e = env(n, 0.05, 0.35, 0.68, 0.45)
    return sig * e * vel

def bell(f, dur, vel):
    n = int(dur*sr); t = np.arange(n)/sr
    sig = np.sin(2*np.pi*f*t)*np.exp(-3*t)
    sig += 0.5*np.sin(2*np.pi*2.01*f*t)*np.exp(-4*t)
    sig += 0.25*np.sin(2*np.pi*3.0*f*t)*np.exp(-6*t)
    e = env(n, 0.002, 0.4, 0.2, 0.5)
    return sig * e * vel

def kick(vel):
    n = int(0.36*sr); t = np.arange(n)/sr
    f = 120*np.exp(-18*t) + 45
    ph = 2*np.pi*np.cumsum(f)/sr
    return np.sin(ph)*np.exp(-9*t)*vel

def snare(vel, brush=False):
    n = int((0.28 if brush else 0.22)*sr); t = np.arange(n)/sr
    noise = rng.standard_normal(n)
    hp = np.diff(np.concatenate([[0.0], noise]))
    sig = hp*np.exp(-(16 if brush else 24)*t)
    tone = np.sin(2*np.pi*185*t)*np.exp(-26*t)*0.5
    return (sig*0.8 + tone)*vel

def hat(vel, openn=False):
    n = int((0.16 if openn else 0.05)*sr); t = np.arange(n)/sr
    noise = rng.standard_normal(n)
    hp = np.diff(np.concatenate([[0.0], noise]))
    sig = hp*np.exp(-((7.0 if openn else 42.0))*t)
    return sig*vel*0.5

# ---- 和弦定义 (bass_midi, [voicing midi]) ----
CH = {
    'Dm9':   (38, [50, 53, 57, 60, 64]),
    'Bbmaj7':(46, [58, 62, 65, 69]),
    'Gm7':   (43, [55, 58, 62, 65]),
    'A7b9':  (45, [57, 61, 64, 67, 70]),
    'Gm9':   (43, [55, 58, 62, 65, 69]),
    'C13':   (36, [48, 52, 55, 58, 62, 69]),
    'Fmaj9': (41, [53, 57, 60, 64, 67]),
    'Am7':   (45, [57, 60, 64, 67]),
}

PROG = {
    'intro':  ['Dm9', 'Bbmaj7', 'Gm7', 'A7b9'],
    'verse':  ['Dm9', 'Bbmaj7', 'Gm7', 'A7b9'],
    'chorus': ['Gm9', 'C13', 'Fmaj9', 'Bbmaj7'],
    'bridge': ['Bbmaj7', 'C13', 'Am7', 'Dm9'],
    'outro':  ['Gm9', 'C13', 'Fmaj9', 'Dm9'],
}

SECTIONS = [('intro', 4), ('verse', 8), ('chorus', 8), ('verse', 8),
            ('chorus', 8), ('bridge', 4), ('chorus', 8), ('outro', 4)]

bar_chords = []
bar_sec = []
for name, nb in SECTIONS:
    p = PROG[name]
    for i in range(nb):
        bar_chords.append(p[i % len(p)])
        bar_sec.append((name, i))

total_bars = len(bar_chords)
N = int((total_bars*bar + 4.5)*sr)

trk = {k: np.zeros(N) for k in ['rhodes','pad','bass','lead','arp','kick','snare','hat','bell']}

def add(name, sig, start_sec, gain=1.0):
    i = int(start_sec*sr)
    if i < 0: i = 0
    if i >= N: return
    j = min(N, i+len(sig))
    trk[name][i:j] += sig[:j-i]*gain

# ---- 主循环：铺和声与节奏 ----
for bi, cname in enumerate(bar_chords):
    sec, idx = bar_sec[bi]
    bass_m, notes = CH[cname]
    b0 = bi*4  # 起始拍
    t0 = b0*spb

    # 贝斯
    if sec != 'intro':
        add('bass', bass(m2f(bass_m), spb*1.7, 0.52), t0)
        add('bass', bass(m2f(bass_m), spb*1.1, 0.36), t0 + 2.5*spb)
        if sec in ('chorus',):
            add('bass', bass(m2f(bass_m+7), spb*0.8, 0.26), t0 + 3.5*spb)

    # Rhodes 电钢和弦（带轻微滚奏）
    rv = 0.52 if sec == 'chorus' else 0.42
    for k, nm in enumerate(notes):
        add('rhodes', rhodes(m2f(nm), spb*1.9, rv), t0 + 0.012*k)
        if sec != 'intro':
            add('rhodes', rhodes(m2f(nm), spb*1.2, rv*0.78), t0 + (2.5+0.012*k)*spb)

    # 弦乐铺底
    if sec in ('intro', 'chorus', 'bridge', 'outro'):
        for nm in notes[:4]:
            add('pad', pad(m2f(nm+12), bar*1.02, 0.20), t0)
        if sec == 'intro':
            add('pad', pad(m2f(bass_m+36), bar*1.02, 0.14), t0)

    # 琶音铃（chorus）
    if sec == 'chorus':
        seq = notes + [notes[0]+12]
        for e in range(8):
            nm = seq[e % len(seq)]
            add('arp', bell(m2f(nm+12), 0.5, 0.16), t0 + e*0.5*spb)

    # 鼓组
    if sec in ('verse', 'chorus', 'bridge', 'outro'):
        kv = {'verse':0.5, 'chorus':0.62, 'bridge':0.4, 'outro':0.34}[sec]
        # kick
        add('kick', kick(kv), t0)
        if sec == 'chorus':
            add('kick', kick(kv*0.9), t0 + 1.75*spb)
        add('kick', kick(kv*0.85), t0 + 2.5*spb)
        # snare / brush
        if sec != 'bridge':
            sv = {'verse':0.22, 'chorus':0.32, 'outro':0.16}[sec]
            add('snare', snare(sv, brush=(sec=='verse')), t0 + 1*spb)
            add('snare', snare(sv, brush=(sec=='verse')), t0 + 3*spb)
        # hats (摇摆)
        hv = {'verse':0.10, 'chorus':0.14, 'bridge':0.08, 'outro':0.07}[sec]
        for e in [0, 0.66, 1, 1.66, 2, 2.66, 3, 3.66]:
            v = hv if (e % 1 != 0) else hv*0.8
            add('hat', hat(v), t0 + e*spb)
        if sec == 'chorus':
            add('hat', hat(0.12, openn=True), t0 + 3.5*spb)

# ---- 主旋律 ----
CHORUS_MEL = [
    (0,1.5,69),(1.5,0.5,72),(2,2,74),
    (4,1.5,72),(5.5,0.5,69),(6,2,67),
    (8,1.5,65),(9.5,0.5,69),(10,2,72),
    (12,1.5,74),(13.5,0.5,72),(14,2,69),
    (16,1,67),(17,1,69),(18,2,72),
    (20,1.5,74),(21.5,0.5,76),(22,2,74),
    (24,1.5,72),(25.5,0.5,69),(26,2,65),
    (28,1,69),(29,1,72),(30,2,74),(31,0.9,69),
]
VERSE_MEL = [(0,3,62),(4,3,65),(8,4,69),(16,3,67),(20,3,65),(24,4,62),(30,2,60)]
BRIDGE_MEL = [(0,4,70),(4,4,69),(8,4,65),(12,3.5,62)]
INTRO_MEL = [(2,1,74),(6,1,72),(10,2,69)]

def place_mel(bar_start, events, vel, name='lead'):
    for (b, d, m) in events:
        add(name, lead(m2f(m), d*spb*0.96, vel), (bar_start*4 + b)*spb)

# 逐段放置旋律
sec_bar_start = {}
bcount = 0
for name, nb in SECTIONS:
    sec_bar_start.setdefault(name, [])
    sec_bar_start[name].append((bcount, nb))
    bcount += nb

for (bs, nb) in sec_bar_start.get('intro', []):
    place_mel(bs, INTRO_MEL, 0.30, 'bell')
for (bs, nb) in sec_bar_start.get('chorus', []):
    place_mel(bs, CHORUS_MEL, 0.5)
for (bs, nb) in sec_bar_start.get('verse', []):
    place_mel(bs, VERSE_MEL, 0.34, 'bell')
for (bs, nb) in sec_bar_start.get('bridge', []):
    place_mel(bs, BRIDGE_MEL, 0.30)
# outro 用 chorus 前 4 小节弱化收尾
for (bs, nb) in sec_bar_start.get('outro', []):
    place_mel(bs, CHORUS_MEL[:16], 0.30, 'bell')

# ---- 混响（Schroeder，块处理） ----
def comb(x, D, g):
    D = int(D); y = np.zeros_like(x)
    for i in range(0, len(x), D):
        n = min(D, len(x)-i)
        blk = x[i:i+n].copy()
        if i-D >= 0:
            blk += g*y[i-D:i-D+n]
        y[i:i+n] = blk
    return y

def allpass(x, D, g):
    D = int(D); y = np.zeros_like(x)
    for i in range(0, len(x), D):
        n = min(D, len(x)-i)
        xb = x[i:i+n]
        xp = x[i-D:i-D+n] if i-D >= 0 else np.zeros(n)
        yp = y[i-D:i-D+n] if i-D >= 0 else np.zeros(n)
        y[i:i+n] = -g*xb + xp + g*yp
    return y

def reverb(x):
    combs = [comb(x, d, g) for d, g in [(1557,0.80),(1617,0.79),(1491,0.81),
                                        (1422,0.82),(1277,0.83),(1356,0.84)]]
    y = sum(combs)/len(combs)
    y = allpass(y, 225, 0.7)
    y = allpass(y, 556, 0.7)
    return y

send = (0.30*trk['rhodes'] + 0.55*trk['lead'] + 0.30*trk['pad']
        + 0.25*trk['arp'] + 0.30*trk['bell'])
wet = reverb(send)

def pan(mono, p):
    l = mono * math.sqrt((1-p)/2.0 + 0.001)
    r = mono * math.sqrt((1+p)/2.0 + 0.001)
    return l, r

# 各声部声像
L = np.zeros(N); R = np.zeros(N)
def mix(mono, p, gain):
    l, r = pan(mono, p)
    return l*gain, r*gain

layers = [
    (trk['rhodes'], -0.15, 0.85),
    (trk['pad'],     0.0,  0.55),
    (trk['bass'],    0.0,  0.95),
    (trk['lead'],    0.10, 0.85),
    (trk['arp'],    -0.35, 0.55),
    (trk['bell'],    0.30, 0.60),
    (trk['kick'],    0.0,  1.0),
    (trk['snare'],   0.05, 0.8),
    (trk['hat'],     0.20, 0.55),
    (wet,            0.0,  0.55),
]
for mono, p, g in layers:
    l, r = mix(mono, p, g)
    L += l; R += r

# ---- 母线：软饱和 + 简单压缩 + 归一化 ----
def soft_clip(x, drive=1.15):
    return np.tanh(x*drive)/np.tanh(drive)

def compress(x, thresh=0.7, ratio=3.5):
    a = np.abs(x)
    over = a > thresh
    y = x.copy()
    y[over] = np.sign(x[over])*(thresh + (a[over]-thresh)/ratio)
    return y

L = compress(soft_clip(L, 1.0), 0.82, 2.4); R = compress(soft_clip(R, 1.0), 0.82, 2.4)
# 先按 RMS 归一到 ~0.15，保留动态，再保证不削顶
rms0 = math.sqrt((float(np.mean(L**2)) + float(np.mean(R**2)))/2) + 1e-9
g = 0.15/rms0
L *= g; R *= g
peak = max(np.max(np.abs(L)), np.max(np.abs(R))) + 1e-9
if peak > 0.95:
    L = L/peak*0.95; R = R/peak*0.95
# 温和淡入淡出
fade_in = int(0.8*sr); fade_out = int(4.0*sr)
env_f = np.ones(N)
env_f[:fade_in] = np.linspace(0,1,fade_in)
env_f[-fade_out:] = np.linspace(1,0,fade_out)**1.5
L *= env_f; R *= env_f

rms = math.sqrt((float(np.mean(L**2)) + float(np.mean(R**2)))/2)
print("duration %.1fs  peak %.3f  rms %.3f" % (N/sr, max(np.max(np.abs(L)),np.max(np.abs(R))), rms))
print("NaN?", bool(np.isnan(L).any() or np.isnan(R).any()))

# ---- 写 WAV (16bit stereo) ----
out = r"D:\dsh\ncm_song\xiaye_v2.wav"
os.makedirs(os.path.dirname(out), exist_ok=True)
data = np.empty(N*2, dtype=np.int16)
data[0::2] = np.clip(L*32767, -32768, 32767).astype(np.int16)
data[1::2] = np.clip(R*32767, -32768, 32767).astype(np.int16)
with wave.open(out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(data.tobytes())
print("WROTE", out, "%.1f MB" % (os.path.getsize(out)/1e6))
