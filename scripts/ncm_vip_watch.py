# -*- coding: utf-8 -*-
"""盯 VIP 任务进度：recentPlayCount30（近30天任务内有效播放）、领取时间、VIP 到期时间。

用法：
    python ncm_vip_watch.py            # 打印一次并追加日志
    python ncm_vip_watch.py --loop 600 # 每 600 秒采一次
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ncm_eapi  # noqa: E402

CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ncm_config.json")
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ncm_vip.log")


def _load_cookie() -> str:
    with open(CFG, "r", encoding="utf-8") as f:
        return json.load(f)["cookie"]


def _fmt_ms(v) -> str:
    try:
        v = int(v)
    except (TypeError, ValueError):
        return str(v)
    if v <= 0:
        return "-"
    # 网易有时给秒级时间戳
    if v < 10_000_000_000:
        v *= 1000
    return datetime.fromtimestamp(v / 1000).strftime("%Y-%m-%d %H:%M:%S")


def sample() -> dict:
    ncm_eapi.set_cookie(_load_cookie())
    right = {}
    vip = {}
    try:
        raw = ncm_eapi.musician_vip_right()
        right = raw.get("data") or {}
    except Exception as e:  # noqa: BLE001
        right = {"_error": str(e)}
    try:
        vip = ncm_eapi.vip_info() or {}
    except Exception as e:  # noqa: BLE001
        vip = {"_error": str(e)}

    pkg = ((vip.get("data") or {}).get("musicPackage") or {}) if isinstance(vip, dict) else {}
    assoc = ((vip.get("data") or {}).get("associator") or {}) if isinstance(vip, dict) else {}
    out = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "recentPlayCount30": right.get("recentPlayCount30"),
        "hasOpen": right.get("hasOpen"),
        "canOpen": right.get("canOpen"),
        "taskStatus": right.get("taskStatus"),
        "hasFurtherTask": right.get("hasFurtherTask"),
        "unlockVipRight": right.get("unlockVipRight"),
        "status": right.get("status"),
        "maintainDays": right.get("maintainDays"),
        "furtherVipGetTime": _fmt_ms(right.get("furtherVipGetTime")),
        "vipExpire": _fmt_ms(pkg.get("expireTime") or assoc.get("expireTime")),
        "redVipLevel": (vip.get("data") or {}).get("redVipLevel") if isinstance(vip, dict) else None,
    }
    if "_error" in right:
        out["error"] = right["_error"]
    return out


def render(d: dict) -> str:
    return (
        f"{d['time']}  近30日有效播放={d['recentPlayCount30']}  "
        f"taskStatus={d['taskStatus']}  canOpen={d['canOpen']}  hasOpen={d['hasOpen']}  "
        f"unlock={d['unlockVipRight']}  status={d['status']}  已享{d['maintainDays']}天  "
        f"下次可领={d['furtherVipGetTime']}  VIP到期={d['vipExpire']}  Lv={d['redVipLevel']}"
        + (f"  ERR={d.get('error')}" if d.get("error") else "")
    )


def main() -> int:
    loop = 0
    argv = sys.argv[1:]
    if "--loop" in argv:
        i = argv.index("--loop")
        loop = int(argv[i + 1]) if i + 1 < len(argv) else 600
    while True:
        d = sample()
        line = render(d)
        print(line, flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        if not loop:
            break
        time.sleep(loop)
    return 0


if __name__ == "__main__":
    sys.exit(main())
