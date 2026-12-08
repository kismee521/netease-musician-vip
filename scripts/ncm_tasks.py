# -*- coding: utf-8 -*-
"""ncm_tasks.py — 网易云音乐人每日任务自动完成（Python 移植版）

移植自 github.com/XiaoMengXinX/Fuck163MusicTasks（Go）+ Music163Api-Go（eapi 客户端）。
原项目做的事：
  1. 用户每日签到（安卓端 + web/PC 各一次）
  2. 音乐人中心签到
  3. 拉每日/周任务列表，status==20 的自动领云豆
  4. 对可自动化的任务（分享/动态/评论/私信/mlog/主创说/云圈）自动跑一遍再领豆
  5. 可选：领 VIP 成长值任务奖励

用法：
  python ncm_tasks.py              跑全部（签到 + 领豆 + 自动任务）
  python ncm_tasks.py --check      只读：账号/云豆/任务清单，不动任何东西
  python ncm_tasks.py --no-auto    只签到 + 领已完成的豆，不自动做任务
  python ncm_tasks.py --vip        额外领 VIP 成长值任务奖励

注意：本脚本不做「刷播放」。原项目也没有这个能力，网易按账号去重，自播不计。
"""
import json
import os
import random
import sys
import time
import uuid

HERE = r"D:\dsh"
sys.path.insert(0, HERE)
import ncm_eapi as ea
import ncm_play_boost3 as nb

# ------------------------------------------------------------------ 配置

CFG_FILE = os.path.join(HERE, "ncm_config.json")
LOG_FILE = os.path.join(HERE, "ncm_tasks.log")

# 发动态/评论/私信用的文案池（至少两条，随机选）
CONTENT = [
    "夜里写歌的时候，窗外正好起风了。",
    "这首歌副歌那句，录了十七遍才满意。",
    "谢谢每一个把歌听完的人，真的。",
    "把没说完的话都放进旋律里了。",
    "今天也在改和声，慢一点没关系。",
]

# 回复评论用：挑自己歌下的评论去回复
REPLY_SONG_ID = 0      # 设为你要互动的歌曲 ID
MLOG_PIC = os.path.join(HERE, "ncm_song", "cover_sumingjie.png")
MLOG_SONG_IDS = [3466879269, 3466826030, 3466905715]


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def lag(lo=30, hi=90, why=""):
    s = random.randint(lo, hi)
    log("延时 %ds%s" % (s, (" " + why) if why else ""))
    time.sleep(s)


# ------------------------------------------------------------------ 任务实现

def do_user_sign():
    """0=安卓端（网易已下线，返回「功能暂不支持」）1=web/PC 端"""
    for t, name in ((1, "web/PC"), (0, "Android")):
        r = ea.user_sign(t)
        code = r.get("code")
        msg = r.get("msg") or r.get("message") or ""
        if code == 200:
            pt = (r.get("data") or {}).get("point")
            if pt:
                log("用户签到成功 (%s) 经验+%s" % (name, pt))
            else:
                log("用户签到 (%s): %s" % (name, msg or "无经验返回"))
        elif code == -2:
            log("用户签到 (%s): 今日已签" % name)
        else:
            log("用户签到 (%s): code=%s %s" % (name, code, msg))


def do_musician_sign():
    r = ea.musician_sign()
    if r.get("code") == 200:
        log("音乐人中心签到成功")
    else:
        log("音乐人中心签到: %s %s" % (r.get("code"), r.get("message")))


def cloudbean():
    r = ea.cloudbean_num()
    d = r.get("data") or {}
    return d.get("cloudBean"), d


def collect_tasks():
    """返回 (daily_list, weekly_list)"""
    d = (ea.daily_tasks().get("data") or {}).get("list") or []
    w = (ea.weekly_tasks().get("data") or {}).get("list") or []
    return d, w


def claim_ready(tasks):
    """status==20 表示已完成待领取；周任务看 userStageTargetList"""
    n = 0
    for t in tasks:
        st = t.get("status")
        stages = t.get("userStageTargetList") or []
        if st == 20 and t.get("userMissionId"):
            r = ea.obtain_cloudbean(t["userMissionId"], t.get("period") or 1)
            if r.get("code") == 200:
                log("领取「%s」云豆 +%s" % ((t.get("description") or t.get("name"))[:24], t.get("rewardWorth")))
                n += 1
            else:
                log("领取「%s」失败: %s" % ((t.get("description") or t.get("name"))[:24], r.get("message")))
        for s in stages:
            if s.get("status") == 20 and s.get("userMissionId"):
                r = ea.obtain_cloudbean(s["userMissionId"], t.get("period") or 1)
                if r.get("code") == 200:
                    log("领取「%s」阶段奖励 +%s" % ((t.get("description") or "")[:24], s.get("worth")))
                    n += 1
                else:
                    log("领取阶段奖励失败: %s" % r.get("message"))
    return n


# ---- 自动任务：分享歌曲 ----

def task_share(song_id):
    r = ea.eapi("/api/music/songshare/share/property", {"songId": song_id})
    if r.get("code") == 200:
        log("分享歌曲成功 id=%s" % song_id)
    else:
        log("分享歌曲失败: %s %s" % (r.get("code"), r.get("message")))
    r2 = ea.eapi("/api/share/friends/resource",
                 {"id": song_id, "type": "song", "msg": random.choice(CONTENT)})
    if r2.get("code") == 200:
        ev = ((r2.get("data") or {}).get("event") or {}).get("id")
        log("发送歌曲分享动态成功 event=%s" % ev)
        if ev:
            time.sleep(random.randint(30, 90))
            d = ea.eapi("/api/event/delete", {"id": str(ev)})
            log("删除动态 %s: %s" % (ev, "OK" if d.get("code") == 200 else d.get("message")))
    else:
        log("发送分享动态失败: %s %s" % (r2.get("code"), r2.get("message")))


# ---- 自动任务：发动态 ----

def task_event():
    body = {
        "msg": random.choice(CONTENT),
        "type": "noresource",
        "uuid": uuid.uuid4().hex,
        "pics": "[]",
        "addComment": "false",
    }
    r = ea.eapi("/api/share/friends/resource", body)
    if r.get("code") == 200:
        ev = ((r.get("data") or {}).get("event") or {}).get("id")
        log("发送动态成功 event=%s" % ev)
        if ev:
            time.sleep(random.randint(30, 90))
            d = ea.eapi("/api/event/delete", {"id": str(ev)})
            log("删除动态 %s: %s" % (ev, "OK" if d.get("code") == 200 else d.get("message")))
    else:
        log("发送动态失败: %s %s" % (r.get("code"), r.get("message")))


# ---- 自动任务：回复评论 / 主创说 ----

def _thread(res_type, res_id):
    return "%s_%d" % (res_type, res_id)


def task_comment(song_id):
    """在自己歌下找一条别人的评论回复，再删掉回复"""
    g = ea.eapi("/api/v2/resource/comments", {
        "cursor": 0, "pageNo": 1, "pageSize": 20, "showInner": False,
        "sortType": 3, "threadId": _thread("R_SO_4", song_id)})
    comments = ((g.get("data") or {}).get("comments") or [])
    target = None
    for c in comments:
        u = (c.get("user") or {})
        if u.get("userId") and u.get("userId") != 0:
            target = c
            break
    if not target:
        log("目标歌曲下暂无可回复的他人评论，跳过评论任务")
        return
    cid = target.get("commentId")
    msg = random.choice(CONTENT)
    r = ea.eapi("/api/v1/resource/comments/reply", {
        "forwardEvent": "0", "threadId": _thread("R_SO_4", song_id),
        "commentId": str(cid), "content": msg})
    if r.get("code") != 200:
        log("回复评论失败: %s %s" % (r.get("code"), r.get("message")))
        return
    new_id = ((r.get("data") or {}).get("comment") or {}).get("commentId")
    log("回复评论成功 commentId=%s 内容=%s" % (new_id, msg[:20]))
    time.sleep(random.randint(30, 90))
    d = ea.eapi("/api/resource/comments/delete", {
        "forwardEvent": "0", "threadId": _thread("R_SO_4", song_id),
        "commentId": str(new_id), "content": ""})
    log("删除回复: %s" % ("OK" if d.get("code") == 200 else d.get("message")))


def task_zhuchuangshuo(song_id):
    """主创说：在自己歌下发一条评论再删"""
    msg = random.choice(CONTENT)
    r = ea.eapi("/api/v1/resource/comments/add", {
        "forwardEvent": "0", "threadId": _thread("R_SO_4", song_id),
        "commentId": "0", "content": msg})
    if r.get("code") != 200:
        log("主创说发送失败: %s %s" % (r.get("code"), r.get("message")))
        return
    cid = ((r.get("data") or {}).get("comment") or {}).get("commentId")
    log("主创说发送成功 commentId=%s" % cid)
    time.sleep(random.randint(30, 90))
    d = ea.eapi("/api/resource/comments/delete", {
        "forwardEvent": "0", "threadId": _thread("R_SO_4", song_id),
        "commentId": str(cid), "content": ""})
    log("删除主创说: %s" % ("OK" if d.get("code") == 200 else d.get("message")))


# ---- 自动任务：私信 ----

def task_msg(user_ids):
    if not user_ids:
        log("未配置私信对象 userID，跳过私信任务")
        return
    uid = random.choice(user_ids)
    r = ea.eapi("/api/msg/private/send",
                {"userIds": json.dumps([uid]), "msg": random.choice(CONTENT), "type": "text"})
    if r.get("code") == 200:
        log("发送私信成功 -> %s" % uid)
    else:
        log("发送私信失败 -> %s: %s %s" % (uid, r.get("code"), r.get("message")))


# ---- 自动任务：云圈 ----

def task_circle():
    hp = ea.eapi("/api/personal/home/page/artist", {"artistId": int(os.environ.get("ARTIST_ID", "0"))})
    cid = None
    for b in ((hp.get("data") or {}).get("blocks") or []):
        if b.get("code") == "PERSONAL_MY_CIRCLE":
            for cr in (b.get("creatives") or []):
                for r in (cr.get("resources") or []):
                    if r.get("resourceType") == "CIRCLE" and r.get("resourceId"):
                        cid = r["resourceId"]
                        break
    if not cid:
        log("未找到云圈 ID，跳过云圈任务")
        return
    r = ea.eapi("/api/circle/get", {"circleId": cid})
    log("访问云圈 %s: %s" % (cid, "OK" if r.get("code") == 200 else r.get("message")))


# ---- 自动任务：浏览天音官网（status=0 的每日抽奖任务，纯 GET 即可）----

def task_tianyin():
    import urllib.request
    try:
        req = urllib.request.Request("https://tianyin.music.163.com",
                                     headers={"User-Agent": "Mozilla/5.0"})
        urllib.request.urlopen(req, timeout=15).read()
        log("浏览天音官网 OK")
    except Exception as e:
        log("浏览天音官网失败: %r" % (e,))


# ---- VIP 成长值 ----

def task_vip():
    vi = ea.vip_info()
    lvl = ((vi.get("data") or {}).get("redVipLevel") or 0)
    log("VIP 等级 %s" % lvl)
    if not lvl:
        log("无 VIP 权限，跳过成长值任务")
        return
    r = ea.vip_task_reward_all()
    log("领取 VIP 成长值任务奖励: %s" % (r.get("code"),))


# ------------------------------------------------------------------ 主流程

def main():
    argv = sys.argv[1:]
    check_only = "--check" in argv
    no_auto = "--no-auto" in argv
    do_vip = "--vip" in argv

    raw, cookies, _ = nb.load_config()
    ea.set_cookie(cookies[0])

    ls = ea.eapi("/api/w/nuser/account/get") or {}
    data = ls.get("data") or {}
    prof = data.get("profile") or ls.get("profile") or {}
    nick = prof.get("nickname") or (data.get("profile") or {}).get("nickname")
    uid = prof.get("userId") or (ls.get("account") or {}).get("id") or data.get("userId")
    if not nick:
        log("登录状态异常: %s" % json.dumps(ls, ensure_ascii=False)[:300])
        return
    log("账号: %s (uid=%s)" % (nick, uid))

    bean, bd = cloudbean()
    log("当前云豆: %s | 今日已签到(音乐人): %s" % (bean, bd.get("signed")))

    daily, weekly = collect_tasks()
    log("每日任务 %d 条 / 周任务 %d 条" % (len(daily), len(weekly)))
    for t in daily + weekly:
        nm = (t.get("description") or t.get("name") or "")[:26]
        log("   [status=%s] %s" % (t.get("status"), nm))

    if check_only:
        return

    do_user_sign()
    do_musician_sign()
    time.sleep(5)

    n = claim_ready(collect_tasks()[0]) + claim_ready(collect_tasks()[1])
    if n:
        time.sleep(10)
        log("领取后云豆: %s" % (cloudbean()[0],))

    if no_auto:
        log("--no-auto：跳过自动任务")
        if do_vip:
            task_vip()
        return

    # 自动任务：按未完成任务名匹配
    daily, weekly = collect_tasks()
    todo = []
    for t in daily + weekly:
        if t.get("status") == 100:
            continue
        nm = (t.get("description") or t.get("name") or "")
        todo.append(nm)
    log("待做任务: %s" % (todo or "无"))

    did = set()
    for nm in todo:
        low = nm.lower()
        if "分享" in nm and "share" not in did:
            task_share(REPLY_SONG_ID); did.add("share"); lag()
        elif "动态" in nm and "event" not in did:
            task_event(); did.add("event"); lag()
        elif "评论" in nm and "comment" not in did:
            task_comment(REPLY_SONG_ID); did.add("comment"); lag()
        elif "主创说" in nm and "zcs" not in did:
            task_zhuchuangshuo(REPLY_SONG_ID); did.add("zcs"); lag()
        elif "私信" in nm and "msg" not in did:
            task_msg([]); did.add("msg"); lag()
        elif "云圈" in nm and "circle" not in did:
            task_circle(); did.add("circle"); lag()
        elif "天音" in nm and "tianyin" not in did:
            task_tianyin(); did.add("tianyin"); lag()

    log("自动任务跑完，重新检查并领豆...")
    time.sleep(10)
    m = claim_ready(collect_tasks()[0]) + claim_ready(collect_tasks()[1])
    log("本轮共领取 %d 项奖励，当前云豆 %s" % (n + m, cloudbean()[0]))

    if do_vip:
        task_vip()


if __name__ == "__main__":
    main()
