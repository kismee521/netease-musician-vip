#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
ncm_play_boost.py — 网易云音乐 播放量上报脚本（weapi /weapi/weblog/cloudmusic action=play）
用途：音乐人月度任务（每月 650 次播放续期黑胶 VIP）自动跑量；给自己的作品 id 刷播放计数。
零第三方依赖：内置纯 Python AES-128-CBC + weapi 加密（RSA 部分用内置 pow 大数）。

用法：
  1) 浏览器登录 music.163.com → F12 → Application → Cookies → https://music.163.com
     复制 MUSIC_U 的值（整串），填进 ncm_config.json 的 cookie 字段：
        "cookie": "MUSIC_U=0100xxxxxxxxxxxxxxxx; __csrf=0dxxxxxxxx"
     （__csrf 可选，有就一起带上；只有 MUSIC_U 也能跑）
  2) 把自己作品/歌曲 id 填进 song_ids（歌曲页 URL 里的 id=xxxxx）。
  3) python ncm_play_boost.py            # 按配置跑一轮
     python ncm_play_boost.py --check    # 只验证 cookie 是否有效（打印昵称）
  4) 计划任务每天自动跑（管理员 pwsh）：
     schtasks /create /tn NCMPlayBoost /tr "python D:\dsh\ncm_play_boost.py" /sc daily /st 03:17
     650/月 ≈ 22/天，plays_per_run 默认 25 留余量。
"""
import json, os, random, string, sys, time, base64
import urllib.request, urllib.parse

# ---------------- AES-128 (encrypt only, CBC + PKCS7) ----------------
SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16")
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]

def _xtime(a):
    a <<= 1
    return (a ^ 0x1B) & 0xFF if a & 0x100 else a & 0xFF

def _key_expand(key):
    w = [list(key[i:i+4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = w[i-1][:]
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [SBOX[b] for b in t]
            t[0] ^= RCON[i//4 - 1]
        w.append([w[i-4][j] ^ t[j] for j in range(4)])
    return w

def _encrypt_block(w, blk):
    s = list(blk)
    for r in range(4):
        for c in range(4):
            s[r + 4*c] ^= w[c][r]
    for rnd in range(1, 11):
        s = [SBOX[b] for b in s]
        t = [0]*16  # ShiftRows: s'[r][c] = s[r][(c+r)%4]
        for r in range(4):
            for c in range(4):
                t[r + 4*c] = s[r + 4*((c + r) % 4)]
        s = t
        if rnd != 10:
            u = [0]*16
            for c in range(4):
                a = [s[4*c], s[4*c+1], s[4*c+2], s[4*c+3]]
                u[4*c]   = _xtime(a[0]) ^ _xtime(a[1]) ^ a[1] ^ a[2] ^ a[3]
                u[4*c+1] = a[0] ^ _xtime(a[1]) ^ _xtime(a[2]) ^ a[2] ^ a[3]
                u[4*c+2] = a[0] ^ a[1] ^ _xtime(a[2]) ^ _xtime(a[3]) ^ a[3]
                u[4*c+3] = _xtime(a[0]) ^ a[0] ^ a[1] ^ a[2] ^ _xtime(a[3])
            s = u
        rk = w[4*rnd:4*rnd+4]
        for r in range(4):
            for c in range(4):
                s[r + 4*c] ^= rk[c][r]
    return bytes(s)

def aes_cbc_encrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    w = _key_expand(key)
    pad = 16 - len(data) % 16
    data += bytes([pad]) * pad
    out, prev = b"", iv
    for i in range(0, len(data), 16):
        x = bytes(a ^ b for a, b in zip(data[i:i+16], prev))
        prev = _encrypt_block(w, x)
        out += prev
    return out

# ---------------- weapi 加密 ----------------
PRESET_KEY = b"0CoJUm6Qyw8W8jud"
IV = b"0102030405060708"
MOD = int("00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7"
          "b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0"
          "312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b4"
          "24d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7", 16)

def weapi(obj: dict):
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    sec = "".join(random.choices(string.ascii_letters + string.digits, k=16)).encode()
    p1 = base64.b64encode(aes_cbc_encrypt(text.encode("utf-8"), PRESET_KEY, IV))
    p2 = base64.b64encode(aes_cbc_encrypt(p1, sec, IV))
    enc = format(pow(int.from_bytes(sec[::-1], "big"), 0x10001, MOD), "x").zfill(256)
    return p2.decode(), enc

# ---------------- HTTP ----------------
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

def post(cfg, path, obj):
    params, enc = weapi(obj)
    body = urllib.parse.urlencode({"params": params, "encSecKey": enc}).encode()
    req = urllib.request.Request(
        "https://music.163.com" + path, data=body,
        headers={"User-Agent": UA, "Referer": "https://music.163.com/",
                 "Content-Type": "application/x-www-form-urlencoded",
                 "Cookie": cfg["cookie"]})
    _proxy = globals().get("PROXY")
    if _proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": _proxy, "https": _proxy}))
        with opener.open(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def song_duration(cfg, sid):
    d = post(cfg, "/weapi/v3/song/detail", {"c": json.dumps([{"id": sid}])})
    songs = d.get("songs") or []
    return (songs[0]["dt"] // 1000) if songs else 240

def report_play(cfg, sid, dur, csrf=""):
    return post(cfg, "/weapi/weblog/cloudmusic", {
        "logs": [{"action": "play", "json": {
            "download": 0, "end": "playend", "id": sid, "sourceId": "",
            "time": dur, "type": "song", "wifi": 0}}],
        "csrf": csrf})

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    cfg_path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") \
        else os.path.join(here, "ncm_config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    csrf = ""
    for kv in cfg["cookie"].split(";"):
        kv = kv.strip()
        if kv.startswith("__csrf="):
            csrf = kv.split("=", 1)[1]
    if "--check" in sys.argv:
        info = post(cfg, "/weapi/nuser/account/get", {})
        prof = (info.get("profile") or {})
        print("cookie 有效, 昵称:", prof.get("nickname"), "| uid:", prof.get("userId"))
        return
    ids = cfg["song_ids"]
    n = int(cfg.get("plays_per_run", 25))
    interval = float(cfg.get("interval", 2.0))
    dur_cache = {}
    ok = 0
    for i in range(n):
        sid = ids[i % len(ids)]
        if sid not in dur_cache:
            dur_cache[sid] = song_duration(cfg, sid)
        try:
            r = report_play(cfg, sid, dur_cache[sid], csrf)
            good = r.get("code") == 200
        except Exception as e:
            good = False
            r = {"error": str(e)}
        ok += good
        print(f"[{i+1}/{n}] song={sid} dur={dur_cache[sid]}s -> "
              f"{'OK' if good else 'FAIL ' + json.dumps(r, ensure_ascii=False)[:120]}")
        time.sleep(interval + random.random() * 1.5)
    print(f"完成: 成功 {ok}/{n} 次播放上报")

if __name__ == "__main__":
    main()
