#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从本机 Chromium 系浏览器 cookie 库提取 music.163.com 的 MUSIC_U / __csrf，写入 ncm_config.json。
只读这两个域字段，解密仅在本机内存完成。"""
import base64, ctypes, ctypes.wintypes as wt, json, os, shutil, sqlite3, sys, tempfile

class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

def dpapi_decrypt(enc: bytes) -> bytes:
    In = DATA_BLOB(len(enc), ctypes.create_string_buffer(enc, len(enc)))
    out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(In), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("CryptUnprotectData failed")
    data = ctypes.string_at(out.pbData, out.cbData)
    ctypes.windll.kernel32.LocalFree(out.pbData)
    return data

def get_master_key(user_data_dir: str) -> bytes:
    state = json.load(open(os.path.join(user_data_dir, "Local State"), encoding="utf-8"))
    enc = base64.b64decode(state["os_crypt"]["encrypted_key"])[5:]  # strip "DPAPI"
    return dpapi_decrypt(enc)

def decrypt_value(key: bytes, blob: bytes):
    if blob[:3] in (b"v10", b"v20"):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM(key).decrypt(blob[3:15], blob[15:], None).decode("utf-8", "replace")
    if blob:
        return dpapi_decrypt(blob).decode("utf-8", "replace")
    return ""

def copy_locked(src: str, dst: str):
    import time as _t
    for attempt in range(15):
        try:
            shutil.copyfile(src, dst)
            return
        except PermissionError:
            pass
        GENERIC_READ, FILE_SHARE = 0x80000000, 7  # READ|WRITE|DELETE share
        OPEN_EXISTING, FILE_FLAG_NORMAL = 3, 0x80
        h = ctypes.windll.kernel32.CreateFileW(src, GENERIC_READ, FILE_SHARE, None,
                                               OPEN_EXISTING, FILE_FLAG_NORMAL, None)
        if h != -1:
            try:
                size = ctypes.windll.kernel32.GetFileSize(h, None)
                buf = ctypes.create_string_buffer(size)
                read = wt.DWORD()
                ctypes.windll.kernel32.ReadFile(h, buf, size, ctypes.byref(read), None)
                with open(dst, "wb") as f:
                    f.write(buf.raw[:read.value])
                return
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        _t.sleep(1.2)  # 浏览器写库期间短暂独占，等它放手
    raise OSError(f"cannot open {src} after 15 tries")

CANDIDATES = [
    os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "User Data"),
    os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Edge", "User Data"),
    os.path.join(os.environ["LOCALAPPDATA"], "BraveSoftware", "Brave-Browser", "User Data"),
]

def read_firefox(found: dict):
    root = os.path.join(os.environ["APPDATA"], "Mozilla", "Firefox", "Profiles")
    if not os.path.isdir(root):
        return
    for prof in os.listdir(root):
        cdb = os.path.join(root, prof, "cookies.sqlite")
        if not os.path.isfile(cdb):
            continue
        tmp = os.path.join(tempfile.gettempdir(), f"ff_{prof}.db")
        try:
            shutil.copyfile(cdb, tmp)
        except Exception as e:
            print(f"[skip] {cdb}: {e}")
            continue
        con = sqlite3.connect(tmp)
        try:
            rows = con.execute(
                "SELECT name, value FROM moz_cookies "
                "WHERE host LIKE '%music.163.com%' AND name IN ('MUSIC_U','__csrf')"
            ).fetchall()
        except sqlite3.Error as e:
            print(f"[skip] {tmp}: {e}")
            rows = []
        con.close()
        for name, val in rows:
            if val and name not in found:
                found[name] = val
                print(f"[hit] firefox/{prof} {name} len={len(val)}")

def main():
    found = {}
    read_firefox(found)
    for ud in CANDIDATES:
        if not os.path.isdir(ud):
            continue
        try:
            key = get_master_key(ud)
        except Exception as e:
            print(f"[skip] {ud}: {e}")
            continue
        for prof in os.listdir(ud):
            cdb = os.path.join(ud, prof, "Network", "Cookies")
            if not os.path.isfile(cdb):
                continue
            tmp = os.path.join(tempfile.gettempdir(), f"ck_{prof}.db")
            try:
                copy_locked(cdb, tmp)
            except Exception as e:
                print(f"[skip] {cdb}: {e}")
                continue
            con = sqlite3.connect(tmp)
            try:
                n_all = con.execute(
                    "SELECT COUNT(*) FROM cookies WHERE host_key LIKE '%163.com%'"
                ).fetchone()[0]
                print(f"[scan] {prof}: 163.com cookies = {n_all}")
                rows = con.execute(
                    "SELECT name, encrypted_value FROM cookies "
                    "WHERE host_key LIKE '%music.163.com%' AND name IN ('MUSIC_U','__csrf')"
                ).fetchall()
            except sqlite3.Error as e:
                print(f"[skip] {tmp}: {e}")
                con.close()
                continue
            con.close()
            for name, blob in rows:
                try:
                    val = decrypt_value(key, blob)
                except Exception:
                    val = ""
                if val and name not in found:
                    found[name] = val
                    print(f"[hit] {prof} {name} len={len(val)}")
    if "MUSIC_U" not in found:
        print("FAIL: 没找到 MUSIC_U —— 浏览器里没登录 music.163.com 或 cookie 已过期")
        sys.exit(1)
    cookie = "MUSIC_U=" + found["MUSIC_U"]
    if "__csrf" in found:
        cookie += "; __csrf=" + found["__csrf"]
    cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ncm_config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg["cookie"] = cookie
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("OK: cookie 已写入", cfg_path)

if __name__ == "__main__":
    main()
