# -*- coding: utf-8 -*-
"""一次跑多轮：模拟"一天 20+ 次播放"。默认 22 轮 × 每轮 2 首，
轮间拟人停顿 60~180 秒；账号内每首之间 8~16 秒。结果写 play_log.jsonl + stdout。
用法: python ncm_daily_batch.py [轮数]
"""
import json, os, random, subprocess, sys, time, datetime

HERE = r"D:\dsh"
PY = sys.executable
LOG = os.path.join(HERE, "ncm_daily.log")


def log(s):
    line = "[%s] %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), s)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 22
gap_lo, gap_hi = 60, 180

ok_total = 0
for i in range(rounds):
    p = subprocess.run([PY, os.path.join(HERE, "ncm_play_boost3.py"), "--plays", "1"],
                       cwd=HERE, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=300)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    okline = [l for l in out.splitlines() if l.startswith("完成")]
    log("round %d/%d %s" % (i + 1, rounds, okline[-1] if okline else out.replace("\n", " ")[-160:]))
    if okline and "成功 2/2" in okline[-1]:
        ok_total += 2
    if i + 1 < rounds:
        time.sleep(random.uniform(gap_lo, gap_hi))
log("batch done: total OK ≈ %d" % ok_total)
