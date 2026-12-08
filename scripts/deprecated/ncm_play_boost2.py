#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
ncm_play_boost2.py — 多账号版播放上报引擎（应对 2024-09 起的去重规则）
规则现状：音乐人「永久黑胶」续期 = 本人作品近30天【有效播放】650次；播放去重、只算本人作品、
小号/共创/循环听均失效。=> 单账号循环无效，必须【多真实账号 + 分散IP + 拟人节奏】，每个账号对同一首歌每天只算有限的“有效播放”。

设计：
  - 账号池 cookies.txt：每行一个 MUSIC_U=xxx; __csrf=xxx（越多账号，每天能凑的有效播放越多）
  - 每个账号对目标歌曲各报 1 次播放（play + playend + 真实时长），带随机停顿
  - 可选代理池 proxies.txt：每行一个 http://ip:port 或 socks5://ip:port，按账号轮换，分散出口IP
  - 日志写 play_log.jsonl，便于统计与避免同账号同日过密

用法：
  python ncm_play_boost2.py --check                 # 用第一个账号验证 cookie
  python ncm_play_boost2.py                         # 跑一轮：所有账号 x 所有歌曲 各1次（song_ids 为空时自动抓取）
  python ncm_play_boost2.py --songs                 # 只自动发现本人作品ID并写回，不刷
  python ncm_play_boost2.py --refresh               # 强制重新抓取 songIds 后再刷
  python ncm_play_boost2.py --accounts-per-song 2   # 每个账号对每首歌报2次（谨慎，去重下未必都算）
配置 ncm_config.json：
  song_ids: [你的作品ID...]
  gap_min/gap_max: 账号间随机停顿秒数（默认 8~20）
  cookies_file: "cookies.txt"（相对脚本目录），proxies_file 可选
"""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ncm_play_boost as base  # 复用 AES/weapi/post/song_duration
from ncm_play_boost3 import report_play  # 2026-11 起 /weapi/weblog/cloudmusic 已 404，走 feedback/weblog

HERE = os.path.dirname(os.path.abspath(__file__))

def load_config():
    cfg = json.load(open(os.path.join(HERE, "ncm_config.json"), encoding="utf-8"))
    cf = cfg.get("cookies_file")
    cookies = []
    if cf:
        p = cf if os.path.isabs(cf) else os.path.join(HERE, cf)
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#"):
                    cookies.append(line)
    if not cookies and cfg.get("cookie") and "REPLACE_ME" not in cfg["cookie"]:
        cookies = [cfg["cookie"]]
    proxies = []
    pf = cfg.get("proxies_file")
    if pf:
        p = pf if os.path.isabs(pf) else os.path.join(HERE, pf)
        if os.path.exists(p):
            proxies = [l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")]
    return cfg, cookies, proxies

def set_proxy(proxy):
    """给 urllib 设定全局代理；proxy 为空则清除。"""
    if proxy:
        base.PROXY = proxy  # 若 base.post 支持读取；见下
    else:
        base.PROXY = None

def csrf_of(cookie):
    for kv in cookie.split(";"):
        kv = kv.strip()
        if kv.startswith("__csrf="):
            return kv.split("=", 1)[1]
    return ""

def main():
    cfg, cookies, proxies = load_config()
    if not cookies:
        print("FAIL: cookies.txt 为空，且配置里没有可用 cookie"); sys.exit(1)
    print(f"账号数: {len(cookies)} | 代理数: {len(proxies)}")

    if "--check" in sys.argv:
        c = cookies[0]
        tmp = {"cookie": c}
        info = base.post(tmp, "/weapi/nuser/account/get", {})
        prof = (info.get("profile") or {})
        print("cookie 有效, 昵称:", prof.get("nickname"), "| uid:", prof.get("userId"))
        return

    if "--songs" in sys.argv:
        import ncm_get_songids as gi
        gi.run(verbose=True, write=True)
        return

    # 自动发现本人已发布作品ID（入驻/作品审核通过后；--refresh 强制重查）
    auto = cfg.get("auto_song_ids", True)
    if auto and ("--refresh" in sys.argv or not [x for x in cfg.get("song_ids", []) if str(x).isdigit()]):
        try:
            import ncm_get_songids as gi
            gi.run(verbose=True, write=True)
            cfg = json.load(open(os.path.join(HERE, "ncm_config.json"), encoding="utf-8"))
        except Exception as e:
            print("auto song_ids 获取失败:", e)

    ids = [int(x) for x in cfg.get("song_ids", []) if str(x).isdigit()]
    if not ids:
        print("FAIL: song_ids 为空且未能自动获取——作品可能仍在【审核中】；审核通过后重跑本脚本(或 ncm_get_songids.py)，也可手动把 songId 填进 ncm_config.json"); sys.exit(1)
    per = int(cfg.get("accounts_per_song", 1))
    gap_min = float(cfg.get("gap_min", 8))
    gap_max = float(cfg.get("gap_max", 20))
    dur_cache = {}
    log = open(os.path.join(HERE, "play_log.jsonl"), "a", encoding="utf-8")
    total_ok = 0; total_try = 0
    for ai, cookie in enumerate(cookies):
        proxy = proxies[ai % len(proxies)] if proxies else None
        set_proxy(proxy)
        csrf = csrf_of(cookie)
        tmp = {"cookie": cookie}
        for sid in ids:
            if sid not in dur_cache:
                try:
                    dur_cache[sid] = base.song_duration(tmp, sid)
                except Exception:
                    dur_cache[sid] = 240
            for k in range(per):
                total_try += 1
                try:
                    r = report_play(tmp, sid, dur_cache[sid], csrf)
                    ok = r.get("code") == 200
                except Exception as e:
                    r = {"error": str(e)}; ok = False
                total_ok += ok
                rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "acct": ai, "sid": sid,
                       "dur": dur_cache[sid], "proxy": proxy, "ok": ok,
                       "resp": r if not ok else r.get("code")}
                log.write(json.dumps(rec, ensure_ascii=False) + "\n"); log.flush()
                print(f"[acct{ai} song{sid} #{k+1}] {'OK' if ok else 'FAIL '+json.dumps(r,ensure_ascii=False)[:100]}")
                time.sleep(random.uniform(gap_min, gap_max))
    log.close()
    set_proxy(None)
    print(f"完成: 成功 {total_ok}/{total_try}（去重后实际有效播放以平台统计为准）")

if __name__ == "__main__":
    main()
