# -*- coding: utf-8 -*-
"""《示例歌》v2 —— 按专业混音意见重做。
改进点：
 1) 人声加气声/咬字瞬态/力度起伏/双轨加厚，副歌明显推起
 2) 钢琴换成多泛音+锤击噪声+共鸣余韵的真实感建模
 3) 中频做减法：钢琴/弦乐/拨弦 300-1500Hz 各让 1-2dB
 4) 鼓组加强（kick/snare/clap/hat/crash/tom）+ 鼓总线压缩
 5) 段落动态：主歌收、副歌推、桥段抽空
 6) 副歌记忆点：二/三次副歌加和声、高音铺底、反旋律、加花
 7) 混响收敛(0.32→0.15)+预延迟
 8) 低频补垫底(75-120Hz)
 9) 尾声做真正的收束+淡出
"""
import numpy as np
from scipy.signal import lfilter, butter, sosfilt

SR = 44100
BPM = 76.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(20261129)

def m2f(m): return 440.0 * 2 ** ((m - 69) / 12.0)

# ---------------- bus ----------------
BUSES = ['piano','strings','pluck','bass','drums','vocal','sub','highpad','bell']

def new_bus(n): return {b: np.zeros(n) for b in BUSES}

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

# ---------------- EQ helpers ----------------
def band(x, low, high, order=2):
    sos = butter(order, [low/(SR/2), high/(SR/2)], btype='band', output='sos')
    return sosfilt(sos, x)

def midcut(x, low, high, gain_db):
    g = 1 - 10 ** (-abs(gain_db) / 20.0)
    return x - g * band(x, low, high)

def lowboost(x, fc, gain_db):
    sos = butter(2, fc/(SR/2), btype='low', output='sos')
    return x + (10**(gain_db/20)-1) * sosfilt(sos, x)

def highboost(x, fc, gain_db):
    sos = butter(2, fc/(SR/2), btype='high', output='sos')
    return x + (10**(gain_db/20)-1) * sosfilt(sos, x)

def compress(x, thresh_db=-18, ratio=2.5, smooth=0.002):
    thr = 10 ** (thresh_db/20.0)
    env = np.abs(x)
    a = np.exp(-1.0/(smooth*SR))
    env = lfilter([1-a],[1,-a], env)
    env = np.maximum(env, 1e-6)
    g = np.ones_like(env)
    over = env > thr
    g[over] = (env[over]/thr) ** (1 - 1.0/ratio)
    return x / np.maximum(g, 1e-6)

# ---------------- 乐器 ----------------
def piano(f0, dur, vel=0.5, layer=1):
    """多泛音+非谐性+锤击噪声+余韵。layer=2 时叠加微小失谐的双弦。"""
    length = int((min(dur, 3.5) + 1.1) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    B = 0.00038
    dets = (-0.0005, 0.0005) if layer == 2 else (0.0,)
    bright = 0.5 + 0.9 * vel
    for det in dets:
        for k in range(1, 13):
            fk = f0 * (1+det) * k * np.sqrt(1 + B*k*k)
            if fk > SR/2 - 1500: break
            amp = (vel / k**1.02) * (bright if k >= 4 else 1.0)
            tau = 1.0 / (0.55 + 0.30*k + 0.00055*f0)
            ph = rng.uniform(0, 6.283)
            out += amp * np.exp(-t/tau) * np.sin(2*np.pi*fk*t + ph)
    out /= len(dets)
    # 锤击噪声
    hn = int(0.010*SR)
    nz = rng.standard_normal(hn)
    nz = sosfilt(butter(2, 3500/(SR/2), btype='low', output='sos'), nz)
    nz *= np.exp(-np.arange(hn)/(0.0025*SR)) * vel * 0.22
    out[:hn] += nz
    atk = 1 - np.exp(-t/0.0018)
    rel = np.exp(-np.maximum(t-dur, 0) * 2.2)
    return out * atk * rel

def pluck(f0, dur, vel=0.35):
    length = int((min(dur, 1.8) + 0.5) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    for k in range(1, 9):
        fk = f0 * k * np.sqrt(1 + 0.0006*k*k)
        if fk > SR/2 - 1000: break
        amp = vel * (0.75/k**1.0) * np.exp(-t*(3.2 + k*0.9))
        out += amp * np.sin(2*np.pi*fk*t + rng.uniform(0,6.28))
    return out * (1 - np.exp(-t/0.0025))

def strings(freqs, dur, vel=0.18, bright=1.0):
    length = int((dur + 0.5) * SR)
    t = np.arange(length) / SR
    out = np.zeros(length)
    for f in freqs:
        for det in (-0.010, -0.004, 0.002, 0.008, 0.013):
            out += (2*((f*(1+det)*t) % 1.0) - 1)
    out /= (len(freqs) * 5)
    out = sosfilt(butter(2, min(2600*bright, SR/2-2000)/(SR/2), btype='low', output='sos'), out)
    out = band(out, 110, 9000)  # 去低频浑浊
    vib = 1 + 0.003*np.sin(2*np.pi*4.5*t)*np.clip(t/0.6,0,1)
    out *= vib
    atk = np.clip(t/0.6, 0, 1) ** 1.6
    rel = np.clip((dur+0.5 - t)/0.5, 0, 1)
    return out * vel * atk * rel

def bass(f0, dur, vel=0.5):
    length = int((dur + 0.3) * SR)
    t = np.arange(length) / SR
    out = (np.sin(2*np.pi*f0*t) + 0.32*np.sin(4*np.pi*f0*t) + 0.10*np.sin(6*np.pi*f0*t))
    atk = 1 - np.exp(-t/0.006)
    rel = np.exp(-np.maximum(t-dur,0)*6.0) * np.exp(-t*0.35)
    return np.tanh(out*1.0) * vel * atk * rel

def sub(f0, dur, vel=0.6):
    length = int((dur + 0.3) * SR)
    t = np.arange(length)/SR
    env = np.minimum(t/0.02,1) * np.exp(-np.maximum(t-dur,0)*4)
    return np.sin(2*np.pi*f0*t) * vel * env

# ---------------- 鼓 ----------------
def kick(vel=1.0):
    length = int(0.55*SR); t = np.arange(length)/SR
    f = 105*np.exp(-t*8) + 46
    ph = np.cumsum(2*np.pi*f/SR)
    body = np.sin(ph) * np.exp(-t*4.2)
    click = np.exp(-t*70) * np.sin(2*np.pi*1800*t) * 0.35
    return (body + click) * vel

def snare(vel=0.7):
    length = int(0.4*SR); t = np.arange(length)/SR
    n = rng.standard_normal(length)
    nn = sosfilt(butter(2,[180/(SR/2), 7000/(SR/2)], btype='band', output='sos'), n)
    out = nn*np.exp(-t*14)*0.9 + 0.4*np.sin(2*np.pi*190*t)*np.exp(-t*20)
    return out*vel

def clap(vel=0.5):
    length = int(0.3*SR); t = np.arange(length)/SR
    n = sosfilt(butter(2,[1000/(SR/2), 6000/(SR/2)], btype='band', output='sos'), rng.standard_normal(length))
    env = np.zeros(length)
    for d in (0.0,0.01,0.02):
        i=int(d*SR); env[i:] += np.exp(-np.arange(length-i)/(0.008*SR))
    return n*env*vel*0.7

def hat(vel=0.3, op=False):
    length = int((0.14 if not op else 0.4)*SR); t=np.arange(length)/SR
    n = sosfilt(butter(4, 7500/(SR/2), btype='high', output='sos'), rng.standard_normal(length))
    return n*np.exp(-t*(55 if not op else 10))*vel*0.55

def crash(vel=0.5):
    length = int(1.6*SR); t=np.arange(length)/SR
    n = sosfilt(butter(2, 4000/(SR/2), btype='high', output='sos'), rng.standard_normal(length))
    return n*np.exp(-t*2.2)*vel*0.5

def tom(f0, vel=0.6):
    length=int(0.4*SR); t=np.arange(length)/SR
    f = f0*np.exp(-t*4)+f0*0.6
    ph=np.cumsum(2*np.pi*f/SR)
    return np.sin(ph)*np.exp(-t*6)*vel

# ---------------- 人声(共振峰+气声+咬字) ----------------
FORMANTS = {
 'a':[(800,80,1.0),(1150,90,0.55),(2900,120,0.22)],
 'o':[(500,70,1.0),(850,80,0.5),(2500,120,0.15)],
 'u':[(320,60,1.0),(700,70,0.4),(2300,120,0.1)],
 'e':[(500,70,1.0),(1800,90,0.45),(2500,120,0.15)],
 'i':[(300,60,1.0),(2300,90,0.45),(3000,120,0.2)],
}

def sing(f0, dur, vowel='a', vel=0.5, detune=0.0, breath=0.16):
    length = int((dur + 0.10) * SR)
    t = np.arange(length)/SR
    f0 = f0*(1+detune)
    # 延迟颤音
    ramp = np.clip((t-0.10)/0.35, 0, 1)
    f = f0 * (1 + (0.010 + 0.008*vel) * np.sin(2*np.pi*(4.6+0.3*vel)*t) * ramp)
    f = f * (1 + 0.004*np.exp(-t/0.04))   # 起音微滑
    ph = np.cumsum(2*np.pi*f/SR)
    saw = 2*((ph/(2*np.pi)) % 1.0) - 1.0
    src = 0.82*saw + breath*rng.standard_normal(length)
    src = sosfilt(butter(2, 7000/(SR/2), btype='low', output='sos'), src)
    out = np.zeros(length)
    for fc,bw,g in FORMANTS[vowel]:
        r = np.exp(-np.pi*bw/SR); th = 2*np.pi*fc/SR
        out += g*(1-r)*lfilter([1-r],[1,-2*r*np.cos(th),r*r], src)
    # 咬字瞬态(辅音感)
    hn=int(0.012*SR)
    cons = rng.standard_normal(hn)*np.exp(-np.arange(hn)/(0.003*SR))*0.15
    out[:hn] += cons
    # 动态包络：起音/渐强/收音
    A=int(0.03*SR); out[:A]*=np.linspace(0,1,A)**0.7
    R=int(0.10*SR); out[-R:]*=np.linspace(1,0,R)**1.2
    pk = np.max(np.abs(out))+1e-9
    return out/pk*vel

# ---------------- 和声 ----------------
CH = {
 'G':(43,[55,59,62,67]),'D':(50,[54,57,62,66]),'Em':(40,[52,55,59,64]),
 'C':(48,[52,55,60,64]),'Bm':(47,[59,62,66,71]),'Am7':(45,[57,60,64,67]),
}
VERSE=['G','D','Em','C']; PRE=['C','D','Bm','Em']; CHORUS=['G','D','Em','C']
BRIDGE=['Em','C','G','D']; OUTRO=['C','D','G','G']

VERSE_MEL=[
 (0,0,67,.75),(0,.75,69,.75),(0,1.5,71,.5),(0,2,69,1),(0,3,67,1),
 (1,.5,66,.75),(1,1.25,69,.75),(1,2,66,1.5),(1,3.5,64,.5),
 (2,0,64,.75),(2,.75,67,.75),(2,1.5,69,1.5),(2,3,67,1),
 (3,0,64,1),(3,1,62,.75),(3,1.75,64,.75),(3,2.5,60,1.5),
 (4,0,67,.75),(4,.75,69,.75),(4,1.5,71,.5),(4,2,74,1),(4,3,71,1),
 (5,.5,71,.75),(5,1.25,69,.75),(5,2,66,1.5),(5,3.5,69,.5),
 (6,0,67,.75),(6,.75,69,.75),(6,1.5,71,1.5),(6,3,74,1),
 (7,0,69,1),(7,1,67,.75),(7,1.75,64,.75),(7,2.5,62,1.5),
]
PRE_MEL=[
 (0,0,64,.5),(0,.5,67,.5),(0,1,69,.75),(0,1.75,71,.25),(0,2,69,2),
 (1,0,69,.5),(1,.5,71,.5),(1,1,74,.75),(1,1.75,72,.25),(1,2,71,2),
 (2,0,71,.5),(2,.5,74,.5),(2,1,76,.75),(2,1.75,74,.25),(2,2,71,2),
 (3,0,74,1.5),(3,1.5,71,.5),(3,2,69,2),
]
CHORUS_MEL=[
 (0,0,74,.5),(0,.5,76,.5),(0,1,74,.5),(0,1.5,71,.5),(0,2,74,1),(0,3,71,.5),(0,3.5,69,.5),
 (1,0,69,1),(1,1,66,.5),(1,1.5,69,.5),(1,2,71,1),(1,3,74,1),
 (2,0,71,.5),(2,.5,74,.5),(2,1,71,.5),(2,1.5,67,.5),(2,2,71,1.5),(2,3.5,74,.5),
 (3,0,69,1),(3,1,67,1),(3,2,64,1),(3,3,67,1),
 (4,0,76,.5),(4,.5,74,.5),(4,1,71,.5),(4,1.5,74,.5),(4,2,76,1),(4,3,74,.5),(4,3.5,71,.5),
 (5,0,69,1),(5,1,74,1),(5,2,71,1),(5,3,69,1),
 (6,0,71,.5),(6,.5,74,.5),(6,1,76,1),(6,2,74,1),(6,3,71,1),
 (7,0,69,1),(7,1,71,1),(7,2,67,2),
]
BRIDGE_MEL=[
 (0,0,71,1),(0,1,74,1),(0,2,71,2),
 (1,0,72,1),(1,1,71,1),(1,2,69,2),
 (2,0,74,1),(2,1,76,1),(2,2,74,2),
 (3,0,78,2),(3,2,74,2),
]
MELS={'verse':VERSE_MEL,'verse2':VERSE_MEL,'pre':PRE_MEL,'pre2':PRE_MEL,
      'chorus':CHORUS_MEL,'chorus2':CHORUS_MEL,'chorus3':CHORUS_MEL,'bridge':BRIDGE_MEL}

SECTIONS=[
 ('intro',4,['G','D','Em','C']),
 ('verse',8,VERSE),('pre',4,PRE),('chorus',8,CHORUS),
 ('inter',2,['C','D']),
 ('verse2',8,VERSE),('pre2',4,PRE),('chorus2',8,CHORUS),
 ('bridge',4,BRIDGE),
 ('chorus3',8,CHORUS),
 ('outro',4,OUTRO),
]

GAIN={
 'intro': dict(piano=.9,strings=.5,pluck=.25,bass=0,drums=0,vocal=0,sub=0,highpad=0,bell=0),
 'verse': dict(piano=1.0,strings=.42,pluck=.30,bass=.95,drums=.34,vocal=1.0,sub=.32,highpad=0,bell=0),
 'pre':   dict(piano=1.05,strings=.62,pluck=.45,bass=1.05,drums=.60,vocal=1.18,sub=.42,highpad=0,bell=0),
 'chorus':dict(piano=1.1,strings=1.05,pluck=.80,bass=1.2,drums=1.15,vocal=1.5,sub=.55,highpad=.9,bell=.5),
 'inter': dict(piano=1.0,strings=.8,pluck=.55,bass=1.0,drums=0,vocal=0,sub=.42,highpad=.3,bell=.3),
 'bridge':dict(piano=1.05,strings=.85,pluck=.15,bass=.85,drums=.22,vocal=1.25,sub=.34,highpad=.2,bell=0),
 'outro': dict(piano=1.0,strings=.9,pluck=.35,bass=.55,drums=.2,vocal=1.1,sub=.28,highpad=.4,bell=.2),
}
def gname(name):
    for k in GAIN:
        if name.startswith(k): return k
    return 'verse'

# 全曲缓缓升调（半音）：由低慢慢变高，最后副歌再抬2个半音
TRANS = {'intro':-3,'verse':-3,'pre':-3,'chorus':-2,'inter':-2,
         'verse2':-1,'pre2':-1,'chorus2':0,'bridge':0,'chorus3':2,'outro':2}

def build(use_vocal=True):
    total_bars=sum(s[1] for s in SECTIONS)
    total_len=int((total_bars*BAR + 6.0)*SR)
    B=new_bus(total_len)
    bar_pos=0
    for name,nb,prog in SECTIONS:
        g=GAIN[gname(name)]
        full=name.startswith('chorus')
        is_verse=name.startswith('verse'); is_pre=name.startswith('pre')
        is_bridge=name.startswith('bridge'); is_intro=name=='intro'; is_outro=name=='outro'
        chorus_idx={'chorus':1,'chorus2':2,'chorus3':3}.get(name,0)
        for b in range(nb):
            t_bar=(bar_pos+b)*BAR
            chord=prog[b%len(prog)]; root,notes=CH[chord]
            off=TRANS.get(name,0); root=root+off; notes=[n+off for n in notes]
            freqs=[m2f(m) for m in notes]
            # 段落第一小节加镲
            if full and b==0:
                add(B['drums'], t_bar, crash(.55*g['drums']), 1.0)

            # 钢琴
            if full or is_bridge:
                for m in notes:
                    add(B['piano'], t_bar, piano(m2f(m), BAR*.98, .20, layer=2), g['piano'])
                for i,idx in enumerate([0,1,2,3,2,1,2,3]):
                    tt=t_bar+i*BEAT/2
                    add(B['pluck'], tt, pluck(m2f(notes[idx]+12), BEAT*.7, .16), g['pluck'])
                    add(B['piano'], tt, piano(m2f(notes[idx]+12), BEAT*.45, .13), g['piano']*.8)
            elif is_outro:
                for i,idx in enumerate([0,1,2,3,2,1,2,3,2]):
                    add(B['piano'], t_bar+i*BEAT/2, piano(m2f(notes[idx]+12), BEAT*.9, .24*(1-0.12*i)), g['piano'])
            elif is_intro:
                # 慢慢地开始：低音区轻奏 + 逐小节抬升，做"缓缓升调"的引子
                sw = 0.62 + 0.13*b   # 渐强
                for idx in [0,1,2,3]:
                    add(B['piano'], t_bar+idx*BEAT, piano(m2f(notes[idx]), BEAT*1.5, .13*sw), g['piano'])
                # 每小节一个往上爬的高音，制造升调感
                add(B['pluck'], t_bar+2*BEAT, pluck(m2f(notes[3]+12+b*2), BEAT*1.2, .11*sw), g['pluck'])
            else:
                for i,idx in enumerate([0,1,2,3,2,1,2,3]):
                    tt=t_bar+i*BEAT/2
                    add(B['piano'], tt, piano(m2f(notes[idx]+12), BEAT*.85, .26), g['piano'])

            # 弦乐铺底
            if not is_intro and not is_outro or is_outro:
                add(B['strings'], t_bar, strings(freqs, BAR*.95, .16), g['strings'])
            else:
                add(B['strings'], t_bar, strings(freqs, BAR*.95, .12), g['strings'])
            # 副歌2/3 高音铺底(八度)
            if full and chorus_idx>=2:
                add(B['highpad'], t_bar, strings([f*2 for f in freqs], BAR*.95, .12), g['highpad'])
            # 副歌反旋律(铃)
            if full and chorus_idx>=2:
                for i in (1,3):
                    add(B['bell'], t_bar+i*BEAT, pluck(m2f(notes[2]+24), BEAT*1.2, .12), g['bell'])

            # 贝斯 + 低音垫
            if g['bass']>0:
                add(B['bass'], t_bar, bass(m2f(root), BEAT*1.9, .48), g['bass'])
                if full:
                    add(B['bass'], t_bar+2*BEAT, bass(m2f(root), BEAT*1.9, .38), g['bass'])
            if g['sub']>0:
                add(B['sub'], t_bar, sub(m2f(root), BEAT*3.6, .5), g['sub'])

            # 鼓
            dg=g['drums']
            if dg>0:
                if full:
                    add(B['drums'], t_bar+0*BEAT, kick(1.0*dg), 1.0)
                    add(B['drums'], t_bar+2*BEAT, kick(.85*dg), 1.0)
                    add(B['drums'], t_bar+1*BEAT, snare(.75*dg), 1.0)
                    add(B['drums'], t_bar+3*BEAT, snare(.75*dg), 1.0)
                    add(B['drums'], t_bar+1*BEAT, clap(.55*dg), 1.0)
                    add(B['drums'], t_bar+3*BEAT, clap(.55*dg), 1.0)
                    for i in range(8):
                        add(B['drums'], t_bar+i*BEAT/2, hat((.22 if i%2 else .15)*dg, op=(i==6)), 1.0)
                    if b==nb-1:  # 段落尾加花
                        add(B['drums'], t_bar+3.5*BEAT, tom(m2f(45), .5*dg), 1.0)
                        add(B['drums'], t_bar+3.75*BEAT, tom(m2f(41), .55*dg), 1.0)
                elif is_pre or is_bridge:
                    add(B['drums'], t_bar+0*BEAT, kick(.8*dg), 1.0)
                    add(B['drums'], t_bar+2*BEAT, kick(.7*dg), 1.0)
                    add(B['drums'], t_bar+3*BEAT, snare(.42*dg), 1.0)
                    for i in range(0,8,2):
                        add(B['drums'], t_bar+i*BEAT/2, hat(.15*dg), 1.0)
                elif is_verse:
                    for i in (1,3):
                        add(B['drums'], t_bar+i*BEAT, hat(.13*dg), 1.0)
                    add(B['drums'], t_bar+2*BEAT, kick(.45*dg), 1.0)

            # 人声
            mel=MELS.get(name)
            if mel and use_vocal:
                for (mb,off,midi,db) in mel:
                    if mb!=b: continue
                    tt=t_bar+off*BEAT
                    f0=m2f(midi+off)
                    strong = abs(off-round(off))<1e-6 and db>=1.0
                    vel=min(1.0,(.82 if full else .68)*(1.12 if strong else 1.0))
                    vowel='a' if midi>=69 else 'o'
                    if midi<=64: vowel='o'
                    add(B['vocal'], tt, sing(f0, db*BEAT*.92, vowel, vel, 0.0, .16), g['vocal']*.62)
                    # 双轨加厚(微失谐)
                    add(B['vocal'], tt, sing(f0, db*BEAT*.92, vowel, vel*.6, 0.0016, .12), g['vocal']*.22)
                    # 副歌2/3 和声(三/五度)
                    if chorus_idx>=2 and db>=.9:
                        harm = 4 if midi<=73 else -3
                        add(B['vocal'], tt, sing(m2f(midi+harm+off), db*BEAT*.9, 'o', vel*.5, .001, .12), g['vocal']*.30)
        bar_pos+=nb

    # ---- 总线处理 ----
    B['piano']=midcut(B['piano'],300,1500,1.8)
    B['strings']=midcut(B['strings'],300,1500,1.5)
    B['pluck']=midcut(B['pluck'],300,1500,1.0)
    B['piano']=lowboost(B['piano'],160,-1.0)   # 给中低频让路，避免与贝斯打架
    B['drums']=compress(B['drums'], -16, 3.0)
    B['vocal']=compress(B['vocal'], -22, 3.5)
    B['vocal']=highboost(B['vocal'],6500,2.0)  # 气声/清晰度
    B['vocal']=midcut(B['vocal'],400,900,1.0)  # 去箱音

    # 混响(收敛)
    def reverb(x, mixamt=0.15, predelay=0.02):
        pd=int(predelay*SR)
        xd=np.concatenate([np.zeros(pd), x])[:len(x)]
        wet=np.zeros_like(x)
        for d,g in [(1557,.72),(1861,.70),(2137,.68),(2633,.66)]:
            wet+=lfilter([1.0], np.r_[1.0,np.zeros(d-1),-g], xd)
        wet/=4
        for d,g in [(347,.6),(257,.6)]:
            wet=lfilter(np.r_[-g,np.zeros(d-1),1.0], np.r_[1.0,np.zeros(d-1),-g], wet)
        return x*(1-mixamt)+wet*mixamt
    B['vocal']=reverb(B['vocal'],0.15,0.02)
    B['strings']=reverb(B['strings'],0.18,0.03)
    B['bell']=reverb(B['bell'],0.25,0.0)

    # ---- 立体声 ----
    def pg(pan):
        th=(pan+1)*np.pi/4; return np.cos(th), np.sin(th)
    def haas(x, ms):
        d=int(ms*SR/1000); return np.concatenate([np.zeros(d), x])[:len(x)]
    L=np.zeros(total_len); R=np.zeros(total_len)
    spec={'piano':(-0.18,0),'strings':(0.0,9),'pluck':(0.28,0),'bass':(0.0,0),
          'drums':(0.0,0),'vocal':(0.0,0),'sub':(0.0,0),'highpad':(0.22,6),'bell':(0.32,4)}
    for b in BUSES:
        pan,wd=spec[b]; gl,gr=pg(pan); x=B[b]
        if wd>0:
            R+=haas(x,wd)*gr; L+=x*gl
        else:
            L+=x*gl; R+=x*gr

    # ---- 母带 ----
    mix=np.column_stack([L,R])
    mix[:,0]=lowboost(mix[:,0],110,1.1); mix[:,1]=lowboost(mix[:,1],110,1.1)
    mix[:,0]=highboost(mix[:,0],9000,2.4); mix[:,1]=highboost(mix[:,1],9000,2.4)
    mix[:,0]=midcut(mix[:,0],300,1500,0.6); mix[:,1]=midcut(mix[:,1],300,1500,0.6)
    # 结束淡出(最后4.5s)
    fade=int(4.5*SR)
    mix[-fade:]*=np.linspace(1,0,fade)[:,None]**1.4
    pk=np.max(np.abs(mix))+1e-9
    mix=mix/pk*0.98
    mix=np.tanh(mix*1.1)/np.tanh(1.1)
    mix*=0.96
    return mix,B

if __name__=='__main__':
    import time,os,wave
    t0=time.time()
    mix,B=build()
    print('build',round(time.time()-t0,1),'s len',len(mix)/SR,'peak',float(np.max(np.abs(mix))),'nan',bool(np.isnan(mix).any()))
    out=r'D:\dsh\ncm_song\sumingjie2.wav'
    d=(np.clip(mix,-1,1)*32767).astype('<i2')
    with wave.open(out,'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.reshape(-1).tobytes())
    print('wrote',out,os.path.getsize(out)//1024,'KB')
