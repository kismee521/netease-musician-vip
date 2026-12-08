# -*- coding: utf-8 -*-
"""从 /api/artist/{id} 抓全部作品，写 ncm_artist_songs.json。"""
import json, os, sys, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
ARTIST = int(os.environ.get("ARTIST_ID", "0"))  # 填你自己的音乐人 artistId，或用环境变量 ARTIST_ID


def g(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA,
                                                                  "Referer": "https://music.163.com/"}), timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


d = g("https://music.163.com/api/artist/%d" % ARTIST)
hot = d.get("hotSongs") or []
print("hotSongs:", len(hot))
rows = []
for s in hot:
    rows.append({
        "id": s["id"],
        "name": s.get("name"),
        "dt": s.get("duration") or (s.get("hMusic") or {}).get("playTime"),
        "album": (s.get("album") or {}).get("name"),
        "album_id": (s.get("album") or {}).get("id"),
        "ar": ",".join(a.get("name", "") for a in (s.get("artists") or [])),
        "fee": s.get("fee"),
    })
    print(" ", rows[-1])

# 专辑补齐（防 hotSongs 只给热门）
alb = g("https://music.163.com/api/artist/albums/%d?limit=50&offset=0" % ARTIST)
aids = [a["id"] for a in (alb.get("hotAlbums") or [])]
print("\nalbums:", aids)
ids = {r["id"] for r in rows}
for aid in aids:
    try:
        a = g("https://music.163.com/api/album/%d" % aid)
        for s in (a.get("album", {}).get("songs") or a.get("songs") or []):
            if s["id"] in ids:
                continue
            rows.append({"id": s["id"], "name": s.get("name"), "dt": s.get("dt"),
                         "album": (s.get("album") or {}).get("name"), "album_id": aid,
                         "ar": ",".join(x.get("name", "") for x in (s.get("ar") or s.get("artists") or []))})
            ids.add(s["id"])
            print(" +album", rows[-1])
    except Exception as e:
        print("album", aid, "ERR", repr(e))

json.dump({"artist_id": ARTIST, "songs": rows},
          open(r"D:\dsh\ncm_artist_songs.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\n共 %d 首，已写 ncm_artist_songs.json" % len(rows))
