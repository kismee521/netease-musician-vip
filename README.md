# 网易云音乐人 · 黑胶 VIP 续期与互助听歌工具集

围绕「网易云音乐人永久黑胶 VIP（月卡）续期」从零搭起来的一套东西：协议实现、日常任务自动化、进度看板、原创歌曲生成，以及**目前唯一实测有效的「多账号互助听歌」系统部署方案**。

写给未来的自己看，踩过的坑全记下来了（见 [docs/PITFALLS.md](docs/PITFALLS.md)）。

> ⚠️ 本仓库只放**代码与文档**。真实 Cookie / 账号 / 配置一律不提交（见 `.gitignore`）。

---

## 一、结论先行

| 问题 | 结论 |
|---|---|
| 650 是什么？ | **本人上传作品近 30 日「任务内有效播放」≥ 650 次** + **图文笔记 ≥ 4 天**。平台硬门槛。 |
| 自己写脚本循环播 / 直报接口有用吗？ | **没用**（200 也不计数）。只算真实、去重、看播放人数。详见 PITFALLS #1。 |
| 一两个小号刷有用吗？ | 单号每天能贡献的有效播放有上限，**不够**。 |
| 真正可行的路 | **多账号互助听歌**：多个真实账号用真浏览器互相播放对方作品。 |
| 前置条件 | **入驻满 90 天 + 完成 6 项实习任务**成为正式音乐人，才有申领资格。 |
| 云豆能换 VIP 吗？ | **不能**（商城只有推歌券、头像框、海报等）。 |
| 年卡还有吗？ | 2024-04-12 起**停止发放**音乐人指数 300 分黑胶 VIP 年卡。 |
| VIP 到期了怎么办？ | 官方 FAQ：任务未完成 → 到期中断；**完成后仍可补领**，中断期无权益。 |

**当前状态（截至 2026-12）**：黑胶 VIP 已于 **2026-11-30 23:59 到期**；入驻未满 90 天（`settleInTime` 2026-11-28，满 90 天约 2027-02 下旬），**申领资格需等**；`recentPlayCount30` 约 199（以音乐人后台「任务内有效播放」为准）。互助听歌系统已部署，两个小号已登录，试点一轮 10 首执行成功。

---

## 二、当前有效方案：互助听歌（XingHehy）

对接 [XingHehy/netease-musician-task](https://github.com/XingHehy/netease-musician-task)（Python + Playwright，真浏览器播放）。**完整部署手册见 [docs/DEPLOY_XINGHEHY.md](docs/DEPLOY_XINGHEHY.md)。**

一句话流程：
1. 部署服务（uvicorn，`127.0.0.1:8000`），首次登录改默认密码；
2. 建 1 个 `musician` 目标号（填自己全部作品 ID，无需登录）+ N 个 `player` 播放号；
3. 每个 `player` 扫码登录（一账号一个持久化 profile，别多处登录）；
4. 触发 `local_listen` 任务，按比例真播放到当日上限；平台数据 **T+1** 生效。

辅助脚本：`scripts/xinghehy/xh_admin.py`（改密/设置/建号）、`scripts/xinghehy/xh_login_acct.py`（命令行扫码登录）。

---

## 三、目录结构

```
.
├─ README.md
├─ docs/
│  ├─ API.md                  eapi / weapi 协议实现与接口清单
│  ├─ DEPLOY_XINGHEHY.md      互助听歌系统部署手册（当前主方案）
│  ├─ PITFALLS.md             踩坑总表（先看这个）
│  └─ BROWSER_WEAPI_BRUSH.md  浏览器内 weapi 上报方法（仅写播放日志，不计数，存档备查）
├─ scripts/
│  ├─ ncm_eapi.py             eapi 加密客户端（零依赖）
│  ├─ ncm_tasks.py            音乐人日常任务（签到/云豆/发动态/评论/Mlog…）
│  ├─ ncm_stat_watch.py       VIP 续期进度看板（recentPlayCount30 / settleDays）
│  ├─ ncm_get_songids.py      自动补 song_ids（支持按艺人全量 / 搜索兜底）
│  ├─ ncm_artist_songs.py     抓本人全部作品
│  ├─ ncm_get_cookie.py       从浏览器 cookie 库提取 MUSIC_U（v10/v20，见 PITFALLS #2）
│  ├─ ncm_login_qr.py         Playwright 打开登录页截图二维码 + 读 HttpOnly cookie（扫码登录用）
│  ├─ ncm_note_days.py        图文笔记天数记账
│  ├─ ncm_play_boost.py       weapi 客户端 / 配置加载（**库**，被其它脚本 import）
│  ├─ ncm_play_boost3.py      播放上报 helper（**历史直报，不计数**，仅作库函数复用——见 PITFALLS #1）
│  ├─ ncm_verify_plays.py     拉 recentPlayCount30 与近 N 日趋势
│  ├─ ncm_vip_watch.py        盯 recentPlayCount30 单点
│  ├─ ncm_add_player.py       用 cookie 给小号池加播放账号
│  ├─ ncm_pool_status.py      小号池状态与配额预测
│  ├─ ncm_pool_run.py         手动跑一轮（ncmm 路线）
│  ├─ ncm_daily_runner.py     每日总调度（签到 + 看板）
│  ├─ patch_netease_tasks.py  给上游 netease-musician-task 一键打播放补丁（幂等/备份/自检）
│  ├─ xinghehy/               互助系统部署脚本（xh_admin / xh_login_acct）
│  ├─ song/                   原创歌曲生成与渲染（自用作曲：ncm_make_song*.py / ncm_render*.py）
│  └─ deprecated/             已废弃（boost2 / daily_batch），仅留档
└─ config/
   └─ ncm_config.example.json 配置模板
```

---

## 四、快速开始

### 4.1 拿 Cookie（三选一）

1. **Playwright 扫码/登录页**（推荐）：`python scripts/ncm_login_qr.py` —— 截图二维码供 App 扫，登录后直接读到 HttpOnly 的 `MUSIC_U`（PITFALLS #2）。
2. **从浏览器 cookie 库读**：`python scripts/ncm_get_cookie.py`（v10 可解，v20 需管理员，见 PITFALLS #2）。
3. **手动**：F12 → Application → Cookies → `music.163.com` → 复制 `MUSIC_U`。

### 4.2 配置

复制 `config/ncm_config.example.json` → `ncm_config.json`，填 `cookie`、`song_ids`、`artist_ids`。

### 4.3 日常（签到 / 看进度）

```bash
python scripts/ncm_tasks.py         # 签到 + 领云豆 + 自动做任务
python scripts/ncm_stat_watch.py    # VIP 续期进度看板
python scripts/ncm_verify_plays.py 14
```

### 4.4 互助听歌（当前主方案）

见 [docs/DEPLOY_XINGHEHY.md](docs/DEPLOY_XINGHEHY.md)。

### 4.5 写歌 / 发布（自用）

`scripts/song/` 里是一套零依赖 Python DSP 合成器（编曲 + 共振峰人声 + 渲染 320kbps mp3），产出原创歌后按音乐人后台上传流程发布。

---

## 五、协议速查

| 项 | eapi（主力） | weapi（老接口，仍在用） |
|---|---|---|
| URL | `https://music.163.com/eapi` + path | `https://music.163.com/weapi` + path |
| 加密 | AES-128-ECB，key `e82ckenh8dichen8` | AES-128-CBC，IV `0102030405060708` |
| 明文 | `path-36cd479b6b5-{json}-36cd479b6b5-{md5}` | 两段 AES + RSA 拼 `encSecKey` |
| body | `params=` + 大写 HEX | `params=…&encSecKey=…` |
| 响应 | AES-ECB（也可能直接明文 JSON） | AES-CBC |

完整接口清单见 [docs/API.md](docs/API.md)。

---

## 六、已废弃 / 不可用（留档说明）

- `scripts/deprecated/ncm_play_boost2.py`、`ncm_daily_batch.py`：早期「多账号直报 / 批量补量」思路，**不计数**，已弃用。
- `ncm_play_boost.py` / `ncm_play_boost3.py` 中的「播放上报」功能同样不计数，**仅保留它们的 weapi/配置库函数**供其它脚本 import。
- 「单人自己循环播」「抓别人热门歌播」都无效：前者不计，后者与自己作品数据无关。

---

## 七、说明

- 所有脚本仅供**本人账号**的自动化使用。
- Cookie / 账号信息请勿提交到公开仓库；`config/ncm_config.example.json` 里全是占位符。
