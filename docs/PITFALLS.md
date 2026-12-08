# 踩坑总表（血泪版）

按重要性排序。前 3 条是「方向性」的，错一条整个方案就白做。

---

## 1. 自己写脚本直报播放 = 不计数（最贵的坑）

- `POST https://music.163.com/weapi/feedback/weblog`（老地址）→ **200 但不计数**。
- `POST https://clientlogusf.music.163.com/weapi/feedback/weblog`（新地址）→ Python 直接发**也 200 但 play/record 不变**，加 `os=pc` 也不变。
- 原因：服务端对上报做了真实性校验（登录态 + 行为链 + 去重 + 只算本人作品 + 看播放人数）。**纯协议上报拿不到「有效播放」。**
- 结论：**只有真浏览器、真播放（页面内带完整登录态 + csrf 的请求）才可能计数**；批量真播放只能靠多账号互助。

## 2. MUSIC_U 是 HttpOnly，普通方式拿不到明文

- 页面 `document.cookie` **不含 MUSIC_U**（它是 HttpOnly）；`__csrf`、`NMTID` 等在。
- Chrome 158 起用 **v20 App-Bound Encryption**：cookie 库直接读只得密文；`msv1.0` 无密文，`v20` 需 app-bound key。
- 可行取明文的路子（按优先级）：
  1. **Playwright 的 `context.cookies()` / `page.context().cookies()` 能直接读到 HttpOnly 的 MUSIC_U**（浏览器进程内视角）——最省事。
  2. 官方 `ncmm login qrcode`（网易 App 扫码）/ `ncmm login phone`。
  3. 管理员提权解 app-bound（DPAPI + SYSTEM，需 UAC，脚本 `_v20_decrypt.py` 类）；非管理员跑不了。
- 复制 profile 到别的目录**解不了** v20（ABE 绑定原始 user-data-dir 路径）；Chrome 136+ **禁止在默认 user-data-dir 开 `--remote-debugging-port`**。

## 3. 「后登顶前登」：同一账号多处登录会互踢

- 在浏览器里登录了某号，会把磁盘上该号 JSON 里的旧 MUSIC_U 顶失效。
- 所以「今天刚保存的 cookie 明天就失效」多半不是隔夜，而是**在别处又登了一次**。
- 策略：**一个账号只在 One 处登录并长期复用**；扫码/登录后立刻把 cookie 落盘到该项目唯一位置。

## 4. 网易 eapi / weapi 协议的零散坑

- eapi URL 必须是 `/eapi` + path（不是 `/api` + path）。拼错时部分接口会「碰巧」200，但 `/api/point/dailyTask` 直接 400。
- 网易常用 **HTTP 400 返回正常 JSON body**（如 `{"code":-2,"msg":"重复签到"}`），请求层必须捕获 `HTTPError` 后照读 `e.read()`。
- 请求 Cookie 建议补齐：`deviceId=<32位>; appver=9.3.40; buildver=<10位时间戳>; resolution=1920x1080; os=Android`。

## 5. 网页播放的几个技术坑（Playwright）

- `window.player` 是**桩对象**（只有 addTo/tipPlay/getPlaying/pause/setLike/hotkeys，**没有 getPosition/getDuration**），页面无 `<audio>`；唯一可靠进度是底部播放条 `.m-playbar .time` 的 `mm:ss / mm:ss`。
- 播放按钮在 `#g_iframe`（frame[1]）里，真按钮是 `a[data-res-action="play"]`；主 frame 找不到。
- 底部播放条常在视口外（top:-7px），`locator.click()` 报 «outside of viewport»，要 `evaluate` 直接 `el.click()`。
- `add_cookies()` 不给 `expires` = session cookie，context 一关就丢；要显式 `expires = now + 30d`。
- `playwright==1.57.0` 对应 chromium build **1200**（143.x），装错会被自动删了重下。

## 6. 环境与依赖

- `ddddocr==1.5.6` 要求 Python < 3.13；Python 3.13 用 `>=1.6.1`。扫码登录不需要 ddddocr/opencv。
- Windows `.bat` 必须 **CRLF** 换行 + **GBK(936)** 编码 + `chcp 936`，否则 cmd 拆行报 `'xx' is not recognized`；调 exe 用全路径。
- PowerShell 里 `Out-String` 缓冲会导致后台任务看不到进度；用 `python -u` 或写文件日志。

## 7. ncmm（另一套 Go 互助/日常工具）的坑

- WebUI 监听 `127.0.0.1:3899` 时非本机 Host 一律 421，要绑 `0.0.0.0:3899` 才能被隧道/反代访问。
- `ncmm auth reset-password` 要先停服务；密码只能是可见 ASCII。
- 海外出口播不了有版权保护的歌（「所在地区暂时无法使用」）；**自己的原创歌不受影响**，互助池只播自己的歌，所以 OK。

## 8. 风控

- 官方明确警告「使用非法挂机软件…回收非法收益…修改密码…严重将处罚」。
- 保命做法：**低量**（每号每天 3–6 首）、**随机**（随机抽歌、随机间隔 25–120s）、**混日推**（听一部分平台推荐）、**不要 7x24 挂**、**一账号只在一处登录**。
- 宁可慢，不要封号。
