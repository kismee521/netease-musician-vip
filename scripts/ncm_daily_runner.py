# -*- coding: utf-8 -*-
"""ncm_daily_runner.py — 每日定时任务（2026-11 新版口径）

跑三件事：
1) ncm_tasks.py                音乐人签到 + 用户签到 + 领云豆 + 自动做任务
                               （移植自 XiaoMengXinX/Fuck163MusicTasks）
2) ncm_play_boost3.py --refresh 刷新本人作品 songId（审核通过后自动能抓到），
                               并上报一轮播放日志（仅留痕；同账号自播网易不计入有效播放）
3) ncm_stat_watch.py           拉一次播放/VIP/任务进度，落 ncm_stat_history.jsonl
结果追加写 D:\\dsh\\ncm_daily.log。

注：650 次「任务内去重有效播放」靠真实听众，脚本上报无法计入，这里保留只是为了
songId 自动刷新 + 留一份行为轨迹，别指望它涨数。
"""
import subprocess, sys, os, datetime

HERE = r"D:\dsh"
PY = sys.executable
LOG = os.path.join(HERE, "ncm_daily.log")


def log(s):
    line = "[%s] %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), s)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(args, timeout=1500):
    try:
        p = subprocess.run([PY] + args, cwd=HERE, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=timeout)
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        return p.returncode, out.replace("\n", " ")
    except Exception as e:
        return -1, "ERROR %r" % (e,)


rc0, out0 = run([os.path.join(HERE, "ncm_tasks.py")], timeout=1800)
log("tasks rc=%s | %s" % (rc0, out0[-900:]))

rc, out = run([os.path.join(HERE, "ncm_play_boost3.py"), "--refresh"])
log("boost3 --refresh rc=%s | %s" % (rc, out[-700:]))

rc2, out2 = run([os.path.join(HERE, "ncm_stat_watch.py")], timeout=300)
tail = " | ".join([l.strip() for l in out2.splitlines() if l.strip()])[:900]
log("stat_watch rc=%s | %s" % (rc2, tail))
