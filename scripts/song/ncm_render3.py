# -*- coding: utf-8 -*-
import os, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SONG = r'D:\dsh\ncm_song\sumingjie.wav'
OUTDIR = r'D:\dsh\ncm_song'
FF = r"D:\py\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"

def read_wav(p):
    with wave.open(p,'rb') as w:
        n=w.getnframes(); ch=w.getnchannels(); sw=w.getsampwidth(); sr=w.getframerate()
        raw=w.readframes(n)
    a=np.frombuffer(raw,dtype='<i2').astype(np.float64)/32768.0
    if ch==2: a=a.reshape(-1,2).mean(1)
    return a,sr

# ---- MP3 ----
def make_mp3():
    import lameenc
    a,sr=read_wav(SONG)
    pcm=(np.clip(a,-1,1)*32767).astype('<i2')
    enc=lameenc.Encoder(); enc.set_bit_rate(320); enc.set_in_sample_rate(sr)
    enc.set_channels(2); enc.set_quality(2)
    st=np.column_stack([pcm,pcm]).reshape(-1)
    mp3=enc.encode(st.tobytes()); mp3+=enc.flush()
    out=os.path.join(OUTDIR,'sumingjie.mp3')
    open(out,'wb').write(bytes(mp3))
    print('mp3',out,os.path.getsize(out)//1024,'KB')

# ---- 字体 ----
def pick_font(bold=True):
    for f in (['msyhbd.ttc','msyh.ttc','simhei.ttf'] if bold else ['msyh.ttc','simsun.ttc']):
        p=os.path.join(r'C:\Windows\Fonts',f)
        if os.path.exists(p): return p
    return None

def vgrad(w,h,stops):
    # stops: list of (pos0-1,(r,g,b))
    ys=np.linspace(0,1,h)
    img=np.zeros((h,w,3),dtype=np.uint8)
    for i in range(len(stops)-1):
        p0,c0=stops[i]; p1,c1=stops[i+1]
        m=(ys>=p0)&(ys<=p1)
        if m.any():
            t=((ys[m]-p0)/(p1-p0+1e-9))[:,None]
            col=(np.array(c0)[None,:]*(1-t)+np.array(c1)[None,:]*t)
            img[m,:,:]=col[:,None,:].astype(np.uint8)
    return Image.fromarray(img)

def make_cover(size, vertical=False):
    W,H=size
    img=vgrad(W,H,[(0.0,(8,10,30)),(0.35,(22,18,55)),(0.6,(46,24,66)),(1.0,(6,7,16))]).convert('RGB')
    d=ImageDraw.Draw(img,'RGBA')
    # stars
    rng=np.random.default_rng(7)
    for _ in range(int(W*H/2600)):
        x=rng.integers(0,W); y=rng.integers(0,int(H*0.62))
        r=rng.choice([1,1,1,2]); al=rng.integers(60,190)
        d.ellipse([x,y,x+r,y+r],fill=(255,255,240,al))
    # moon glow
    mx,my=int(W*0.78),int(H*0.16); mr=int(W*0.055)
    gl=Image.new('RGBA',(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.ellipse([mx-mr*3,my-mr*3,mx+mr*3,my+mr*3],fill=(255,245,220,26))
    gd.ellipse([mx-mr*1.6,my-mr*1.6,mx+mr*1.6,my+mr*1.6],fill=(255,248,230,45))
    gl=gl.filter(ImageFilter.GaussianBlur(mr*0.7)); img=Image.alpha_composite(img.convert('RGBA'),gl); d=ImageDraw.Draw(img,'RGBA')
    d.ellipse([mx-mr,my-mr,mx+mr,my+mr],fill=(250,246,232,235))
    # horizon
    hz=int(H*0.80)
    d.rectangle([0,hz,W,H],fill=(10,12,22,255))
    # distant skyline
    for i in range(30):
        bx=rng.integers(0,W); bw=rng.integers(int(W*0.02),int(W*0.06)); bh=rng.integers(int(H*0.02),int(H*0.07))
        d.rectangle([bx,hz-bh,bx+bw,hz],fill=(14,16,30,255))
        for _ in range(rng.integers(2,6)):
            wx=rng.integers(bx+3,bx+bw-3); wy=rng.integers(hz-bh+4,hz-6)
            d.rectangle([wx,wy,wx+2,wy+3],fill=(255,220,150,120))
    # two silhouettes
    cx,cy=W//2,hz
    fig_h=int(H*0.17)
    def figure(fx,scale,color=(4,5,11,255)):
        hh=int(fig_h*scale); hw=int(hh*0.30)
        # body (trapezoid)
        d.polygon([(fx-hw,cy),(fx+hw,cy),(fx+int(hw*0.68),cy-hh+int(hh*0.30)),(fx-int(hw*0.68),cy-hh+int(hh*0.30))],fill=color)
        # head
        hr=int(hw*0.60)
        d.ellipse([fx-hr,cy-hh-hr,fx+hr,cy-hh+hr],fill=color)
        return fx, hh
    gap=int(W*0.115)
    lx=figure(cx-gap,1.0); rx=figure(cx+gap,0.95)
    # red thread of fate between the two hands
    tl=Image.new('RGBA',(W,H),(0,0,0,0)); td=ImageDraw.Draw(tl)
    hy=cy-int(fig_h*0.62)
    p0=(cx-gap+int(W*0.022),hy); p1=(cx+gap-int(W*0.022),hy)
    mid=((p0[0]+p1[0])//2, hy+int(H*0.045))
    pts=[]
    for t in np.linspace(0,1,60):
        x=(1-t)**2*p0[0]+2*(1-t)*t*mid[0]+t*t*p1[0]
        y=(1-t)**2*p0[1]+2*(1-t)*t*mid[1]+t*t*p1[1]
        pts.append((x,y))
    td.line(pts,fill=(255,60,90,90),width=8)
    tl=tl.filter(ImageFilter.GaussianBlur(6)); img=Image.alpha_composite(img,tl); d=ImageDraw.Draw(img,'RGBA')
    d.line(pts,fill=(255,90,120,235),width=3)
    # text
    fT=pick_font(True); fS=pick_font(False)
    ty=int(H*(0.30 if vertical else 0.24))
    tsize=int(W*(0.175 if not vertical else 0.115))
    try:
        ftitle=ImageFont.truetype(fT,tsize); fsub=ImageFont.truetype(fS,int(tsize*0.30))
        ftag=ImageFont.truetype(fS,int(tsize*0.20))
    except Exception:
        ftitle=fsub=ftag=ImageFont.load_default()
    title='示例歌'
    bb=d.textbbox((0,0),title,font=ftitle); tw=bb[2]-bb[0]
    tx=(W-tw)//2 - bb[0]
    # glow behind title
    tl2=Image.new('RGBA',(W,H),(0,0,0,0)); ImageDraw.Draw(tl2).text((tx,ty),title,font=ftitle,fill=(255,180,200,120))
    tl2=tl2.filter(ImageFilter.GaussianBlur(14)); img=Image.alpha_composite(img,tl2); d=ImageDraw.Draw(img,'RGBA')
    d.text((tx,ty),title,font=ftitle,fill=(248,240,232,255))
    sub='示例艺人'
    try:
        sb=d.textbbox((0,0),sub,font=fsub); sw=sb[2]-sb[0]
        d.text(((W-sw)//2,ty+int(tsize*1.18)),sub,font=fsub,fill=(220,205,225,235))
    except Exception: pass
    try:
        tag='原创单曲 · 青春抒情'
        gb=d.textbbox((0,0),tag,font=ftag); gw=gb[2]-gb[0]
        d.text(((W-gw)//2, H-int(tsize*0.9)),tag,font=ftag,fill=(200,190,210,190))
    except Exception: pass
    return img.convert('RGB')

def make_video(cover_path, start=120.0, dur=30.0):
    out=os.path.join(OUTDIR,'sumingjie_30s.mp4')
    vf=("scale=1188:2112,zoompan=z='min(zoom+0.0008,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        "d=900:s=1080x1920:fps=30,format=yuv420p")
    cmd=[FF,'-y','-loop','1','-framerate','30','-i',cover_path,
         '-ss',str(start),'-t',str(dur),'-i',SONG,
         '-filter_complex',f'[0:v]{vf}[v]','-map','[v]','-map','1:a',
         '-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p',
         '-c:a','aac','-b:a','192k','-shortest','-t',str(dur),out]
    r=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='ignore')
    print('video rc',r.returncode, os.path.exists(out), (os.path.getsize(out)//1024 if os.path.exists(out) else 0),'KB')
    if r.returncode!=0: print(r.stderr[-800:])

if __name__=='__main__':
    make_mp3()
    c1=make_cover((1000,1000),False); p1=os.path.join(OUTDIR,'cover_sumingjie.png'); c1.save(p1); print('cover',p1)
    c2=make_cover((1080,1920),True); p2=os.path.join(OUTDIR,'cover_sumingjie_vertical.png'); c2.save(p2); print('coverv',p2)
    make_video(p2)
