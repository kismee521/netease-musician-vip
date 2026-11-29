# 网易云音乐人 · 黑胶 VIP 续期工具集

围绕「网易云音乐人黑胶 VIP 月卡续期」这个目标，从零搭起来的一整套东西：协议实现、任务自动化、播放上报、进度看板，以及两套多账号互助听歌系统。

写给未来的自己看，所以踩过的坑全记下来了。

---

## 一、结论先行

先把最重要的几条放前面，省得重走弯路。

| 问题 | 结论 |
|---|---|
| 650 是什么？ | **本人上传作品近 30 日「任务内有效播放」≥ 650 次**。平台硬门槛，不是谁自定的。 |
| 自己开脚本循环播有用吗？ | **没用**。播放去重、只算本人作品、进度由「播放量 + 播放人数」共同决定。 |
| 开一两个小号刷有用吗？ | **不够**。单账号每天能贡献的有效播放有上限。 |
| 真正可行的路 | **多账号互助听歌**：一堆账号互相听对方的歌。 |
| 还有别的任务吗？ | 有。**发布图文笔记 ≥ 4 天**（30 天周期内，每天 1 条记 1 天）。 |
| 前置条件 | **入驻满 90 天 + 完成 6 项实习任务**，才成为正式音乐人，才有申领资格。 |
| 云豆能换 VIP 吗？ | **不能**。云豆商城只有推歌券、头像框、海报之类。 |
| 年卡还有吗？ | 2024-04-12 起**停止发放**音乐人指数 300 分的黑胶 VIP 年卡。 |
| VIP 到期了怎么办？ | 官方 FAQ：任务未完成 → 到期中断；**任务完成后仍可补领**，只是中断期间没权益。 |

---

## 二、平台规则（原文要点）

### 2.1 《2026 音乐人永久申领黑胶 VIP 升级公告》

页面：`https://y.music.163.com/g/yida/be4b9bc81b2549a9a443280bf2af731b`

- 获得黑胶 VIP 申领资格后，任务有两个：
  1. 上传作品的**近 30 日任务内有效播放量达到 650 以上**（以本人上传作品为准，作词、作曲、编曲等幕后身份关联的作品不纳入其中）
  2. **发布图文笔记天数达到 4 天及以上**
- 首次领取及续期领取的黑胶 VIP 权益，均为**黑胶 VIP 月卡（31 天）**。

### 2.2 官方 FAQ 摘录

- 黑胶 VIP 申领资格需要**先成为正式网易音乐人**，即**入驻满 90 天且完成实习期任务**后才能获得。
- 实习期任务与申领任务**并不相同**。实习期任务需在入驻满 90 天的同时，完成 6 项见习任务。通过实习期，才可查看黑胶 VIP 申领任务。
- 进度轴由**任务内播放量与播放人数共同决定**。
- 首期黑胶 VIP 生效当天，系统同步下发续期任务，并开启 **30 天考核期**。
- 需等到上期持有的黑胶 VIP **即将到期（到期前 3 天）**时，才可解锁本次完成任务后获得的 VIP 领取资格，领取后权益顺延 31 天。
- 若续期任务在到期前未能完成，黑胶 VIP 将到期中断，**待任务完成后仍可补领**，但中断期间不享有相关权益。

### 2.3 《黑胶 VIP 年卡权益暂停通知》

页面：`https://music.163.com/#/topic?id=53698563`（pubDate 2024-04-11）

> 平台将于 2024 年 4 月 12 日起，对网易音乐人指数特权中的 [黑胶 VIP 年卡] 停止发放，即音乐人指数首次达到 300 分时，将不再自动发放网易云音乐黑胶 VIP 年卡。平台将于 4 月 12 日 - 4 月 15 日期间每日 10 点进行云豆商城最后 4 场限量黑胶 VIP 年卡特权集中兑换，4 月 15 日后将对此权益进行维护升级，期间将暂停兑换，具体恢复时间另行通知。

---

## 三、仓库结构

```
.
├─ README.md                   ← 你在这里
├─ docs/
│  ├─ API.md                   eapi / weapi 协议实现与接口清单
│  └─ DEPLOY.md                两套互助系统部署手册 + 公网方案
├─ scripts/
│  ├─ ncm_eapi.py              eapi 加密客户端（零依赖）
│  ├─ ncm_tasks.py             音乐人日常任务自动化
│  ├─ ncm_play_boost.py        播放上报（weapi 旧版）
│  ├─ ncm_play_boost2.py       播放上报（多账号版）
│  ├─ ncm_play_boost3.py       播放上报（2026 接口版）
│  ├─ ncm_daily_runner.py      每日总调度
│  ├─ ncm_daily_batch.py       批量补量
│  ├─ ncm_stat_watch.py        VIP 续期进度看板
│  ├─ ncm_vip_watch.py         单点盯 recentPlayCount30
│  ├─ ncm_artist_songs.py      抓本人全部作品
│  ├─ ncm_get_songids.py       自动补 song_ids
│  ├─ ncm_get_cookie.py        从浏览器 cookie 库提取 MUSIC_U
│  ├─ ncm_note_days.py         图文笔记天数记账
│  ├─ ncm_pool_status.py       互助池状态
│  ├─ ncm_pool_run.py          手动跑一轮互助
│  ├─ ncm_add_player.py        用 cookie 加播放账号
│  ├─ patch_netease_tasks.py  给上游 netease-musician-task 一键打播放补丁
│  └─ song/                    原创歌曲生成与渲染（自用作曲任务用）
└─ config/
   └─ ncm_config.example.json  配置模板
```

---

## 四、快速开始

### 4.1 拿到 Cookie

三个途径，任选：

1. **从浏览器读**（Windows / Chromium 系）：
   ```bash
   python scripts/ncm_get_cookie.py
   ```
   走 DPAPI 解密 + AES-GCM（v10/v20），只取 `music.163.com` 的 `MUSIC_U` 和 `__csrf`。

2. **手动复制**：浏览器 F12 → Application → Cookies → `music.163.com` → 复制 `MUSIC_U`。

3. **扫码**：用 `ncmm login qrcode`（见 docs/DEPLOY.md）。

### 4.2 配置

复制 `config/ncm_config.example.json` 为 `ncm_config.json`，填 `cookie` 和 `song_ids`。

### 4.3 跑日常

```bash
python scripts/ncm_tasks.py            # 签到 + 领云豆 + 自动做任务
python scripts/ncm_stat_watch.py       # 看 VIP 续期进度
python scripts/ncm_daily_runner.py     # 上面两件 + 播放上报，一条命令
```

### 4.4 跑互助

```bash
python scripts/ncm_pool_status.py                  # 看池子状态
python scripts/ncm_pool_run.py --id 2 --limit 3    # 某个号跑 3 首（验证用）
python scripts/ncm_vip_watch.py                    # 看 recentPlayCount30 有没有涨
```

### 4.5 给上游 netease-musician-task 打补丁

上游原版在网页版上**一首歌都播不动**：`window.player` 是桩对象（没有 `getPosition`）、播放按钮在 `#g_iframe` 里、底部播放条常被判定在视口外。

```bash
python scripts/patch_netease_tasks.py --repo /path/to/netease-musician-task
```

自动备份 → 替换 `_read_playback_state` / `_click_play_controls` → `py_compile` 自检（失败回滚）→ 顺手修正 `ddddocr` 版本。

`--check` 只看状态，`--force` 强制重打，`--no-deps` 不动依赖；**幂等**，重复跑会跳过。详见 `docs/DEPLOY.md` A.4。

---

## 五、协议实现

### 5.1 eapi（新版接口，主力）

| 项 | 值 |
|---|---|
| URL | `https://music.163.com/eapi` + path（**不是** `/api` + path） |
| 加密 | AES-128-ECB |
| key | `e82ckenh8dichen8` |
| 明文 | `path + "-36cd479b6b5-" + json + "-36cd479b6b5-" + md5` |
| md5 | `md5("nobody" + path + "use" + json + "md5forencrypt")` |
| body | `params=` + **大写 HEX** |
| 填充 | PKCS#7 变体（整块对齐补一整块） |
| 响应 | 同样 AES-ECB 加密，需解密；但也可能直接返回明文 JSON |

Cookie 必须补齐这几个字段，否则容易被判异常：

```
deviceId=<32位随机>; appver=9.3.40; buildver=<10位时间戳>; resolution=1920x1080; os=Android
```

UA：

```
NeteaseMusic/9.3.40.1753206443(164);Dalvik/2.1.0 (Linux; U; Android 9; MIX 2 MIUI/V12.0.1.0.PDECNXM)
```

> **最容易踩的坑**：eapi 的 URL 必须是 `/eapi` 前缀。拼成 `/api` 时，部分接口（cloudbean、mission/cycle 等）因为挂了双路由会"碰巧"返回 200，让人以为通了；但 `/api/point/dailyTask` 会直接 400。查了半天才发现。

> **第二个坑**：网易经常用 **HTTP 400 返回一个完全正常的 JSON body**（比如重复签到 `{"code":-2,"msg":"重复签到"}`）。所以请求层必须捕获 `HTTPError` 后照读 `e.read()`，不能直接抛。

### 5.2 weapi（老接口，仍在用）

| 项 | 值 |
|---|---|
| 加密 | AES-128-CBC，IV `0102030405060708` |
| 第一次 key | `{{SECRET_kol5r6pd}}` |
| 第二次 key | 16 位随机串，用 RSA 加密后作为 `encSecKey` |
| RSA | 固定 modulus + e=0x10001 |

### 5.3 接口清单

完整清单见 [docs/API.md](docs/API.md)。

---

## 六、两套互助系统

自己写脚本刷播放这条路已经被平台规则堵死了（去重 + 只算本人 + 看播放人数）。真正有效的是「多账号互助听歌」——本质是**用多个真实账号，互相播放对方的目标歌曲**。

仓库不重复造轮子，直接对接两个成熟开源项目：

| | [netease-musician-task](https://github.com/XingHehy/netease-musician-task) | [ncmm](https://github.com/3899/ncmm) |
|---|---|---|
| 语言 | Python + Playwright | Go |
| 播放方式 | 真浏览器点播放 | 原生 web 引擎（分片拉流 + 100ms 心跳） |
| 加号方式 | WebUI 扫码 | Cookie / CookieCloud / 扫码 / 手机号 |
| VIP 任务 | 分开跑 checkin / vip | `musician-vip` 一条命令全包 |
| 适合 | 朋友一起互助（发链接就能加） | 自己养多号批量操作 |

两套的部署步骤、必须打的补丁、公网方案，见 [docs/DEPLOY.md](docs/DEPLOY.md)。

---

## 七、踩坑记录

按踩到的顺序：

1. **eapi URL 前缀**：必须 `/eapi` + path。见 5.1。
2. **HTTP 400 带正常 JSON**：捕获 HTTPError 后照读 body。
3. **`window.player` 是桩对象**：网易云网页版的 `window.player` 只有 `addTo/tipPlay/getPlaying/pause/setLike/hotkeys` 六个方法，**没有 `getPosition/getDuration`**。页面里也没有 `<audio>` 元素。唯一可靠的播放进度来源是底部播放条的 `.m-playbar .time` 文本（`mm:ss / mm:ss`）。
4. **播放按钮在 iframe 里**：歌曲页主体在 `#g_iframe`（frame[1]），真正的播放键是 `a[data-res-action="play"]`。在主 frame 里找 `.u-btni-play` 永远找不到。
5. **底部播放条在视口外**：Playwright 的 `locator.click()` 会报 `Element is outside of the viewport`（播放条 `top:-7px`）。必须用 `evaluate` 直接调 `el.click()`。
6. **Cookie 不带 expires 不持久化**：Playwright 的 `add_cookies()` 如果不给 `expires`，默认是 session cookie，持久化 context 一关就丢。必须显式写 `expires: now + 30d`。
7. **ddddocr 版本**：`ddddocr==1.5.6` 要求 Python < 3.13。Python 3.13 上要升到 `1.6.1`。
8. **Playwright chromium build 必须匹配**：playwright 1.57.0 对应 chromium build **1200**（143.0.7499.4）。装了别的版本会被自动删掉重下。
9. **ncmm 的 Host 白名单**：监听 `127.0.0.1:3899` 时，任何非本机 Host 头都返回 `421 {"error":"request Host is not allowed for this WebUI listener"}`。改绑 `0.0.0.0:3899` 才放开——这是让隧道/反代能用的关键。
10. **ncmm 改密码要先停服**：`ncmm auth reset-password` 在 WebUI 运行时直接报 `WebUI is running for home ...; stop it before using auth recovery`。另外密码**只能是可见 ASCII**，中文会被拒。
11. **海外出口播不了版权歌**：本机走 `127.0.0.1:7897` 代理，出口在东京/香港。周杰伦《晴天》这类歌播放键是灰的，提示「由于版权保护，您所在的地区暂时无法使用」。**自己的原创歌不受影响**，而互助池只播自己的歌，所以可行。
12. **cloudflared 快速隧道 429**：免账号 quick tunnel 现在会返回 `status 429: [10000] Tunnelstore request failed`。localhost.run 需要 SSH key 才给地址。pinggy 无输出。**最终可用的是 serveo**。

---

## 八、进度与限制

### 已完成

- ✅ eapi 客户端（零依赖，AES-128 自实现，FIPS-197 向量自测通过）
- ✅ 音乐人日常任务自动化（签到 / 云豆 / 发动态 / 评论 / 私信 / Mlog / 主创说 / 云圈）
- ✅ VIP 续期进度看板（`recentPlayCount30`、`settleDays`、`furtherVipGetTime`）
- ✅ 协议逆向（artistFrame JS、Yida 活动页、MusicianVipCard 组件）
- ✅ 两套互助系统部署 + 公网访问 + 一键启动脚本
- ✅ 播放引擎修复（单曲实测 74/198 秒判定成功）

### 卡点

| 卡点 | 现状 | 解法 |
|---|---|---|
| `recentPlayCount30` = 1 | 远低于 650 | 需要多账号互助，单账号自播不计 |
| 入驻天数 `settleDays` = 1 / 90 | 差 89 天 | 只能等（每天自然增长） |
| 图文笔记 0/4 天 | 只能 APP 发 | 每天发 1 条，`ncm_note_days.py` 记账 |
| `leftProductionTimes` = 0 | 发歌额度用尽 | 等额度刷新或提升等级 |
| 播放账号 0 个 | 互助池空转 | 需要真实小号加入 |

---

## 九、脚本速查

| 脚本 | 一句话 |
|---|---|
| `ncm_eapi.py` | eapi 加密客户端，所有接口的地基 |
| `ncm_tasks.py` | 音乐人签到 + 领云豆 + 自动做任务 |
| `ncm_play_boost.py` | 播放上报（weapi 老接口） |
| `ncm_play_boost2.py` | 播放上报（多账号，应对去重） |
| `ncm_play_boost3.py` | 播放上报（2026 `/weapi/feedback/weblog` 接口） |
| `ncm_daily_runner.py` | 每日一条龙 |
| `ncm_daily_batch.py` | 批量补量（22 轮 × 2 首，拟人停顿） |
| `ncm_stat_watch.py` | VIP 续期进度看板 |
| `ncm_vip_watch.py` | 盯 `recentPlayCount30` 单点 |
| `ncm_artist_songs.py` | 抓本人全部作品 |
| `ncm_get_songids.py` | 审核通过后自动补 song_ids |
| `ncm_get_cookie.py` | 从浏览器 cookie 库提 `MUSIC_U` |
| `ncm_note_days.py` | 图文笔记天数记账 |
| `ncm_pool_status.py` | 互助池状态与配额预测 |
| `ncm_pool_run.py` | 手动跑一轮互助 |
| `ncm_add_player.py` | 用 `MUSIC_U` 加播放账号 |
| `patch_netease_tasks.py` | 给上游 netease-musician-task 一键打播放补丁（幂等/备份/自检） |

---

## 十、说明

- 所有脚本仅供**本人账号**的自动化使用，Cookie / 账号信息请勿提交到公开仓库。
- `config/ncm_config.example.json` 里是占位符，真实配置不要提交。
