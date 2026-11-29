# -*- coding: utf-8 -*-
"""《夏夜的风》v2 渲染：mp3 + 封面(方/竖) + 30s 竖版视频"""
import os, math, subprocess, struct
import numpy as np

SONG_DIR = r"D:\dsh\ncm_song"
WAV = os.path.join(SONG_DIR, "xiaye_v2.wav")
MP3 = os.path.join(SONG_DIR, "xiaye_v2.mp3")

# ---------- 读 wav ----------
def read_wav(path):
    with open(path, 'rb') as f:
        riff = f.read(12)
        # 简单解析第一个 fmt 与 data
        fmt = None; data = None
        while True:
            hdr = f.read(8)
            if len(hdr) < 8: break
            cid, size = hdr[:4], struct.unpack('<I', hdr[4:])[0]
            if cid == b'fmt ':
                fmt = f.read(size)
            elif cid == b'data':
                data = f.read(size)
            else:
                f.seek(size, 1)
    ch, sr = struct.unpack('<HI', fmt[2:8])
    bits = struct.unpack('<H', fmt[14:16])[0]
    arr = np.frombuffer(data, dtype=np.int16).astype(np.float32)/32768.0
    arr = arr.reshape(-1, ch)
    return arr, sr

audio, sr = read_wav(WAV)
print("wav:", audio.shape, sr)

# ---------- mp3 ----------
try:
    import lameenc
    mono_or = audio
    pcm = np.clip(mono_or, -1, 1)
    # 归一到峰值 0.9
    pk = float(np.max(np.abs(pcm))) + 1e-9
    pcm = pcm / pk * 0.9
    pcm16 = (pcm * 32767).astype(np.int16)
    enc = lameenc.Encoder()
    enc.set_bit_rate(320); enc.set_in_sample_rate(sr)
    enc.set_channels(2); enc.set_quality(2)
    mp3data = enc.encode(pcm16.tobytes())
    mp3data += enc.flush()
    open(MP3, 'wb').write(mp3data)
    print("MP3 WROTE", MP3, "%.1f MB" % (os.path.getsize(MP3)/1e6))
except Exception as e:
    print("MP3 FAIL", repr(e))

# ---------- 封面 ----------
from PIL import Image, ImageDraw, ImageFont

def get_font(sz):
    for p in [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
              r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\arialbd.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, sz)
            except: pass
    return ImageFont.load_default()

def night_bg(W, H):
    img = Image.new("RGB", (W, H))
    px = img.load()
    top = (12, 16, 38); mid = (32, 30, 66); bot = (66, 48, 78)
    for y in range(H):
        t = y / (H-1)
        if t < 0.5:
            k = t/0.5; c = tuple(int(top[i]+(mid[i]-top[i])*k) for i in range(3))
        else:
            k = (t-0.5)/0.5; c = tuple(int(mid[i]+(bot[i]-mid[i])*k) for i in range(3))
        for x in range(W):
            px[x, y] = c
    d = ImageDraw.Draw(img)
    # 星星
    rng = np.random.default_rng(11)
    for _ in range(int(W*H/9000)):
        x = rng.integers(0, W); y = rng.integers(0, int(H*0.55))
        r = rng.integers(1, 3); a = int(rng.integers(90, 230))
        d.ellipse([x, y, x+r, y+r], fill=(a, a, min(255, a+25)))
    # 月亮
    mx, my, mr = int(W*0.74), int(H*0.2), int(W*0.085)
    for rr in range(mr, 0, -1):
        k = rr/mr
        col = (int(230-40*k), int(228-45*k), int(205-40*k))
        d.ellipse([mx-rr, my-rr, mx+rr, my+rr], fill=col)
    # 城市剪影
    base = int(H*0.86)
    rng2 = np.random.default_rng(5)
    x = 0
    while x < W:
        bw = int(rng2.integers(int(W*0.04), int(W*0.11)))
        bh = int(rng2.integers(int(H*0.06), int(H*0.19)))
        d.rectangle([x, base-bh, x+bw, base], fill=(18, 16, 30))
        # 窗户
        for wy in range(base-bh+8, base-8, 16):
            for wx in range(x+6, x+bw-6, 14):
                if rng2.random() < 0.5:
                    d.rectangle([wx, wy, wx+5, wy+7], fill=(250, 214, 130))
        x += bw + int(rng2.integers(2, 8))
    d.rectangle([0, base, W, H], fill=(10, 10, 20))
    return img

def make_cover(W, H, path, title_size, sub_size):
    img = night_bg(W, H)
    d = ImageDraw.Draw(img)
    ft = get_font(title_size); fs = get_font(sub_size)
    title = "夏夜的风"
    sub = "城南拾光  ·  纯音乐"
    # 标题
    tw = d.textlength(title, font=ft)
    ty = int(H*0.60)
    d.text(((W-tw)/2, ty), title, font=ft, fill=(245, 242, 235))
    sw = d.textlength(sub, font=fs)
    d.text(((W-sw)/2, ty+int(title_size*1.25)), sub, font=fs, fill=(210, 205, 195))
    # 装饰细线
    d.line([(W*0.30, ty+int(title_size*2.1)), (W*0.70, ty+int(title_size*2.1))],
           fill=(150, 145, 160), width=max(2, W//500))
    img.save(path, quality=95)
    print("COVER", path)

make_cover(1000, 1000, os.path.join(SONG_DIR, "cover_v2.png"), 130, 44)
make_cover(1080, 1920, os.path.join(SONG_DIR, "cover_v2_vertical.png"), 150, 48)

# ---------- 30s 竖版视频 ----------
def find_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None

ff = find_ffmpeg()
print("ffmpeg:", ff)
if ff:
    vert = os.path.join(SONG_DIR, "cover_v2_vertical.png")
    mp4 = os.path.join(SONG_DIR, "xiaye_v2_30s.mp4")
    # 用 zoompan 做缓慢推近，配前 30s 音频淡入淡出
    vf = ("scale=1400:-1,zoompan=z='min(zoom+0.0006,1.18)':d=1:x='iw/2-(iw/zoom/2)':"
          "y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p")
    af = "afade=t=in:st=0:d=1.2,afade=t=out:st=28:d=2.0"
    cmd = [ff, "-y", "-loop", "1", "-i", vert, "-t", "30",
           "-i", WAV, "-map", "0:v", "-map", "1:a",
           "-vf", vf, "-af", af, "-t", "30",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-pix_fmt", "yuv420p", mp4]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0 and os.path.exists(mp4):
        print("MP4 WROTE", mp4, "%.1f MB" % (os.path.getsize(mp4)/1e6))
    else:
        print("MP4 FAIL", r.returncode, r.stderr[-500:])
else:
    print("no ffmpeg")
