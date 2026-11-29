# -*- coding: utf-8 -*-
"""ncm_stat_watch.py — 音乐人黑胶 VIP 续期进度看板（2026 新版任务口径）

每次拉一遍：
  /weapi/nmusician/workbench/income/wallet/extract/mission/get   实习任务 + 入驻天数（90天门槛）
  /weapi/nmusician/workbench/special/right/vip/info              VIP 申领/续期任务进度
  /weapi/creator/musician/statistic/data/overview/get            总播放/粉丝/等级分
  /weapi/creator/musician/play/count/statistic/data/trend/get    近 N 日播放趋势
  /weapi/music-vip-membership/activity/vip/info                  当前黑胶 VIP 到期时间
写入 D:\\dsh\\ncm_stat_history.jsonl 并打印对比表。

用法：python ncm_stat_watch.py [天数，默认14]
"""
import json, os, sys, time

HERE = r"D:\dsh"
sys.path.insert(0, HERE)
import ncm_play_boost3 as nb
import ncm_play_boost as base

CFG_FILE = os.path.join(HERE, "ncm_config.json")
HIST = os.path.join(HERE, "ncm_stat_history.jsonl")
NOTE_LOG = os.path.join(HERE, "ncm_note_days.json")


def _cfg():
    raw, cookies, _ = nb.load_config()
    cfg = dict(raw)
    cfg["cookie"] = cookies[0]
    return cfg


CFG = _cfg()


def post(path, obj=None):
    try:
        return base.post(CFG, path, obj or {})
    except Exception as e:
        return {"code": -1, "message": repr(e)[:120]}


def ts2str(ms):
    if not ms:
        return None
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ms / 1000.0))


def day2str(ms):
    if not ms:
        return None
    return time.strftime("%Y-%m-%d", time.localtime(ms / 1000.0))


def read_note_days():
    try:
        d = json.load(open(NOTE_LOG, encoding="utf-8"))
        return d.get("days") or []
    except Exception:
        return []


def snapshot(days=14):
    end = time.strftime("%Y-%m-%d")
    start = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400))

    ex = (post("/weapi/nmusician/workbench/income/wallet/extract/mission/get") or {}).get("data") or {}
    um = {}
    if ex.get("userMissionDTO"):
        try:
            um = json.loads(ex["userMissionDTO"])
        except Exception:
            um = {}
    children = []
    for c in (um.get("children") or []):
        bb = c.get("basicMissionDTO") or {}
        children.append({"code": bb.get("missionCode"), "name": bb.get("name"), "status": c.get("missionStatus")})

    vip = (post("/weapi/nmusician/workbench/special/right/vip/info") or {}).get("data") or {}
    ov = (post("/weapi/creator/musician/statistic/data/overview/get") or {}).get("data") or {}
    tr = (post("/weapi/creator/musician/play/count/statistic/data/trend/get",
               {"type": 1, "startTime": start, "endTime": end}) or {}).get("data") or []
    act = (post("/weapi/music-vip-membership/activity/vip/info") or {}).get("data") or {}

    mp = (act.get("musicPackage") or {})
    asso = (act.get("associator") or {})

    return {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        # 实习期 / 正式音乐人门槛
        "settleDays": ex.get("settleDays"),
        "targetDays": ex.get("targetDays"),
        "missionsDone": ex.get("missionDone"),
        "missionRate": um.get("progressRate"),
        "missionChildren": children,
        # VIP 任务
        "recentPlayCount30": vip.get("recentPlayCount30"),
        "hasOpen": vip.get("hasOpen"),
        "canOpen": vip.get("canOpen"),
        "unlockVipRight": vip.get("unlockVipRight"),
        "maintainDays": vip.get("maintainDays"),
        "taskStatus": vip.get("taskStatus"),
        "hasFurtherTask": vip.get("hasFurtherTask"),
        "musicianType": vip.get("musicianType"),
        # 播放数据
        "playCount": ov.get("playCount"),
        "totalPlayCount": ov.get("totalPlayCount"),
        "fansPlayCount": ov.get("fansPlayCount"),
        "totalFansCount": ov.get("totalFansCount"),
        "musicianLevelScore": ov.get("musicianLevelScore"),
        "productionTotal": ov.get("productionTotal"),
        # VIP 有效期
        "vipExpire": mp.get("expireTime"),
        "vipExpireStr": ts2str(mp.get("expireTime")),
        "associatorExpireStr": ts2str(asso.get("expireTime")),
        "trend": tr,
    }


def prev():
    if not os.path.exists(HIST):
        return None
    last = None
    with open(HIST, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                last = line
    try:
        return json.loads(last) if last else None
    except Exception:
        return None


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    cur = snapshot(days)
    old = prev()
    with open(HIST, "a", encoding="utf-8") as f:
        f.write(json.dumps(cur, ensure_ascii=False) + "\n")

    print("=== %s 音乐人黑胶 VIP 续期看板 ===" % cur["at"])

    # ---- 门槛：正式音乐人 ----
    sd, td = cur.get("settleDays"), cur.get("targetDays")
    auth = cur.get("unlockVipRight")
    print("\n[门槛] 正式音乐人（入驻满 90 天 + 6 项实习任务）")
    if isinstance(sd, int) and isinstance(td, int):
        left = max(0, td - sd)
        print("  入驻天数 %s / %s 天，还差 %s 天" % (sd, td, left))
        if left:
            unlock_at = time.strftime("%Y-%m-%d", time.localtime(time.time() + left * 86400))
            print("  预计 %s 自动解锁永久申领资格" % unlock_at)
    print("  6 项实习任务完成: %s（%s/6）" % (cur.get("missionsDone"), cur.get("missionRate")))
    for c in (cur.get("missionChildren") or []):
        print("    [%s] %s" % ("OK" if c.get("status") == 100 else "--", c.get("name")))
    print("  unlockVipRight = %s" % auth)

    # ---- 任务：650 播放 + 4 天笔记 ----
    print("\n[任务] 每期需同时满足：近30日任务内有效播放 >= 650 且 发图文笔记 >= 4 天")
    rp = cur.get("recentPlayCount30")
    if isinstance(rp, int):
        pct = min(100.0, rp / 650.0 * 100)
        bar = "#" * int(pct / 5) + "-" * (20 - int(pct / 5))
        print("  播放 %s / 650  [%s] %.1f%%" % (rp, bar, pct))
    nd = read_note_days()
    print("  图文笔记天数 %d / 4  %s" % (len(nd), ",".join(nd[-8:]) if nd else "（尚未记录）"))

    # ---- VIP 有效期 ----
    print("\n[权益] 当前黑胶 VIP")
    print("  到期: %s" % cur.get("vipExpireStr"))
    if cur.get("vipExpire"):
        left_h = (cur["vipExpire"] / 1000.0 - time.time()) / 3600.0
        print("  剩余 %.1f 小时（%.1f 天）" % (left_h, left_h / 24.0))
    print("  hasOpen=%s canOpen=%s taskStatus=%s hasFurtherTask=%s musicianType=%s"
          % (cur.get("hasOpen"), cur.get("canOpen"), cur.get("taskStatus"),
             cur.get("hasFurtherTask"), cur.get("musicianType")))

    # ---- 播放数据 ----
    print("\n[数据] 创作者中心")
    print("  总播放 %s | 粉丝播放 %s | 粉丝 %s | 作品 %s | 指数 %s"
          % (cur.get("playCount"), cur.get("fansPlayCount"), cur.get("totalFansCount"),
             cur.get("productionTotal"), cur.get("musicianLevelScore")))

    if old:
        print("\n--- 与上次对比（%s）---" % old.get("at"))
        for k in ("recentPlayCount30", "playCount", "totalPlayCount", "totalFansCount", "musicianLevelScore"):
            a, b = old.get(k), cur.get(k)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a != b:
                print("  %-22s %s -> %s  (%+d)" % (k, a, b, b - a))

    print("\n--- 近 %d 日播放趋势 ---" % days)
    for row in cur["trend"]:
        v = int(row.get("dataValue") or 0)
        print("  %s  %5d  %s" % (row.get("dateTime"), v, "#" * min(v, 60)))
    tot = sum(int(r.get("dataValue") or 0) for r in cur["trend"])
    print("  区间合计 %d 次" % tot)


if __name__ == "__main__":
    main()
