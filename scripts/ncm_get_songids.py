#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
ncm_get_songids.py — 自动获取「本人已发布作品」的歌曲ID，写回 ncm_config.json。

为什么需要：ncm_play_boost2.py 要刷的必须是【本人作品】，但作品ID要等入驻/作品审核通过后才有。
本脚本在审核通过后自动把 song_ids 补上，免去手工查ID。

两条策略，自动叠加：
  A) 公开搜索接口 /api/search/get
     按歌名搜，按艺人名(默认「城南拾光」)过滤 —— 作品公开可搜后最稳，无需登录/无需浏览器。
  B) CDP 抓创作者中心「作品管理」页面
     浏览器(调试端口9223)已登录时，从页面实际加载的专辑/歌曲 JSON 里提 id；
     若只拿到专辑id，再调 /api/album/{id} 展开成歌曲id。

配置项(ncm_config.json)：
  song_titles   : 目标歌名列表，默认 ["夏夜的风"]
  album_titles  : 目标专辑名列表，默认同 song_titles
  artist_names  : 艺人名(用于过滤搜索结果)，默认 ["城南拾光","Alger697"]

用法：
  python ncm_get_songids.py            # 自动获取并写回 config
  python ncm_get_songids.py --print    # 只打印，不写
  python ncm_get_songids.py --no-cdp   # 只用搜索接口（不连浏览器）
"""
import json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "ncm_config.json")
UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}

def http_json(url, timeout=12, hdr=None):
    req = urllib.request.Request(url, headers=(hdr or UA))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def load_cfg():
    return json.load(open(CFG, encoding="utf-8"))

def name_match(name, titles):
    if not name:
        return False
    n = re.sub(r"\s+", "", name)
    return any(re.sub(r"\s+", "", t) in n for t in titles if t)

# ---------------- 策略 A：公开搜索 ----------------
def strategy_search(titles, artists):
    found = {}
    for t in titles:
        try:
            u = "https://music.163.com/api/search/get?" + urllib.parse.urlencode(
                {"s": t, "type": 1, "limit": 50})
            d = http_json(u)
            songs = (d.get("result") or {}).get("songs") or []
        except Exception as e:
            print("  [A] 搜索失败:", t, e)
            continue
        for s in songs:
            names = [a.get("name", "") for a in s.get("artists", [])]
            if any(an and any(an in n or n in an for n in names) for an in artists):
                sid = int(s["id"])
                found[sid] = {"id": sid, "name": s.get("name"), "artists": names, "src": "search"}
    return found

# ---------------- 策略 C：艺人作品全量接口（最完整） ----------------
def strategy_artist(artist_ids):
    cfg = load_cfg()
    cookie = cfg.get("cookie", "") or ""
    hdr = dict(UA)
    if cookie:
        hdr["Cookie"] = cookie
    found = {}
    for aid in artist_ids:
        try:
            d = http_json("https://music.163.com/api/v1/artist/songs?id=%s&limit=500&offset=0&order=time" % aid, hdr=hdr)
        except Exception as e:
            print("  [C] 艺人接口失败:", aid, e)
            continue
        for s in (d.get("songs") or []):
            sid = int(s["id"])
            found[sid] = {"id": sid, "name": s.get("name"), "src": "artist"}
    return found

# ---------------- 策略 B：CDP 抓作品管理 ----------------
def strategy_cdp(titles, album_titles):
    try:
        sys.path.insert(0, HERE)
        from _ck_cdp import ws_connect, ws_send, ws_recv, HOSTS
    except Exception as e:
        print("  [B] CDP helper 不可用:", e)
        return {}
    PORT = 9223
    tabs = None
    for h in HOSTS:
        try:
            tabs = http_json(f"http://{h}:{PORT}/json")
            break
        except Exception:
            continue
    if not tabs:
        print("  [B] 调试端口未连接（浏览器没开 9223）")
        return {}
    page = next((t for t in tabs if t.get("type") == "page" and "music.163.com" in t.get("url", "")), None)
    if not page:
        print("  [B] 没找到 music.163.com 标签页")
        return {}
    s, buf = ws_connect(page["webSocketDebuggerUrl"])
    rid = [0]; state = {"buf": buf}
    def send(m, p=None):
        rid[0] += 1
        ws_send(s, json.dumps({"id": rid[0], "method": m, "params": p or {}}).encode())
        return rid[0]
    def recv(to=2):
        dl = time.time() + to
        while time.time() < dl:
            try:
                msg, state["buf"] = ws_recv(s, state["buf"])
            except Exception:
                return None
            return json.loads(msg)
        return None
    def call(m, p=None, to=20):
        mid = send(m, p)
        dl = time.time() + to
        while time.time() < dl:
            o = recv(2)
            if o and o.get("id") == mid:
                return o
        return {}
    def ev(js):
        r = call("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
        return (r.get("result", {}) or {}).get("result", {}).get("value")

    send("Network.enable")
    send("Page.navigate", {"url": "https://music.163.com/musician/artist/manage/album/list?identityCategory=coverMusician"})
    targets = {}
    t0 = time.time()
    while time.time() - t0 < 8:
        o = recv(1)
        if not o:
            continue
        if o.get("method") == "Network.responseReceived":
            u = o["params"]["response"]["url"]
            ct = o["params"]["response"].get("mimeType", "")
            if ("weapi" in u or "/api/" in u) and "json" in ct:
                targets[o["params"]["requestId"]] = u
    bodies = []
    for rid2, u in list(targets.items())[:30]:
        mid = send("Network.getResponseBody", {"requestId": rid2})
        dl = time.time() + 4
        while time.time() < dl:
            o = recv(2)
            if o and o.get("id") == mid:
                b = o.get("result", {}).get("body", "")
                try:
                    bodies.append((u, json.loads(b)))
                except Exception:
                    pass
                break
    dom = ev("JSON.stringify([...document.querySelectorAll('a[href*=song],[data-song-id]')].map(a=>a.href||a.getAttribute('data-song-id')))")
    s.close()

    found = {}
    album_ids = set()
    def walk(obj):
        if isinstance(obj, dict):
            _id = obj.get("id") or obj.get("songId") or obj.get("albumId")
            nm = obj.get("name") or obj.get("songName") or obj.get("albumName") or obj.get("title")
            if _id and nm and str(_id).isdigit():
                if name_match(nm, album_titles) and obj.get("size") is not None:
                    album_ids.add(int(_id))
                elif name_match(nm, titles):
                    found.setdefault(int(_id), {"id": int(_id), "name": nm, "src": "cdp-json"})
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
    for _u, j in bodies:
        walk(j)
    # 从 dom 的 /song?id= 链接补
    if dom:
        try:
            for item in json.loads(dom):
                if not item:
                    continue
                mm = re.search(r"[?&]id=(\d+)", str(item))
                if mm:
                    found.setdefault(int(mm.group(1)), {"id": int(mm.group(1)), "name": None, "src": "cdp-dom"})
                elif str(item).isdigit():
                    found.setdefault(int(item), {"id": int(item), "name": None, "src": "cdp-dom"})
        except Exception:
            pass
    # 专辑展开成歌曲
    for aid in album_ids:
        try:
            d = http_json(f"https://music.163.com/api/album/{aid}")
            for sg in (d.get("album") or {}).get("songs", []) or d.get("songs", []):
                sid = int(sg["id"])
                found.setdefault(sid, {"id": sid, "name": sg.get("name"), "src": "album-expand"})
        except Exception as e:
            print("  [B] 展开专辑失败", aid, e)
    return found

def run(verbose=True, no_cdp=False, write=True):
    cfg = load_cfg()
    titles = cfg.get("song_titles") or ["夏夜的风"]
    album_titles = cfg.get("album_titles") or titles
    artists = cfg.get("artist_names") or ["城南拾光", "Alger697"]
    artist_ids = cfg.get("artist_ids") or [131467885]

    found = strategy_artist(artist_ids)
    if verbose:
        print(f"[C] 艺人作品全量接口命中 {len(found)} 首（artist_ids={artist_ids}）")
    if not found:
        found = strategy_search(titles, artists)
        if verbose:
            print(f"[A] 搜索接口命中 {len(found)} 首（艺人匹配 {artists}）")
        if not found and not no_cdp:
            found = strategy_cdp(titles, album_titles)
            if verbose:
                print(f"[B] 作品管理抓取命中 {len(found)} 首")

    ids = sorted(found.keys())
    if verbose:
        if not ids:
            print("未找到本人作品ID —— 作品可能仍在【入驻/作品审核中】，审核通过后重跑本脚本即可。")
        else:
            for sid in ids:
                info = found[sid]
                print(f"  songId={sid}  name={info.get('name')}  src={info.get('src')}")

    if ids and write:
        cfg["song_ids"] = ids
        json.dump(cfg, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        if verbose:
            print(f"已写入 song_ids={ids} -> {CFG}")
    return ids

if __name__ == "__main__":
    run(verbose=True,
        no_cdp=("--no-cdp" in sys.argv),
        write=("--print" not in sys.argv))
