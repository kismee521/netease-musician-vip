# -*- coding: utf-8 -*-
"""ncm_eapi.py — 网易云 eapi 加密请求（Python 实现，零依赖）

来源：github.com/XiaoMengXinX/Music163Api-Go 的 utils/crypto.go + utils/request.go
关键点：
  1) eapi 与 weapi 不同，走 https://music.163.com/eapi/<path>，body 只有一个字段：
       params = HEX(AES-128-ECB(digest))   大写十六进制
  2) digest 格式：
       <path>-36cd479b6b5-<json>-36cd479b6b5-<md5>
     md5 = md5("nobody" + path + "use" + json + "md5forencrypt")
  3) AES key = "e82ckenh8dichen8"，PKCS#7 风格填充（pad 值 = 补的字节数，整块对齐时补 16）
  4) 响应体同样是 AES-ECB 加密的，需解密后再 json.loads
  5) Cookie 要带 deviceId / appver / buildver / resolution / os=Android

用法：
  import ncm_eapi
  ncm_eapi.set_cookie("MUSIC_U=xxxx; __csrf=yyyy")
  r = ncm_eapi.eapi("/api/cloudbean/get")
  print(r)
"""
import hashlib
import json
import os
import random
import string
import time
import urllib.error
import urllib.parse
import urllib.request

EAPI_KEY = b"e82ckenh8dichen8"
MARKER = "36cd479b6b5"
BASE = "https://music.163.com"

# ---------------------------------------------------------------- AES-128-ECB

SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
]
INV_SBOX = [0] * 256
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a = (a ^ 0x1b) & 0xff
    return a & 0xff


def _mul(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        b >>= 1
        a = _xtime(a)
    return r & 0xff


def _expand_key(key):
    assert len(key) == 16
    w = [list(key[i * 4:i * 4 + 4]) for i in range(4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [SBOX[x] for x in t]
            t[0] ^= RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(11)]


def _encrypt_block(block, rk):
    s = [block[i] ^ rk[0][i] for i in range(16)]
    for rnd in range(1, 11):
        s = [SBOX[x] for x in s]
        # ShiftRows (列主序: s[c*4+r])
        t = [0] * 16
        for c in range(4):
            for r in range(4):
                t[c * 4 + r] = s[((c + r) % 4) * 4 + r]
        s = t
        if rnd != 10:
            m = []
            for c in range(4):
                a = s[c * 4:c * 4 + 4]
                m += [
                    _mul(a[0], 2) ^ _mul(a[1], 3) ^ a[2] ^ a[3],
                    a[0] ^ _mul(a[1], 2) ^ _mul(a[2], 3) ^ a[3],
                    a[0] ^ a[1] ^ _mul(a[2], 2) ^ _mul(a[3], 3),
                    _mul(a[0], 3) ^ a[1] ^ a[2] ^ _mul(a[3], 2),
                ]
            s = m
        s = [s[i] ^ rk[rnd][i] for i in range(16)]
    return s


def _decrypt_block(block, rk):
    s = [block[i] ^ rk[10][i] for i in range(16)]
    for rnd in range(9, -1, -1):
        t = [0] * 16
        for c in range(4):
            for r in range(4):
                t[((c + r) % 4) * 4 + r] = s[c * 4 + r]
        s = [INV_SBOX[x] for x in t]
        s = [s[i] ^ rk[rnd][i] for i in range(16)]
        if rnd != 0:
            m = []
            for c in range(4):
                a = s[c * 4:c * 4 + 4]
                m += [
                    _mul(a[0], 14) ^ _mul(a[1], 11) ^ _mul(a[2], 13) ^ _mul(a[3], 9),
                    _mul(a[0], 9) ^ _mul(a[1], 14) ^ _mul(a[2], 11) ^ _mul(a[3], 13),
                    _mul(a[0], 13) ^ _mul(a[1], 9) ^ _mul(a[2], 14) ^ _mul(a[3], 11),
                    _mul(a[0], 11) ^ _mul(a[1], 13) ^ _mul(a[2], 9) ^ _mul(a[3], 14),
                ]
            s = m
    return s


def aes_ecb_encrypt(data: bytes, key: bytes) -> bytes:
    """PKCS#7，整块对齐时补一整块（与 Go 版 encryptECB 行为一致）"""
    rk = _expand_key(key)
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    out = bytearray()
    for i in range(0, len(data), 16):
        out += bytes(_encrypt_block(list(data[i:i + 16]), rk))
    return bytes(out)


def aes_ecb_decrypt(data: bytes, key: bytes) -> bytes:
    rk = _expand_key(key)
    out = bytearray()
    for i in range(0, len(data), 16):
        out += bytes(_decrypt_block(list(data[i:i + 16]), rk))
    if out and 1 <= out[-1] <= 16:
        out = out[:-out[-1]]
    return bytes(out)


# ---------------------------------------------------------------- eapi 协议

def digest(path: str, js: str) -> str:
    text = "nobody" + path + "use" + js + "md5forencrypt"
    return hashlib.md5(text.encode()).hexdigest()


def splice(path: str, js: str) -> str:
    return "%s-%s-%s-%s-%s" % (path, MARKER, js, MARKER, digest(path, js))


def build_params(path: str, obj) -> str:
    js = obj if isinstance(obj, str) else json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    return aes_ecb_encrypt(splice(path, js).encode(), EAPI_KEY).hex().upper()


def gen_device_id(n=32):
    return "".join(random.choice(string.hexdigits.lower()[:16]) for _ in range(n))


_DEVICE_ID = gen_device_id()
_COOKIE = ""
_UA = ("NeteaseMusic/9.3.40.1753206443(164);Dalvik/2.1.0 "
       "(Linux; U; Android 9; MIX 2 MIUI/V12.0.1.0.PDECNXM)")
_PROXY = None


def set_cookie(cookie: str):
    global _COOKIE
    _COOKIE = cookie.strip()


def set_proxy(p: str):
    global _PROXY
    _PROXY = p


def _full_cookie() -> str:
    extra = {
        "deviceId": _DEVICE_ID,
        "appver": "9.3.40",
        "buildver": str(int(time.time()))[:10],
        "resolution": "1920x1080",
        "os": "Android",
    }
    parts = [_COOKIE] if _COOKIE else []
    for k, v in extra.items():
        if k not in _COOKIE:
            parts.append("%s=%s" % (k, urllib.parse.quote(str(v))))
    return "; ".join([p for p in parts if p])


def request(path: str, obj=None, host: str = BASE, timeout: int = 20) -> str:
    """发 eapi 请求，返回解密后的原始文本

    注意：网易的 eapi 端点真实 URL 是 /eapi + path，
    例如 path=/api/cloudbean/get → https://music.163.com/eapi/cloudbean/get。
    直接打 /api/... 会 400（少数接口恰好也挂在 /api 上，所以以前看起来能通）。
    """
    body = ("params=" + urllib.parse.quote_plus(build_params(path, obj or {}))).encode()
    url = host + (path if path.startswith("/eapi") else "/eapi" + path)
    req = urllib.request.Request(url, data=body, headers={
        "User-Agent": _UA,
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": _full_cookie(),
        "Referer": "https://music.163.com/",
    })
    try:
        if _PROXY:
            op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": _PROXY, "https": _PROXY}))
            resp = op.open(req, timeout=timeout)
        else:
            resp = urllib.request.urlopen(req, timeout=timeout)
        raw = resp.read()
    except urllib.error.HTTPError as e:
        # 网易有时用 400 但 body 仍是正常 JSON（例如重复签到），照读不误
        raw = e.read() or b"{}"
    # 网易部分接口（如 /api/point/dailyTask）返回明文 JSON，不做 AES
    if raw[:1] in (b"{", b"["):
        return raw.decode("utf-8", "replace")
    try:
        return aes_ecb_decrypt(raw, EAPI_KEY).decode("utf-8", "replace")
    except Exception:
        return raw.decode("utf-8", "replace")


def eapi(path: str, obj=None, **kw):
    """发 eapi 请求并解析 JSON。path 形如 /api/cloudbean/get"""
    txt = request(path, obj, **kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"code": -1, "message": "not json", "raw": txt[:400]}


# ---------------------------------------------------------------- 常用封装

def cloudbean_num():
    """云豆数量 → data.cloudBean"""
    return eapi("/api/cloudbean/get")


def daily_tasks():
    """音乐人每日任务（含 userMissionId / period / status）"""
    return eapi("/api/nmusician/workbench/mission/cycle/list")


def weekly_tasks():
    """音乐人周任务"""
    return eapi("/api/nmusician/workbench/mission/stage/list")


def obtain_cloudbean(user_mission_id: int, period: int):
    """领取已完成任务的云豆（status==20 表示已完成待领取）"""
    return eapi("/api/nmusician/workbench/mission/reward/obtain/new",
                {"userMissionId": user_mission_id, "period": period})


def musician_sign():
    """音乐人中心签到"""
    return eapi("/api/creator/user/access")


def user_sign(sign_type=0):
    """用户每日签到：0=安卓端 1=web/PC"""
    return eapi("/api/point/dailyTask", {"type": sign_type})


def vip_task_list():
    return eapi("/api/vipnewcenter/app/level/task/list")


def vip_task_reward_all():
    return eapi("/api/vipnewcenter/app/level/task/reward/getall")


def vip_growthpoint():
    return eapi("/api/vipnewcenter/app/level/growhpoint/basic")


def vip_info():
    return eapi("/api/music-vip-membership/client/vip/info")


def musician_vip_right():
    """音乐人「黑胶VIP权益」进度：hasOpen/taskStatus/recentPlayCount30/furtherVipGetTime
    这是 650 次播放续 VIP 的真正判定接口"""
    return eapi("/api/nmusician/workbench/special/right/vip/info")


def unobtained_missions():
    """已完成未领取的任务清单"""
    return eapi("/api/nmusician/workbench/mission/un/obtain/mission/list/get")


if __name__ == "__main__":
    # 自测：FIPS-197 向量
    ct = aes_ecb_encrypt(bytes.fromhex("00112233445566778899aabbccddeeff"),
                         bytes.fromhex("000102030405060708090a0b0c0d0e0f"))
    assert ct[:16].hex() == "69c4e0d86a7b0430d8cdb78070b4c55a", ct.hex()
    print("AES-128 FIPS-197 自测 PASS")
    print("sample params:", build_params("/api/cloudbean/get", {})[:48], "...")

