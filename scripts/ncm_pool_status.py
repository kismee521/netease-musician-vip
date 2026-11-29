# -*- coding: utf-8 -*-
"""本地互助听歌池状态：账号、今日帮助/被助次数、本月进度、配额与预测。"""
from __future__ import annotations

import sqlite3
import sys
from datetime import date, datetime

DB = r"D:\dsh\netease-musician-task\app\data\app.db"


def main() -> int:
    today = date.today().isoformat()
    month = today[:7]
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    settings = {r["key"]: r["value"] for r in cur.execute("select key,value from settings")}
    daily_max = int(settings.get("local_listen_daily_max") or 25)
    monthly_max = int(settings.get("local_listen_monthly_max") or 650)

    accounts = list(cur.execute(
        "select id,phone,nickname,account_role,enabled,cookie_status,"
        "local_listen_enabled,local_listen_item_id from accounts order by id"
    ))

    print("=" * 78)
    print(f"互助池状态  {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"配额：每账号每日 {daily_max} 次 / 每月 {monthly_max} 次；播放比例 {settings.get('local_listen_play_percent')}%")
    print("=" * 78)

    musicians = [a for a in accounts if a["account_role"] == "musician"]
    players = [a for a in accounts if a["account_role"] == "player"]

    print(f"\n【播放账号 players】共 {len(players)} 个")
    if not players:
        print("  （还没有。这是当前唯一的硬缺口）")
    total_remaining = 0
    for a in players:
        helped_today = cur.execute(
            "select count(*) c from local_listen_runs where listener_account_id=? and status='success' and date(created_at)=?",
            (a["id"], today),
        ).fetchone()["c"]
        helped_month = cur.execute(
            "select count(*) c from local_listen_runs where listener_account_id=? and status='success' and substr(created_at,1,7)=?",
            (a["id"], month),
        ).fetchone()["c"]
        remaining = min(daily_max - helped_today, monthly_max - helped_month)
        remaining = max(0, remaining)
        total_remaining += remaining
        print(f"  #{a['id']} {a['nickname'] or a['phone']}  状态={a['cookie_status']}  "
              f"今日已帮={helped_today}/{daily_max}  本月={helped_month}/{monthly_max}  今日剩余={remaining}")

    print(f"\n【音乐人 target】共 {len(musicians)} 个")
    for a in musicians:
        items = (a["local_listen_item_id"] or "").strip()
        recv_today = cur.execute(
            "select count(*) c from local_listen_runs where target_account_id=? and status='success' and date(created_at)=?",
            (a["id"], today),
        ).fetchone()["c"]
        recv_month = cur.execute(
            "select count(*) c from local_listen_runs where target_account_id=? and status='success' and substr(created_at,1,7)=?",
            (a["id"], month),
        ).fetchone()["c"]
        print(f"  #{a['id']} {a['nickname'] or a['phone']}  互助={'开' if a['local_listen_enabled'] else '关'}  "
              f"歌曲={items or '（未配置）'}  今日被听={recv_today}  本月被听={recv_month}")

    print("\n" + "-" * 78)
    if players:
        days_left = max(1, (date(date.today().year + (1 if date.today().month == 12 else 0),
                                  1 if date.today().month == 12 else date.today().month + 1, 1) - date.today()).days)
        print(f"本月剩余 {days_left} 天，池子今日还能贡献 {total_remaining} 次，"
              f"满打满算本月上限 {total_remaining + sum(0 for _ in players)} 次（按今日剩余粗算）。")
        need = 650
        print(f"离 650 还差 {max(0, need - sum(r['c'] for r in cur.execute(
            'select count(*) c from local_listen_runs where status=\'success\' and substr(created_at,1,7)=?', (month,))))} 次"
              f"（本月已累计被听 {sum(r['c'] for r in cur.execute('select count(*) c from local_listen_runs where target_account_id in (select id from accounts where account_role=\'musician\') and status=\'success\' and substr(created_at,1,7)=?', (month,)))} 次）。")
        print(f"按每人每日 {daily_max} 次算，本月内凑够 650 需要约 {max(1, -(-650 // daily_max))} 个播放账号·天。")
    else:
        print("没有播放账号，池子无法产生任何一次帮助播放。")
    print("=" * 78)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
