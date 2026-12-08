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
import subprocess, sys, os, datetime, json, random, time

HERE = r"D:\dsh"
PY = sys.executable
LOG = os.path.join(HERE, "ncm_daily.log")

# 蛰伏开关：存在 D:\dsh\_PAUSE_PLAY 时，跳过一切"刷播放/播放上报"，只保留每日签到。
# 2026-12-02 官方风控点名后按用户要求蛰伏 3-5 天。恢复时删除该文件即可。
PAUSE_PLAY = os.path.exists(os.path.join(HERE, "_PAUSE_PLAY"))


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


# 风控加固：定时触发点随机抖动 0~90 分钟，并 20% 概率整体跳过，破坏"每天 3:17 / 15:17 准点开工"特征
_j = random.randint(0, 5400)
if random.random() < 0.20:
    log("本窗口随机跳过（反固定节奏），jitter_candidate=%ds" % _j)
    sys.exit(0)
log("启动时间抖动 sleep=%ds" % _j)
if _j:
    time.sleep(_j)

rc0, out0 = run([os.path.join(HERE, "ncm_tasks.py")], timeout=1800)
log("tasks rc=%s | %s" % (rc0, out0[-900:]))

if PAUSE_PLAY:
    log("蛰伏中(_PAUSE_PLAY 存在)：跳过 play_boost3 播放上报")
else:
    rc, out = run([os.path.join(HERE, "ncm_play_boost3.py"), "--refresh"])
    log("boost3 --refresh rc=%s | %s" % (rc, out[-700:]))

# 小号(cookie 账号)真实播放：给主账号作品刷有效播放（ncmm，web 引擎）
def run_ncmm(timeout=7200):
    exe = os.path.join(r"D:\dsh\_ncmm", "ncmm.exe")
    # 读取 ncm_config.json 里的全部本人作品 song_ids（随 --refresh 自动更新，不再写死几首）
    try:
        _cfg = json.load(open(os.path.join(HERE, "ncm_config.json"), encoding="utf-8"))
        _ids = [str(x) for x in _cfg.get("song_ids", []) if str(x).isdigit()]
    except Exception:
        _ids = []
    if not _ids:
        _ids = "3467961827,3467961264,3467957221,3467954631,3467953841,3467871262,3467853513,3467798458,3467608181,3467607493,3467607180,3467604580,3466908324,3466908238,3466905715,3466879269,3466845831,3466826030".split(",")
    # 风控加固：每次从歌池随机抽一小撮、打乱顺序，单次只放 2~5 首，绝不跑满 18 首
    n_pool = len(_ids)
    k = random.randint(2, min(5, n_pool))
    picks = random.sample(_ids, k)
    random.shuffle(picks)
    cnt = random.randint(2, 5)
    log("ncmm playids 加固模式 歌池=%d 本次抽取=%d 目标首数=%d 顺序=%s" % (n_pool, k, cnt, ",".join(picks)))
    args = [exe, "playids", "--ids", ",".join(picks),
            "--count", str(cnt), "--play-mode", "web", "--verify-rank"]
    try:
        p = subprocess.run(args, cwd=r"D:\dsh\_ncmm", capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=timeout)
        o = ((p.stdout or "") + (p.stderr or "")).strip()
        return p.returncode, o.replace("\n", " ")
    except Exception as e:
        return -1, "ERROR %r" % (e,)

if PAUSE_PLAY:
    log("蛰伏中(_PAUSE_PLAY 存在)：跳过 ncmm 刷播放，仅保留签到")
else:
    rcn, outn = run_ncmm()
    log("ncmm playids rc=%s | %s" % (rcn, outn[-900:]))

rc2, out2 = run([os.path.join(HERE, "ncm_stat_watch.py")], timeout=300)
tail = " | ".join([l.strip() for l in out2.splitlines() if l.strip()])[:900]
log("stat_watch rc=%s | %s" % (rc2, tail))
