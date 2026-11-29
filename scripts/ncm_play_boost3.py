#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
ncm_play_boost3.py — 播放上报引擎（2026-11 接口版）

2026 年起老的 /weapi/weblog/cloudmusic 已返回 404「接口未找到」，
真实生效的日志口是 /weapi/feedback/weblog（浏览器 web 端当前在用的那个）。

载荷格式（实测 200 success）：
  {"logs": "<JSON 字符串，元素为 {action:'play', json:'<JSON字符串>'}>", "csrf_token": "..."}

规则现状：音乐人续期 = 本人作品近30天【有效播放】650 次；播放去重、只算本人作品、
小号/共创/循环听均失效 => 多真实账号 + 分散 IP + 拟人节奏。

用法：
  python ncm_play_boost3.py --check          # 验证 cookie
  python ncm_play_boost3.py                  # 跑一轮（song_ids 空则自动抓取）
  python ncm_play_boost3.py --songs          # 只发现并写回 songId
  python ncm_play_boost3.py --refresh        # 强制重抓 songId 再刷
  python ncm_play_boost3.py --plays 30       # 本轮每账号每歌次数（默认 1）
"""
import json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ncm_play_boost as base

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "ncm_config.json")


def load_config():
    cfg = json.load(open(CFG, encoding="utf-8"))
    cookies = []
    cf = cfg.get("cookies_file")
    if cf:
        p = cf if os.path.isabs(cf) else os.path.join(HERE, cf)
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#"):
                    cookies.append(line)
    if not cookies and cfg.get("cookie") and "REPLACE_ME" not in cfg.get("cookie", ""):
        cookies = [cfg["cookie"]]
    proxies = []
    pf = cfg.get("proxies_file")
    if pf:
        p = pf if os.path.isabs(pf) else os.path.join(HERE, pf)
        if os.path.exists(p):
            proxies = [l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")]
    return cfg, cookies, proxies


def csrf_of(cookie):
    for kv in cookie.split(";"):
        kv = kv.strip()
        if kv.startswith("__csrf="):
            return kv.split("=", 1)[1]
    return ""


def report_play(cfg, sid, dur, csrf=""):
    """真实生效的播放日志上报。"""
    entry = {
        "action": "play",
        "json": json.dumps({
            "download": 0, "end": "playend", "id": sid, "sourceId": "",
            "time": dur, "type": "song", "wifi": 0,
        }, separators=(",", ":")),
    }
    obj = {"logs": json.dumps([entry], separators=(",", ":")), "csrf_token": csrf}
    return base.post(cfg, "/weapi/feedback/weblog", obj)


def main():
    cfg, cookies, proxies = load_config()
    if not cookies:
        print("FAIL: 没有可用 cookie"); sys.exit(1)
    print(f"账号数: {len(cookies)} | 代理数: {len(proxies)}")

    if "--check" in sys.argv:
        info = base.post({"cookie": cookies[0]}, "/weapi/nuser/account/get", {})
        prof = info.get("profile") or {}
        print("cookie 有效, 昵称:", prof.get("nickname"), "| uid:", prof.get("userId"))
        return

    if "--songs" in sys.argv:
        import ncm_get_songids as gi
        gi.run(verbose=True, write=True)
        return

    auto = cfg.get("auto_song_ids", True)
    if auto and ("--refresh" in sys.argv or not [x for x in cfg.get("song_ids", []) if str(x).isdigit()]):
        try:
            import ncm_get_songids as gi
            gi.run(verbose=True, write=True)
            cfg = json.load(open(CFG, encoding="utf-8"))
        except Exception as e:
            print("auto song_ids 失败:", e)

    ids = [int(x) for x in cfg.get("song_ids", []) if str(x).isdigit()]
    if not ids:
        print("FAIL: song_ids 为空（作品可能仍审核中）"); sys.exit(1)

    plays = 1
    if "--plays" in sys.argv:
        plays = int(sys.argv[sys.argv.index("--plays") + 1])
    plays = int(cfg.get("accounts_per_song", plays))
    gap_min = float(cfg.get("gap_min", 8))
    gap_max = float(cfg.get("gap_max", 20))

    log = open(os.path.join(HERE, "play_log.jsonl"), "a", encoding="utf-8")
    ok_n = try_n = 0
    dur_cache = {}
    for ai, cookie in enumerate(cookies):
        proxy = proxies[ai % len(proxies)] if proxies else None
        base.PROXY = proxy
        csrf = csrf_of(cookie)
        tmp = {"cookie": cookie}
        for sid in ids:
            if sid not in dur_cache:
                try:
                    dur_cache[sid] = base.song_duration(tmp, sid)
                except Exception:
                    dur_cache[sid] = 240
            for k in range(plays):
                try_n += 1
                try:
                    r = report_play(tmp, sid, dur_cache[sid], csrf)
                    ok = r.get("code") == 200
                except Exception as e:
                    r = {"error": str(e)}; ok = False
                ok_n += ok
                log.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "acct": ai,
                                      "sid": sid, "dur": dur_cache[sid], "proxy": proxy,
                                      "ok": ok, "resp": r}, ensure_ascii=False) + "\n")
                log.flush()
                print(f"[acct{ai} song{sid} #{k+1}] {'OK' if ok else 'FAIL ' + json.dumps(r, ensure_ascii=False)[:120]}")
                if k + 1 < plays:
                    time.sleep(random.uniform(gap_min, gap_max))
    log.close()
    base.PROXY = None
    print(f"完成: 成功 {ok_n}/{try_n}")


if __name__ == "__main__":
    main()
