# -*- coding: utf-8 -*-
"""把一个「普通播放账号」加进互助池（用 MUSIC_U Cookie 导入，不用扫码）。

用法：
    python ncm_add_player.py --phone YOUR_PHONE --cookie "MUSIC_U=xxx; __csrf=yyy"
    python ncm_add_player.py --phone YOUR_PHONE --cookie-file cookie.txt [--nickname YOUR_NICK]

说明：
  - 只写 MUSIC_U 也能用（web 端登录态就靠它）；带上 __csrf 更稳。
  - 会自动创建浏览器 profile、写入持久 Cookie、并请求 /api/nuser/account/get 验证登录态。
  - 账号角色固定为 player：只做「本地互助听歌」，不跑签到/发动态。
"""
from __future__ import annotations

import argparse
import json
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
from app.browser.manager import run_with_context  # noqa: E402
from app.browser.helpers import fetch_session_user  # noqa: E402
from app.browser import selectors as S  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def parse_cookie(raw: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    for part in raw.replace("\n", ";").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if k:
                kv[k] = v
    return kv


def seed(profile_dir: str, kv: dict[str, str]) -> None:
    from playwright.sync_api import sync_playwright

    exp = time.time() + 30 * 86400
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=profile_dir, headless=True,
            viewport={"width": 1280, "height": 800}, user_agent=UA,
            locale="zh-CN", timezone_id="Asia/Shanghai",
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        page = ctx.new_page()
        page.goto("https://music.163.com/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1000)
        cookies = []
        for d in (".music.163.com", ".163.com"):
            cookies += [{"name": k, "value": v, "domain": d, "path": "/", "expires": exp}
                        for k, v in kv.items()]
        ctx.add_cookies(cookies)
        page.wait_for_timeout(400)
        ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phone", required=True)
    ap.add_argument("--cookie", default="")
    ap.add_argument("--cookie-file", default="")
    ap.add_argument("--nickname", default="")
    args = ap.parse_args()

    raw = args.cookie
    if not raw and args.cookie_file:
        raw = open(args.cookie_file, "r", encoding="utf-8").read()
    if not raw:
        print("缺少 --cookie 或 --cookie-file", file=sys.stderr)
        return 2

    kv = parse_cookie(raw)
    if "MUSIC_U" not in kv:
        print("Cookie 里没有 MUSIC_U，无法作为登录态", file=sys.stderr)
        return 3

    acc = repo.get_account_by_phone(args.phone)
    if acc:
        account_id = int(acc["id"])
        print(f"账号已存在 id={account_id}，仅刷新 Cookie")
        repo.update_account(account_id, account_role="player", enabled=1,
                            local_listen_enabled=1, password="cookie-import")
    else:
        account_id = repo.create_account(args.phone, "cookie-import", account_role="player")
        print(f"已创建播放账号 id={account_id}")

    acc = repo.get_account(account_id)
    prof = acc["profile_dir"]
    os.makedirs(prof, exist_ok=True)
    seed(prof, kv)
    print("Cookie 已写入 profile:", prof)

    with run_with_context(prof, account_id=account_id, label="验证登录态") as (context, page):
        uid, nick, err = fetch_session_user(page, S.MUSICIAN_HOME_URL)

    if uid:
        repo.update_account(account_id, uid=str(uid), nickname=nick, cookie_status="ok")
        print(f"验证成功：uid={uid} 昵称={nick or args.nickname}")
        return 0
    repo.update_account(account_id, cookie_status="invalid")
    print(f"验证失败：{err}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
