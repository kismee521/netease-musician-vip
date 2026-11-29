# -*- coding: utf-8 -*-
"""手动触发一轮「本地互助听歌」：按顺序把每个播放账号跑到当日/当月上限。

用法：
    python ncm_pool_run.py                 # 全部启用的播放账号
    python ncm_pool_run.py --id 2 --limit 3  # 只跑某个账号，最多 3 首（验证用）
"""
from __future__ import annotations

import argparse
import os
import sys
import time

ROOT = r"D:\dsh\netease-musician-task"
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("APP_DATA_DIR", os.path.join(ROOT, "app", "data"))

from app.db import init_db  # noqa: E402

init_db()

from app import repository as repo  # noqa: E402
from app import runner  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="只跑 N 首（验证用，0=跑到上限）")
    args = ap.parse_args()

    if args.id:
        targets = [repo.get_account(args.id)]
        targets = [t for t in targets if t]
    else:
        targets = [a for a in repo.list_accounts() if a["account_role"] == "player" and a["enabled"]]

    if not targets:
        print("没有可用的播放账号。先用 ncm_add_player.py 或网页端加号。")
        return 1

    print(f"待跑播放账号 {len(targets)} 个")
    for acc in targets:
        aid = int(acc["id"])
        print(f"\n=== #{aid} {acc.get('nickname') or acc.get('phone')} ===", flush=True)
        t0 = time.time()
        if args.limit:
            result = runner.run_local_listen_batch(aid, args.limit)
        else:
            result = runner.run_local_listen_to_limit(aid)
        print(json_dumps(result), flush=True)
        print(f"耗时 {time.time() - t0:.0f}s", flush=True)
        print(f"今日已帮 {repo.count_local_listen_successes(aid, period='today')} 次 / "
              f"本月 {repo.count_local_listen_successes(aid, period='month')} 次", flush=True)
    return 0


def json_dumps(obj) -> str:
    import json
    try:
        return json.dumps(obj, ensure_ascii=False)[:800]
    except Exception:  # noqa: BLE001
        return str(obj)[:800]


if __name__ == "__main__":
    sys.exit(main())
