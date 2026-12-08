# -*- coding: utf-8 -*-
"""读取主号有效播放统计：recentPlayCount30 + 近N日趋势。用 _ncmm/cookie.json 的真实主号cookie。"""
import json, sys, time, os
sys.path.insert(0, r"D:\dsh")
import ncm_play_boost as base

CK = r"D:\dsh\_ncmm\cookie.json"

def build_header(path):
    d = json.load(open(path, encoding="utf-8"))
    parts = []
    for site, items in d.items():
        for key, c in items.items():
            if isinstance(c, dict) and c.get("Name") and c.get("Value"):
                parts.append(f'{c["Name"]}={c["Value"]}')
    return "; ".join(parts)

def post(cfg, path, obj=None):
    try:
        return base.post(cfg, path, obj or {})
    except Exception as e:
        return {"code": -1, "message": repr(e)[:160]}

cfg = {"cookie": build_header(CK)}
prof = post(cfg, "/weapi/v1/user/detail/13952323550") if False else None
vip = (post(cfg, "/weapi/nmusician/workbench/special/right/vip/info") or {}).get("data") or {}
ov  = (post(cfg, "/weapi/creator/musician/statistic/data/overview/get") or {}).get("data") or {}
days = int(sys.argv[1]) if len(sys.argv) > 1 else 14
end = time.strftime("%Y-%m-%d")
start = time.strftime("%Y-%m-%d", time.localtime(time.time() - days*86400))
tr = (post(cfg, "/weapi/creator/musician/play/count/statistic/data/trend/get",
           {"type": 1, "startTime": start, "endTime": end}) or {}).get("data") or []
print("recentPlayCount30 =", vip.get("recentPlayCount30"))
print("hasOpen =", vip.get("hasOpen"), "unlockVipRight =", vip.get("unlockVipRight"))
print("overview =", json.dumps(ov, ensure_ascii=False)[:400])
print(f"--- play trend {start}~{end} ---")
tot = 0
for row in tr:
    if isinstance(row, dict):
        ds = row.get("date") or row.get("time") or row.get("ds")
        cnt = row.get("count") or row.get("playCount") or row.get("value")
        print(ds, cnt)
print("sum =", tot)
