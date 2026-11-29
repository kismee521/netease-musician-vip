# 互助系统部署手册

两套系统二选一或都装。目标都是同一件事：**让多个真实账号互相播放对方的歌**。

---

## A. netease-musician-task（Python + Playwright）

仓库：<https://github.com/XingHehy/netease-musician-task>

### A.1 安装

```bash
git clone https://github.com/XingHehy/netease-musician-task
cd netease-musician-task
pip install -r requirements.txt
```

**注意 1**：`ddddocr==1.5.6` 要求 Python < 3.13。Python 3.13 上改成 `ddddocr==1.6.1`。

**注意 2**：项目用 Playwright 自带的 Chromium，没有 `channel` 参数，必须装：

```bash
python -m playwright install chromium
```

playwright 1.57.0 对应 **chromium build 1200**（143.0.7499.4）。

### A.2 首次登录

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

打开 `http://127.0.0.1:8000`，默认管理密码 **`123456`**，首次登录强制改密。

### A.3 加账号

WebUI → 「新增账号」：

- **音乐人账号**：填手机号 → 保存并登录 → 扫码 → 「编辑」里填 `local_listen_item_id`（自己的歌曲 ID，逗号分隔）
- **普通播放账号**：角色选 player（自动 `daily_tasks_enabled=0, local_listen_enabled=1`）→ 扫码

### A.4 两个必须打的补丁

原版在这台机器上一首歌都播不动，问题出在 `app/browser/tasks.py`。

**补丁 1：`_read_playback_state(page)`**

原版先试 `window.player.getPosition()`，但网易云网页版的 `window.player` 是**桩对象**，只有 6 个方法，没有 `getPosition`。页面里也没有 `<audio>`。

改成**优先读底部播放条文本**：

```python
# 遍历所有 frame，解析 .m-playbar .time 的 "mm:ss / mm:ss"
SEL = ".m-playbar .time, .g-btmbar .time, .m-pbar .time"
JS = """
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const m = (el.textContent || '').match(/(\\d{1,3}:\\d{2})\\s*\\/\\s*(\\d{1,3}:\\d{2})/);
  if (!m) return null;
  const toMs = s => { const [a,b] = s.split(':'); return (+a*60 + +b) * 1000; };
  return { cur: toMs(m[1]), dur: toMs(m[2]), state: '' };
}
"""
```

**补丁 2：`_click_play_controls(page, *, force=False)`**

原版只在主 frame 找 `.u-btni-play`，而且用 `locator.click()` 会报 `Element is outside of the viewport`。

改成**逐 frame 用 evaluate 直接调 `el.click()`**：

```python
FIRST = ['a[data-res-action="play"]', '.u-btni-play', '.u-btni-addply']
RESUME = ['.m-playbar .ply', '.g-btmbar .ply', '#playall', '.u-btn2-2']
# force=False 时先 RESUME 再 FIRST
CLICK_JS = """
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return false;
  if (el.className && String(el.className).includes('u-btni-play-dis')) return false;
  el.click();
  return true;
}
"""
```

这两处改完，`do_listen_music_batch` 就能正常计次：

```json
{"ok": true, "auth_valid": true,
 "results": [{"ok": true, "item_id": "3466879269",
              "played_ms": 74000, "duration_ms": 198000}]}
```

（34% + 5 秒的判定口径：`required_ms = min(dur, dur * 34 / 100 + 5000)`）

### A.5 配额

- 每账号每日最多帮听 **25** 首
- 每账号每月最多 **650** 首
- 每首播放比例 **34%**

---

## B. ncmm（Go，单文件二进制）

仓库：<https://github.com/3899/ncmm>

### B.1 安装

下载 release 里的 `ncmm_Windows_x86_64.zip`，解压即用。目录内会有：

```
ncmm.exe
config.yaml
notify.yaml
一键启动.bat
一键停止.bat
```

### B.2 导入账号

```bash
# header 格式
ncmm login cookie -m "MUSIC_U=xxx; __csrf=yyy"

# 从文件
ncmm login cookie -f cookie.txt

# 扫码
ncmm login qrcode
```

`-m` 表示作为**主账号**登录；不加则是辅助账号（播放号）。

成功输出：

```
login success: uid=13952323550 nickname=我們是解不開的宿命結
Cookie 文件: cookie.json
```

### B.3 改配置

`config.yaml` 关键项（ncmm 会把文件重排成 4 空格缩进）：

```yaml
playids:
    enableMain: false          # 主账号不参与播放（自播不计）
    enableSecondaries: true
    playMode: "web"            # 独立 Web 播放引擎：分片拉流 + 100 秒心跳
    daily_min: 20
    daily_max: 25
    run_min: 10
    run_max: 25
    gap_min: 1
    gap_max: 5
    playlistIds: []            # 必须清空作者的默认歌单
    ids: "3466879269,3466826030,3466905715"
    idsFile: []                # 必须清空作者的默认 idsFile

musician:
    enableVipPlay: true
    enableVipNote: true
    enableVipClaim: true       # 自动领 VIP 需要 antiCheatToken
```

> **重要**：作者默认给 `playlistIds: ["18425795840"]` 和 `idsFile: ["https://ncmm.cc.cd/34p793j2"]`，不清空的话程序会去播**别人的歌**。

### B.4 管理员密码

```bash
# 必须先停掉 WebUI
ncmm auth reset-password --password-file pw.txt
```

- 运行时执行会报：`WebUI is running for home "..."; stop it before using auth recovery`
- 密码**只能是可见 ASCII**，中文会报：`密码只能包含可见 ASCII 字符，不能包含空格或中文`

### B.5 启动

```bash
ncmm web --listen 0.0.0.0:3899
```

> **Host 白名单坑**：监听 `127.0.0.1:3899` 时，任何非本机 Host 头都会返回
> `421 {"error":"request Host is not allowed for this WebUI listener"}`。
> 必须绑 `0.0.0.0` 才能走隧道/反代。

### B.6 常用命令

```bash
ncmm sign              # 日常签到
ncmm musician-sign     # 音乐人签到
ncmm musician-vip      # 音乐人 VIP 进阶任务：发图文笔记 + 接力播放（月度任务）
ncmm playids           # 指定歌曲播放
ncmm note              # 发图文动态
ncmm login cookie      # Cookie 登录
ncmm web               # 启动 WebUI
ncmm auth reset-password
```

---

## C. 公网访问

### C.1 试过但不行的

| 方案 | 结果 |
|---|---|
| cloudflared quick tunnel | `status 429: [10000] Tunnelstore request failed`（免账号快速隧道被限流） |
| localhost.run | 连上但不给 URL（需要 SSH key） |
| pinggy | 无输出 |

### C.2 可用的：serveo

```bash
ssh -i D:\dsh\_ssh\id_ed25519 \
    -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=NUL \
    -o ServerAliveInterval=30 \
    -R ncm-pool:80:127.0.0.1:8000 \
    -R ncmm-pool:80:127.0.0.1:3899 \
    serveo.net
```

输出：

```
Forwarding HTTP traffic from https://xxxxx.serveousercontent.com
```

### C.3 固定域名

免费版每次重连地址都变。要固定，先把公钥注册到 serveo 账号：

1. 生成密钥：`ssh-keygen -t ed25519 -f D:\dsh\_ssh\id_ed25519 -N ""`
2. 打开 `https://console.serveo.net/ssh/keys?add=<URL编码的SHA256指纹>`，用 Google/GitHub 登录后绑定
3. 之后就可以用固定子域名：

```
https://ncm-pool.serveo.net     → 127.0.0.1:8000
https://ncmm-pool.serveo.net    → 127.0.0.1:3899
```

### C.4 一键启动

`启动网易云互助.bat`：

```bat
@echo off
cd /d D:\dsh\netease-musician-task
start "" /min D:\py\python\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

cd /d D:\dsh\_ncmm
start "" /min D:\dsh\_ncmm\ncmm.exe web --listen 0.0.0.0:3899

timeout /t 6 >nul
start "serveo隧道" C:\WINDOWS\System32\OpenSSH\ssh.exe -i D:\dsh\_ssh\id_ed25519 ^
  -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL -o ServerAliveInterval=30 ^
  -R ncm-pool:80:127.0.0.1:8000 -R ncmm-pool:80:127.0.0.1:3899 serveo.net
```

---

## D. 组队互助怎么加人

1. 把公网链接 + 管理密码发到群里
2. 朋友打开 → 「新增账号」→ 选「普通播放账号」→ 保存并登录 → 手机网易云扫码
3. 音乐人朋友选「音乐人账号」，并在「编辑」里填自己的歌曲 ID
4. 到点自动跑（默认每日 10:00 跑互助，09:30 跑日常任务）

**人数估算**（每人每天 25 次）：

| 播放账号数 | 每天有效播放 | 凑够 650 需要 |
|---|---|---|
| 2 | 50 | 约 13 天 |
| 4 | 100 | 约 6.5 天 |
| 8 | 200 | 约 3.3 天 |
