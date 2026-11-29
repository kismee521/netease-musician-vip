#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_netease_tasks.py — 一键给 netease-musician-task 打「播放补丁」

背景
----
上游 XingHehy/netease-musician-task 的本地互助听歌在网页版上**一首歌都播不动**，
根因在 ``app/browser/tasks.py`` 的两个函数：

1. ``_read_playback_state`` 先读 ``window.player.getPosition()``，但网易云网页版的
   ``window.player`` 只是桩对象（没有 getPosition/getDuration），页面里也没有
   ``<audio>``，于是永远读到 ``dur=0``，判定「未找到可用的播放按钮」。
2. ``_click_play_controls`` 只在主 frame 找 ``.u-btni-play``，且用 ``locator.click()``
   会抛 ``Element is outside of the viewport``；实际播放按钮在 ``#g_iframe`` 里。

本脚本把这两个函数整体替换成实测可用的版本（逐 frame evaluate + 原生 el.click()，
进度改读底部播放条 ``.m-playbar .time`` 的 "mm:ss / mm:ss" 文本）。

用法
----
    python patch_netease_tasks.py                 # 在当前目录找 app/browser/tasks.py
    python patch_netease_tasks.py --repo D:\\path\\to\\netease-musician-task
    python patch_netease_tasks.py --check         # 只看状态，不写文件
    python patch_netease_tasks.py --force         # 已打过也强制重打
    python patch_netease_tasks.py --no-deps       # 不动 requirements.txt

特性
----
* 幂等：打过补丁的文件会留 MARKER，重复执行直接跳过
* 备份：改写前生成 ``tasks.py.bak.<时间戳>``
* 自检：改完用 ``py_compile`` 编译一遍，失败自动回滚
* 零依赖：只用标准库
"""

from __future__ import annotations

import argparse
import py_compile
import re
import shutil
import sys
import time
from pathlib import Path

MARKER = "# [patched:playback-state-v1]"

TARGET_REL = Path("app") / "browser" / "tasks.py"

# --------------------------------------------------------------------------- #
# 替换用的两个函数（原文照抄，勿改缩进）
# --------------------------------------------------------------------------- #
NEW_READ_FUNC = r'''# [patched:playback-state-v1]
def _read_playback_state(page: Page) -> dict[str, float | str]:
    """从主页面或 iframe 中读取播放器进度，单位统一为毫秒。

    实测（2026-11-29）网页版播放器：window.player 只是桩对象（无 getPosition/getDuration），
    页面里也没有 <audio> 元素，唯一可靠来源是底部播放条的 "mm:ss / mm:ss" 文本。
    因此优先读文本，再退回 player API / audio。
    """
    dom_script = """
        () => {
            const toMs = (value) => {
                const parts = String(value || '').trim().split(':').map(Number);
                if (parts.length !== 2 || parts.some(Number.isNaN)) return 0;
                return (parts[0] * 60 + parts[1]) * 1000;
            };
            for (const node of document.querySelectorAll('.m-playbar .time, .g-btmbar .time, .m-pbar .time')) {
                const text = (node.innerText || node.textContent || '').trim();
                const match = text.match(/(\\d{1,3}:\\d{2})\\s*\\/\\s*(\\d{1,3}:\\d{2})/);
                if (match) return {cur: toMs(match[1]), dur: toMs(match[2]), state: ''};
            }
            return {cur: 0, dur: 0, state: ''};
        }
    """
    for frame in page.frames:
        try:
            state = frame.evaluate(dom_script)
            if state and float(state.get("dur", 0)) > 0:
                return state
        except Exception:
            continue

    script = """
        () => {
            const p = window.player;
            try {
                if (p && typeof p.getDuration === 'function' && p.getDuration() > 0) {
                    let cur = Number(p.getPosition ? p.getPosition() : 0);
                    let dur = Number(p.getDuration());
                    if (dur < 10000) { cur *= 1000; dur *= 1000; }
                    return {cur, dur, state: String(p.getState ? p.getState() : '')};
                }
            } catch (e) {}
            const audio = document.querySelector('audio');
            if (!audio) return {cur: 0, dur: 0, state: ''};
            return {
                cur: Number.isFinite(audio.currentTime) ? Math.max(0, audio.currentTime * 1000) : 0,
                dur: Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration * 1000 : 0,
                state: audio.paused ? 'paused' : 'playing',
            };
        }
    """
    for frame in page.frames:
        try:
            state = frame.evaluate(script)
            if state and (float(state.get("dur", 0)) > 0 or state.get("state")):
                return state
        except Exception:
            continue
    return {"cur": 0, "dur": 0, "state": ""}


'''

NEW_CLICK_FUNC = r'''# [patched:playback-state-v1]
def _click_play_controls(page: Page, *, force: bool = False) -> bool:
    """点播放。

    实测：歌曲页真正的播放按钮在 #g_iframe 里（a[data-res-action="play"]），
    而且底部播放条常被定位到视口外（Playwright 的 locator.click 会报
    "Element is outside of the viewport"）。所以这里用 frame 逐个 evaluate
    + 原生 el.click()，绕开可见性/视口限制。
    """
    state = _read_playback_state(page)
    cur, dur = float(state.get("cur", 0)), float(state.get("dur", 0))
    if not force and dur > 0 and cur > 0 and state.get("state") != "paused":
        return False

    # 首次启动优先点 iframe 里的歌曲播放按钮；续播优先用底部播放条（避免从头开始）
    groups = [
        ['a[data-res-action="play"]', ".u-btni-play", ".u-btni-addply"],
        [".m-playbar .ply", ".g-btmbar .ply", "#playall", ".u-btn2-2"],
    ]
    if not force:
        groups.reverse()

    click_js = """
        (sel) => {
            const list = Array.from(document.querySelectorAll(sel));
            const el = list.find(x => x.getClientRects().length > 0) || list[0];
            if (!el) return false;
            if (el.classList && el.classList.contains('u-btni-play-dis')) return false;
            el.click();
            return true;
        }
    """
    for group in groups:
        for selector in group:
            for frame in page.frames:
                try:
                    if frame.evaluate(click_js, selector):
                        return True
                except Exception:
                    continue
    return False


'''

REPLACEMENTS = {
    "_read_playback_state": NEW_READ_FUNC,
    "_click_play_controls": NEW_CLICK_FUNC,
}

DEF_RE = re.compile(r"^def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.MULTILINE)
# 顶层块边界：顶格 def / class / 注释分隔线
BOUND_RE = re.compile(r"^(?:def\s|class\s|# -{3,})", re.MULTILINE)


def find_function_span(src: str, name: str) -> tuple[int, int] | None:
    """返回顶层函数 name 在源码中的 [start, end) 位置。

    end 取下一个顶层块（def / class / 分隔注释）的起点，因此函数尾部的空行
    会一并被替换掉，替换文本自己带 ``\\n\\n`` 分隔，不会累积空行。
    """
    m = re.search(r"^def\s+%s\s*\(" % re.escape(name), src, re.MULTILINE)
    if not m:
        return None
    nxt = BOUND_RE.search(src, m.end())
    end = nxt.start() if nxt else len(src)
    return m.start(), end


def _read_source(path: Path) -> tuple[str, bool]:
    """读源码，统一成 \\n；返回 (文本, 原始是否为 CRLF)。"""
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def _write_source(path: Path, src: str, crlf: bool) -> None:
    """按原始换行风格写回（避免整文件行尾被改掉，diff 更干净）。"""
    out = src.replace("\n", "\r\n") if crlf else src
    path.write_bytes(out.encode("utf-8"))


def status(path: Path) -> dict:
    src, _ = _read_source(path)
    names = set(DEF_RE.findall(src))
    return {
        "exists": True,
        "patched": MARKER in src,
        "has_read": "_read_playback_state" in names,
        "has_click": "_click_play_controls" in names,
        "size": len(src.encode("utf-8")),
    }


def patch_tasks_file(path: Path, force: bool = False) -> int:
    info = status(path)
    if info["patched"] and not force:
        print(f"[=] 已打过补丁，跳过：{path}")
        return 0
    if not (info["has_read"] and info["has_click"]):
        print(f"[!] 没找到目标函数（_read_playback_state / _click_play_controls）：{path}")
        print("    上游可能改过结构，请人工检查。")
        return 2

    src, crlf = _read_source(path)
    backup = path.with_suffix(path.suffix + ".bak." + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    print(f"[+] 备份：{backup.name}（原文件换行：{'CRLF' if crlf else 'LF'}）")

    for name, new_text in REPLACEMENTS.items():
        span = find_function_span(src, name)
        if span is None:
            print(f"[!] 定位失败：{name}")
            return 2
        start, end = span
        src = src[:start] + new_text + src[end:]
        print(f"[+] 已替换：{name}")

    _write_source(path, src, crlf)

    try:
        py_compile.compile(str(path), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(backup, path)
        print(f"[x] 语法检查失败，已回滚：{exc}")
        return 3

    after = status(path)
    if not after["patched"]:
        print("[x] 校验失败：补丁标记未写入")
        return 3
    print(f"[✓] 补丁完成，语法检查通过（{after['size']} 字节）")
    return 0


def patch_requirements(req: Path) -> int:
    if not req.exists():
        print("[=] 没有 requirements.txt，跳过依赖修正")
        return 0
    text, crlf = _read_source(req)
    if "ddddocr==1.5.6" not in text:
        print("[=] requirements.txt 无需修改")
        return 0
    text = text.replace("ddddocr==1.5.6", "ddddocr==1.6.1")
    _write_source(req, text, crlf)
    print("[+] requirements.txt: ddddocr 1.5.6 -> 1.6.1（1.5.6 要求 Python<3.13）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="给 netease-musician-task 打播放补丁")
    ap.add_argument("--repo", default=".", help="项目根目录（含 app/browser/tasks.py）")
    ap.add_argument("--check", action="store_true", help="只检查状态，不写文件")
    ap.add_argument("--force", action="store_true", help="已打过补丁也强制重打")
    ap.add_argument("--no-deps", action="store_true", help="不修改 requirements.txt")
    args = ap.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    target = repo / TARGET_REL
    print(f"[*] 目标：{target}")
    if not target.exists():
        print("[x] 找不到 app/browser/tasks.py，请用 --repo 指定项目根目录")
        return 1

    if args.check:
        info = status(target)
        print(f"    已打补丁：{info['patched']}")
        print(f"    函数齐全：{info['has_read'] and info['has_click']}")
        print(f"    文件大小：{info['size']} 字节")
        return 0

    rc = patch_tasks_file(target, force=args.force)
    if rc != 0:
        return rc

    if not args.no_deps:
        patch_requirements(repo / "requirements.txt")

    print("\n下一步：")
    print("  python -m pip install -r requirements.txt")
    print("  python -m playwright install chromium")
    print("  uvicorn app.main:app --host 0.0.0.0 --port 8000")
    return 0


if __name__ == "__main__":
    sys.exit(main())
