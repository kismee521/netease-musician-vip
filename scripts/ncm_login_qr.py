# -*- coding: utf-8 -*-
"""保持一个浏览器停在网易云登录页，输出二维码给用户扫（微信或网易App均可），
登录成功后把 MUSIC_U 等写入 header 文件并记录 uid/昵称，供 ncmm login cookie 使用。"""
import base64, json, time, os
from playwright.sync_api import sync_playwright

QR_OUT   = r"D:\dsh\_wx_qr.png"
HDR_OUT  = r"D:\dsh\_newfan_header.txt"
RAW_OUT  = r"D:\dsh\_newfan_cookies.json"
STAT_OUT = r"D:\dsh\_wx_status.json"

def cdp_shot(ctx, pg, path, clip=None):
    s = ctx.new_cdp_session(pg)
    params = {"format": "png"}
    if clip:
        params["clip"] = clip
    data = s.send("Page.captureScreenshot", params)
    with open(path, "wb") as f:
        f.write(base64.b64decode(data["data"]))

def write_status(d):
    with open(STAT_OUT, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)

def main():
    write_status({"state": "starting"})
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = b.new_context(locale="zh-CN", viewport={"width": 1440, "height": 1000})
        pg = ctx.new_page()
        pg.goto("https://music.163.com/#/login", wait_until="domcontentloaded", timeout=30000)
        time.sleep(3.5)
        # 截二维码区域（登录框内）
        try:
            box = pg.evaluate("""() => {
                const imgs=[...document.querySelectorAll('img,canvas')];
                for(const e of imgs){ const r=e.getBoundingClientRect();
                  if(r.width>120 && r.width<260 && r.height>120 && r.height<260 && r.x>500 && r.y>200 && r.y<560)
                     return {x:r.x,y:r.y,w:r.width,h:r.height};
                }
                return null;
            }""")
            if box:
                clip = {"x": max(0, box["x"]-8), "y": max(0, box["y"]-8),
                        "width": box["w"]+16, "height": box["h"]+16, "scale": 3}
            else:
                clip = {"x": 635, "y": 320, "width": 170, "height": 170, "scale": 3}
            cdp_shot(ctx, pg, QR_OUT, clip)
            write_status({"state": "qr_ready", "qr": QR_OUT})
            print("QR ready", QR_OUT)
        except Exception as e:
            print("qr shot err", e)
        # 轮询登录
        deadline = time.time() + 480
        got = None
        while time.time() < deadline:
            try:
                cs = ctx.cookies()
                mu = next((c for c in cs if c["name"] == "MUSIC_U"), None)
                if mu and mu.get("value"):
                    got = cs
                    break
            except Exception:
                pass
            time.sleep(3)
        if not got:
            write_status({"state": "timeout"})
            print("TIMEOUT no login")
            b.close()
            return
        # 有 MUSIC_U，取账号信息
        uid = nick = None
        try:
            info = pg.evaluate("""async () => { try{ const r = await fetch('https://music.163.com/api/nuser/account/get',{credentials:'include'}); return await r.text(); }catch(e){ return ''+e; } }""")
            js = json.loads(info)
            acc = js.get("account") or {}
            prof = js.get("profile") or {}
            uid = acc.get("id") or prof.get("userId")
            nick = prof.get("nickname") or acc.get("userName")
        except Exception as e:
            print("acct err", e)
        # header（供 ncmm login cookie，header 模式）
        want = {}
        for c in got:
            if c["domain"].endswith("163.com") and c["name"] in ("MUSIC_U", "__csrf", "NMTID", "_ntes_nnid", "_ntes_nuid", "WEVNSM", "WNMCID", "_iuqxldmzr_", "ntes_kaola_ad"):
                want[c["name"]] = c["value"]
        header = "; ".join(f"{k}={v}" for k, v in want.items())
        with open(HDR_OUT, "w", encoding="utf-8") as f:
            f.write(header if header else f"MUSIC_U={next(c['value'] for c in got if c['name']=='MUSIC_U')}")
        with open(RAW_OUT, "w", encoding="utf-8") as f:
            json.dump(got, f, ensure_ascii=False)
        write_status({"state": "logged_in", "uid": uid, "nick": nick, "hdr": HDR_OUT, "raw": RAW_OUT})
        print("LOGGED_IN uid=%s nick=%s" % (uid, nick))
        time.sleep(2)
        b.close()

if __name__ == "__main__":
    main()
