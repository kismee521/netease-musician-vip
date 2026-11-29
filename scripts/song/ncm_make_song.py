# -*- coding: utf-8 -*-
"""
原创纯音乐生成器 —— lofi/chill 风格器乐《夏夜的风》
只用 numpy 合成，输出 44.1kHz / 16bit / 立体声 WAV。
完全原创、无采样、无版权素材，可直接作为本人作品上传。
"""
import numpy as np, wave, os, math

SR = 44100
BPM = 84.0
BEAT = 60.0 / BPM          # 0.714s
BAR = 4 * BEAT             # 2.857s
BARS = 32
TOTAL = int(BARS * BAR * SR) + SR  # +1s tail
rng = np.random.default_rng(20260908)

def f(note):
    """音名 -> 频率，如 'A4' 'C#5' 'Bb3'"""
    names = {'C':0,'C#':1,'Db':1,'D':2,'D#':3,'Eb':3,'E':4,'F':5,'F#':6,'Gb':6,
             'G':7,'G#':8,'Ab':8,'A':9,'A#':10,'Bb':10,'B':11}
    i = 2 if len(note) > 2 and note[1] in '#b' else 1
    nm, octv = note[:i], int(note[i:])
    midi = 12 * (octv + 1) + names[nm]
    return 440.0 * 2 ** ((midi - 69) / 12.0)

def env_adsr(n, a, d, s, r, sr=SR):
    a = max(1,int(a*sr)); d = max(1,int(d*sr)); r = max(1,int(r*sr))
    sl = max(1, n - a - d - r)
    e = np.concatenate([
        np.linspace(0,1,a,endpoint=False),
        np.linspace(1,s,d,endpoint=False),
        np.full(sl, s),
        np.linspace(s,0,r)
    ])
    if len(e) < n: e = np.pad(e,(0,n-len(e)))
    return e[:n]

def tone(freq, dur, kind='sine', detune=0.0, vib=0.0, sr=SR):
    n = int(dur*sr); t = np.arange(n)/sr
    fr = freq*(1+detune)
    if vib:
        fr = fr*(1 + vib*np.sin(2*np.pi*5.2*t))
    ph = 2*np.pi*np.cumsum(np.full(n,fr))/sr
    if kind=='sine':   w = np.sin(ph)
    elif kind=='tri':  w = 2/np.pi*np.arcsin(np.sin(ph))
    elif kind=='saw':  w = 2*((ph/(2*np.pi))%1.0)-1
    elif kind=='rhodes':
        w = np.sin(ph) + 0.35*np.sin(2*ph) + 0.12*np.sin(3*ph)
    else: w = np.sin(ph)
    return w

def lowpass(x, cutoff, sr=SR):
    a = math.exp(-2*math.pi*cutoff/sr)
    y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):
        acc = (1-a)*x[i] + a*acc
        y[i] = acc
    return y

L = np.zeros(TOTAL); R = np.zeros(TOTAL)

def add(sig, start_s, gainL=1.0, gainR=1.0, pan=0.0):
    st = int(start_s*SR)
    en = min(st+len(sig), TOTAL)
    if en<=st: return
    seg = sig[:en-st]
    gl = gainL*math.sqrt(0.5*(1-pan)); gr = gainR*math.sqrt(0.5*(1+pan))
    L[st:en] += seg*gl; R[st:en] += seg*gr

# 和弦（每小节一个）
prog = [
    ('Am7', ['A3','C4','E4','G4'], 'A2'),
    ('Fmaj7',['F3','A3','C4','E4'], 'F2'),
    ('Cmaj7',['C3','E3','G3','B3'], 'C2'),
    ('G',    ['G3','B3','D4','F#4'],'G2'),
]

def bar_chord(b):
    return prog[b % 4]

# ---------- 1) 铺底 Pad（长音，柔和） ----------
for b in range(BARS):
    name, notes, root = bar_chord(b)
    start = b*BAR
    dur = BAR*0.98
    for k,nt in enumerate(notes):
        for det in (-0.0015, 0.0015):
            s = tone(f(nt), dur, 'tri', detune=det)*env_adsr(int(dur*SR),0.35,0.4,0.55,0.6)
            add(s, start, gainL=0.055, gainR=0.055, pan=(k%2*0.2-0.1))

# ---------- 2) 电钢 Rhodes 琶音（8分音符） ----------
for b in range(BARS):
    name, notes, root = bar_chord(b)
    pattern = [notes[0], notes[2], notes[1], notes[3]] if b%2==0 else [notes[3], notes[1], notes[2], notes[0]]
    steps = [0, 0.5*BEAT, 1*BEAT, 1.5*BEAT, 2*BEAT, 2.5*BEAT, 3*BEAT, 3.5*BEAT]
    seq = pattern + pattern[::-1]
    for si, st in enumerate(steps):
        nt = seq[si % len(seq)]
        dur = BEAT*0.55
        s = tone(f(nt)*2, dur, 'rhodes')*env_adsr(int(dur*SR),0.005,0.25,0.15,0.25)
        pan = -0.35 if si%2==0 else 0.35
        add(s, b*BAR+st, gainL=0.10, gainR=0.10, pan=pan)

# ---------- 3) 贝斯 ----------
for b in range(BARS):
    name, notes, root = bar_chord(b)
    for st in (0, 2*BEAT):
        dur = BEAT*0.95
        s = tone(f(root), dur, 'saw')*env_adsr(int(dur*SR),0.01,0.12,0.5,0.15)
        s = np.tanh(s*1.6)*0.6
        add(s, b*BAR+st, gainL=0.16, gainR=0.16, pan=0.0)

# ---------- 4) 主旋律（A小调五声，动机发展） ----------
scale = ['A4','C5','D5','E5','G5','A5']
phrases = [  # 每个元素是一个 4 小节乐句，内含 (beat_offset, note, dur_beats)
    [(0,'E5',1.0),(1,'D5',0.5),(1.5,'C5',0.5),(2,'A4',1.0),(3,'C5',1.0),
     (4,'D5',1.0),(5,'E5',1.5),(6.5,'G5',0.5),(7,'E5',1.0),
     (8,'C5',1.0),(9,'A4',0.5),(9.5,'C5',0.5),(10,'D5',2.0),
     (12,'E5',1.0),(13,'D5',1.0),(14,'C5',1.0),(15,'A4',1.0)],
    [(0,'A4',1.0),(1,'C5',1.0),(2,'E5',1.0),(3,'D5',1.0),
     (4,'C5',1.0),(5,'A4',1.0),(6,'G5',0.5),(6.5,'E5',0.5),(7,'D5',1.0),
     (8,'E5',1.5),(9.5,'D5',0.5),(10,'C5',1.0),(11,'A4',1.0),
     (12,'C5',0.5),(12.5,'D5',0.5),(13,'E5',1.0),(14,'D5',2.0)],
]
phrase_len_bars = 8
for b in range(BARS):
    # 前 4 小节留给前奏，之后循环乐句
    if b < 4: continue
    seg = phrases[((b - 4) // phrase_len_bars) % len(phrases)]
    off_base = ((b - 4) % phrase_len_bars) * BAR
    bar_in_phrase = ((b - 4) % phrase_len_bars)
    lo = bar_in_phrase * 4; hi = lo + 4
    for (off, nt, db) in seg:
        if not (lo <= off < hi):
            continue
        dur = db*BEAT*0.92
        start = b*BAR + (off - lo)*BEAT
        s = tone(f(nt), dur, 'sine', vib=0.004)*env_adsr(int(dur*SR),0.02,0.2,0.5,0.3)
        # 轻微回声
        add(s, start, gainL=0.14, gainR=0.14, pan=0.0)
        add(s*0.35, start+BEAT*0.75, gainL=0.10, gainR=0.10, pan=0.25)

# ---------- 5) 鼓 ----------
def kick():
    n=int(0.32*SR); t=np.arange(n)/SR
    fr=110*np.exp(-t*18)+45
    ph=2*np.pi*np.cumsum(fr)/SR
    return np.sin(ph)*np.exp(-t*9)
def snare():
    n=int(0.20*SR); t=np.arange(n)/SR
    nz=rng.standard_normal(n)
    nz=lowpass(nz,3000)
    return (nz*0.7+np.sin(2*np.pi*190*t)*0.3)*np.exp(-t*22)
def hat():
    n=int(0.06*SR); t=np.arange(n)/SR
    nz=rng.standard_normal(n)
    # 简易高通：原信号减去低通
    nz = nz - lowpass(nz, 6000)
    return nz*np.exp(-t*60)*0.5

for b in range(BARS):
    for beat in range(4):
        st = b*BAR+beat*BEAT
        if beat in (0,2): add(kick(), st, 0.9,0.9)
        if beat in (1,3): add(snare(), st, 0.30,0.30)
        # 8分 hihat
        add(hat(), st, 0.06,0.06, pan=0.4)
        add(hat(), st+BEAT*0.5, 0.045,0.045, pan=-0.4)

# ---------- 6) lofi 处理：轻微噪声底 + 软削波 + 淡入淡出 + 归一 ----------
noise = rng.standard_normal(TOTAL)*0.0012
L += noise; R += noise*0.9
L = np.tanh(L*1.05); R = np.tanh(R*1.05)
# 淡入 1.2s / 淡出 2.5s
fi=int(1.2*SR); fo=int(2.5*SR)
L[:fi]*=np.linspace(0,1,fi); R[:fi]*=np.linspace(0,1,fi)
L[-fo:]*=np.linspace(1,0,fo); R[-fo:]*=np.linspace(1,0,fo)
peak=max(np.abs(L).max(), np.abs(R).max())
g=0.89/peak
L*=g; R*=g
# 立体声交织
stereo=np.empty(TOTAL*2, dtype=np.int16)
stereo[0::2]=(np.clip(L,-1,1)*32767).astype(np.int16)
stereo[1::2]=(np.clip(R,-1,1)*32767).astype(np.int16)

outdir=r"D:\dsh\ncm_song"
os.makedirs(outdir, exist_ok=True)
out=os.path.join(outdir,"chengnan_xiaye.wav")
with wave.open(out,'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(stereo.tobytes())
dur=len(stereo)/2/SR
print("OK:", out)
print("时长: %.1f 秒, 采样 %d Hz, 立体声16bit, 大小 %.1f MB"%(dur,SR,os.path.getsize(out)/1048576))
