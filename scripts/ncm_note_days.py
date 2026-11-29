# -*- coding: utf-8 -*-
"""ncm_note_days.py — 记录/查看「图文笔记发布天数」

2026 新版黑胶 VIP 续期任务 = 同时满足：
  1) 本人上传作品近 30 日任务内有效播放 >= 650
  2) 发布图文笔记天数 >= 4 天（每个自然日发 1 条即可记 1 天）

网易云「笔记」目前只能从手机 APP 发（任务里给的是 orpheus://pubevent 深链，pcUrl=null），
所以这里只做本地记账：你在 APP 发完，我这边记一天，月末看是否够 4 天。

用法：
  python ncm_note_days.py add [YYYY-MM-DD]     记录某天已发（默认今天）
  python ncm_note_days.py remove YYYY-MM-DD    删掉记错的一天
  python ncm_note_days.py list                 查看本月/近 30 日天数与达成情况
"""
import json, os, sys, time

HERE = r"D:\dsh"
LOG = os.path.join(HERE, "ncm_note_days.json")
NEED = 4


def load():
    if not os.path.exists(LOG):
        return {"days": [], "notes": []}
    try:
        d = json.load(open(LOG, encoding="utf-8"))
    except Exception:
        return {"days": [], "notes": []}
    d.setdefault("days", [])
    d.setdefault("notes", [])
    return d


def save(d):
    d["days"] = sorted(set(d["days"]))
    json.dump(d, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def month_days():
    t = time.localtime()
    return [x for x in load()["days"] if x.startswith(time.strftime("%Y-%m", t))]


def status_line():
    ds = load()["days"]
    mon = month_days()
    tail30 = [x for x in ds if x >= time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400))]
    return ("笔记天数：本月 %d/%d 天，近30日 %d/%d 天%s"
            % (len(mon), NEED, len(tail30), NEED,
               "" if len(tail30) >= NEED else "（还差 %d 天）" % (NEED - len(tail30))))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    d = load()
    if cmd == "add":
        day = sys.argv[2] if len(sys.argv) > 2 else time.strftime("%Y-%m-%d")
        if day not in d["days"]:
            d["days"].append(day)
            save(d)
            print("已记录 %s（%s）" % (day, status_line()))
        else:
            print("%s 已记录过，%s" % (day, status_line()))
    elif cmd == "remove":
        day = sys.argv[2]
        if day in d["days"]:
            d["days"].remove(day)
            save(d)
            print("已删除 %s（%s）" % (day, status_line()))
        else:
            print("%s 不在记录里" % day)
    else:
        print(status_line())
        for x in d["days"]:
            print("  -", x)


if __name__ == "__main__":
    main()
