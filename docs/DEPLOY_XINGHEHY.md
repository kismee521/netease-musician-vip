# 互助听歌系统部署手册（XingHehy/netease-musician-task）

> 这是目前**唯一实测能涨「有效播放」**的方案：多个真实账号互相用真浏览器播放对方的作品。
> 自己写脚本直接打上报接口 = 不计数（见 `PITFALLS.md` 第 1 条）。

---

## 0. 原理

- 平台口径：音乐人「永久黑胶 VIP」续期 = **本人作品近 30 日「任务内有效播放」≥ 650** + 图文笔记 ≥ 4 天。
- 有效播放按「播放量 + **播放人数**」综合判定，**同账号/同设备自播基本不计**。
- 唯一接近真实听众的做法：**一堆真实账号，各自用真浏览器播放别人的作品**（互助）。
- 本项目（XingHehy）正是干这个：本地 WebUI 管账号，Playwright 起真浏览器逐首播放，按比例听够时长再计次。

## 1. 获取源码

```bash
# 无 git 时用 codeload 打包下载（注意默认分支是 master）
curl -L -o nmt.zip https://codeload.github.com/XingHehy/netease-musician-task/zip/refs/heads/master
unzip nmt.zip -d ./
# 得到 netease-musician-task-master/
```

## 2. Python 环境（实测 Python 3.13 可用）

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -U pip
.venv/Scripts/python -m pip install fastapi==0.115.6 "uvicorn[standard]==0.34.0" \
    APScheduler==3.11.0 playwright==1.57.0 pillow==11.0.0 requests==2.32.5 \
    python-dotenv==1.1.1 psutil==6.1.1
.venv/Scripts/python -m playwright install chromium
```

> 扫码登录路径**不需要** `ddddocr/opencv`（只有滑块验证码 `solve_slider` 才 `import cv2/numpy/ddddocr`）。
> 但 `ddddocr` 在 Python 3.13 上要 `>=1.6.1`（1.5.6 要求 <3.13）。

## 3. 启动服务

```bash
# Windows PowerShell
cd netease-musician-task-master
$env:LOGIN_METHOD='qrcode'
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- 首次访问 `http://127.0.0.1:8000`，默认账号 `admin` / 密码 `123456`，**首次登录强制改密**。
- 服务默认监听 `127.0.0.1`；要公网/隧道访问再改 `0.0.0.0`（见 ncmm 的 Host 白名单坑，同一类问题）。

## 4. 配置账号（关键）

在 WebUI「账号管理」里建账号，或直接用脚本 `scripts/xinghehy/xh_admin.py`（见我改造版，封装了改密/设置/建号）。

**角色区分（重要）：**

| 角色 | account_role | 作用 | 是否需要登录 |
|---|---|---|---|
| 被听目标 | `musician` | 自己的作品作为「被播放目标」，填 `local_listen_item_id`（歌曲/专辑 ID） | **不需要登录** |
| 播放账号 | `player` | 用真浏览器去播放别人的目标歌 | **必须登录** |

要点：
- 目标账号（musician）必须：`enabled=1`、`account_role='musician'`、`local_listen_enabled=1`、`local_listen_item_id` 非空。
- 播放账号（player）建好后会自动 `local_listen_enabled=1`、`daily_tasks_enabled=0`。
- 播放账号的歌曲 ID 从**别人的**目标账号取，不看自己的。

## 5. 扫码登录播放账号

WebUI 点「登录」→ 选择扫码 → 二维码通过 WebSocket 推送到页面 → 用**对应账号**的网易云云音乐 App 扫码确认。

命令行可复用我写的 `scripts/xinghehy/xh_login_acct.py`：

```bash
# 先订阅 /ws 再触发 /api/login/{id}，把推送的 data:image 二维码存成 png
python scripts/xinghehy/xh_login_acct.py <account_id> out_qr.png
```

要点：
- 一个账号一个持久化 profile，登录态会复用；**同一账号多处登录会互踢**（后登顶前登）。
- 服务端同一时间只跑一个浏览器（新登录会抢占旧的），所以**逐个号登录/播放**。

## 6. 触发「本地互助听歌」

设置好每号每日上限/播放比例后，可在 WebUI 点「执行」，或直接调接口：

```bash
# 任务类型：checkin / publish / vip / local_listen
curl -X POST http://127.0.0.1:8000/api/tasks/<account_id>/run \
     -H "Content-Type: application/json" \
     -d '{"tasks":["local_listen"]}' \
     -b "netease_admin_session=<你的会话cookie>"
```

- 播放账号只能跑 `local_listen`。
- 每首按 `local_listen_play_percent`（默认 34%）+ 5 秒播放，够时长才计次。
- 日志：`GET /api/tasks/logs?account_id=<id>`；成功项形如「已帮助 100****0001 播放 <songId>」。

## 7. 定时

调度器（APScheduler）默认每天 `local_listen_start_time`（如 03:40）自动跑一轮到当日上限，`execution_interval_days` 控制间隔。可在设置页改。

## 8. 验证有没有真涨

```bash
python scripts/ncm_verify_plays.py 14
# 打印 recentPlayCount30 与近 14 日播放趋势
```

> 平台播放数据是 **T+1** 的：今天的播放，明天才出现在趋势里；当天只能看 App 的「今日已播」与本系统日志确认执行成功。
