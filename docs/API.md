# 接口清单与协议细节

全部基于 2026-11 实测，账号 `uid=<your_uid>`（artistId=<artist_id>）。

---

## 一、eapi 协议

### 1.1 加密流程

```
明文 = path + "-36cd479b6b5-" + json + "-36cd479b6b5-" + digest
digest = md5("nobody" + path + "use" + json + "md5forencrypt")
body = "params=" + HEX_UPPER(AES_128_ECB_Encrypt(明文, key=2gzwasm))
```

- key：`e82ckenh8dichen8`（16 字节）
- 填充：PKCS#7 变体，**整块对齐时补一整块 16 字节**
- 响应：AES-128-ECB 解密同一 key；若首字节是 `{` 或 `[` 则说明是明文 JSON

### 1.2 URL 规则

```python
url = host + (path if path.startswith("/eapi") else "/eapi" + path)
# host = https://music.163.com
```

### 1.3 Cookie 组成

必须包含（否则接口异常或返回 301）：

```
MUSIC_U=<登录态>;
__csrf=<csrf>;
deviceId=<32位hex>;
appver=9.3.40;
buildver=<10位秒级时间戳>;
resolution=1920x1080;
os=Android;
```

---

## 二、eapi 接口

### 2.1 音乐人 / 云豆

| 接口 | 作用 | 参数 |
|---|---|---|
| `/api/cloudbean/get` | 云豆余额 | `{}` |
| `/api/creator/user/access` | 音乐人中心签到 | `{}` |
| `/api/nmusician/workbench/mission/cycle/list` | 每日任务列表 | `{}` |
| `/api/nmusician/workbench/mission/stage/list` | 周任务列表 | `{}` |
| `/api/nmusician/workbench/mission/reward/obtain/new` | 领取云豆 | `{"userMissionId":int,"period":int}` |
| `/api/nmusician/workbench/mission/un/obtain/mission/list/get` | 待领任务 | `{}` |
| `/api/nmusician/workbench/mission/single/list` | 活动任务（418 条） | `{}` |
| `/api/nmusician/workbench/mission/share/list` | 分享任务 | `{"list":[]}` |
| `/api/nmusician/workbench/mission/reward/finished/count` | 已完成统计 | `{cloudBeanNumber,activityNumber}` |
| `/api/nmusician/workbench/cloudbean/expire/get` | 云豆过期 | `{expireDate,expireNum}` |
| `/api/nmusician/workbench/support/note/mission/list` | 笔记激励任务 | `{}` |
| `/api/nmusician/workbench/income/wallet/extract/mission/get` | **实习任务 + 入驻天数** | `{}` |
| `/api/nmusician/entrance/user/musician/info/get` | 音乐人身份信息 | `{}` |
| `/api/nmusician/workbench/musician/role/get` | 角色 | `{}` |
| `/api/cloudbean/specialright/get` | 特殊权益 | 需参数（空 body 报 903） |

### 2.2 VIP

| 接口 | 作用 | 备注 |
|---|---|---|
| `/api/nmusician/workbench/special/right/vip/info` | **VIP 申领/续期任务进度** | 核心接口，返回 `recentPlayCount30` 等 |
| `/api/nmusician/workbench/special/right/vip/get` | VIP 任务详情 | **参数未知**，各种组合均 400；疑似需浏览器同源自动补参 |
| `/api/music-vip-membership/client/vip/info` | 黑胶 VIP 状态 | `redVipLevel`、`expireTime` |
| `/api/vipnewcenter/app/level/growhpoint/basic` | VIP 成长值 | `growthPoint`、`levelName` |
| `/api/vipnewcenter/app/level/task/list` | VIP 任务列表 | |
| `/api/vipnewcenter/app/level/task/reward/getall` | 领取 VIP 任务奖励 | `{"result":true}` |

### 2.3 用户 / 签到

| 接口 | 作用 | 参数 |
|---|---|---|
| `/api/point/dailyTask` | 每日签到 | `{"type":0}` 安卓 / `{"type":1}` web/PC |
| `/api/w/nuser/account/get` | 登录状态 | `{}` |
| `/api/v1/user/detail` | 用户详情 | `{"userId":...}` |

### 2.4 内容发布

| 接口 | 作用 | 参数 |
|---|---|---|
| `/api/share/friends/resource` | 发动态 | `{"msg","type":"noresource","uuid":hex32,"pics":"[]","addComment":"false"}` |
| `/api/event/delete` | 删动态 | `{"id":"str"}` |
| `/api/v1/resource/comments/add` | 发评论 | `{forwardEvent,threadId,commentId,content}` |
| `/api/v1/resource/comments/reply` | 回复评论 | 同上 |
| `/api/resource/comments/delete` | 删评论 | `{commentId}` |
| `/api/v2/resource/comments` | 读评论 | `threadId="R_SO_4_<songId>"` |
| `/api/msg/private/send` | 发私信 | `{"userIds":"[int]","msg","type":"text"}` |
| `/api/mlog/publish/v1` | 发 Mlog | |
| `/api/circle/get` | 云圈 | |
| `/api/personal/home/page/artist` | 音乐人主页（取 circleID） | |
| `/api/v3/song/detail` | 歌曲详情 | `{"c":"[{\"id\":N}]"}` |

### 2.5 上传

| 接口 | 作用 |
|---|---|
| `/api/nos/token/alloc` | 普通上传 token |
| `/api/nos/token/whalealloc` | Mlog 上传 token |
| `/api/upload/event/img/v1` | 动态配图 |
| `https://wanproxy.127.net/lbs?version=1.0&bucketname=cloudmusic` | 上传节点 |

---

## 三、weapi 接口

| 接口 | 作用 |
|---|---|
| `/weapi/weblog/cloudmusic` | 播放日志（`action=play`）—— **2026 起 404** |
| `/weapi/feedback/weblog` | 播放日志（**2026 当前生效**） |
| `/weapi/nmusician/workbench/mission/cycle/list` | 每日任务（weapi 版） |
| `/weapi/nmusician/workbench/mission/reward/obtain/new` | 领云豆（weapi 版） |
| `/weapi/point/dailyTask` | 签到（weapi 版） |
| `/weapi/share/friends/resource` | 发动态 |
| `/weapi/event/delete` | 删动态 |
| `/weapi/cloudbean/get` | 云豆 |
| `/weapi/nmusician/workbench/special/right/vip/info` | VIP 进度 |
| `/weapi/login/origin-device/scan-apply/start` | 扫码登录 |

---

## 四、核心返回字段

### 4.1 `special/right/vip/info`

```json
{
  "hasOpen": false,
  "isMusician": true,
  "canOpen": false,
  "furtherVipGetTime": 1795943462409,
  "hasFurtherTask": false,
  "taskStatus": false,
  "musicianType": 3,
  "status": 0,
  "maintainDays": 0,
  "taskJson": null,
  "recentPlayCount30": 1,
  "furtherTask": null,
  "unlockVipRight": false
}
```

- `recentPlayCount30`：近 30 天任务内有效播放数（650 就是比它）
- `musicianType`：`0` 老音乐人 / `1` 新音乐人 / `2` 非音乐人 / `3` 新音乐人批次
- `status`：`0` 未开通 / `1` 生效中 / `2` 已过期
- `furtherVipGetTime`：下次可领取时间（毫秒）

### 4.2 前端 JS 里的任务 code

| code | 含义 |
|---|---|
| `musician_vip_first_publish_children_play_count` | 新手任务·播放量子任务，`progressRate = recentPlayCount30` |
| `mission_code_recently_play_count` | 成长任务·免费播放量 |
| `musician_entrance_code_note_publish_picture` | 实习任务·发布 1 条图文笔记 |
| `musician_entrance_code_note_publish_video` | 实习任务·发布 1 条视频笔记 |
| `musician_entrance_code_view_activity` | 实习任务·浏览热门活动 20 秒 |
| `musician_entrance_code_learn_creative` | 实习任务·学习音乐人自运营指南 |
| `musician_entrance_code_personal_desc_edit` | 实习任务·修改艺人简介 |
| `musician_entrance_code_promotion_util_use` | 实习任务·使用 1 次音乐视频工具 |

### 4.3 关键常量

| 常量 | 值 |
|---|---|
| `VIP_H5_URL` | `https://y.music.163.com/g/yida/7d4d0e9f89884a68b8eddea50b5aa6a6` |
| VIP 申领页 title | 音乐人黑胶VIP申领 |
| VIP 申领页 description | `#解锁续期任务，永久享黑胶VIP#` |
| 实习任务页 | `https://mp.music.163.com/625d22c4278b0761c5b2c174/income/mission` |
| 升级公告页 | `https://y.music.163.com/g/yida/be4b9bc81b2549a9a443280bf2af731b` |

---

## 五、404 清单（别再试了）

以下路径全部返回「接口未找到！」：

```
/api/nmusician/workbench/mission/list
/api/nmusician/workbench/mission/all/list
/api/nmusician/workbench/mission/vip/list
/api/nmusician/workbench/mission/progress/list
/api/nmusician/workbench/mission/cycle/detail
/api/nmusician/workbench/mission/task/complete
/api/nmusician/workbench/mission/action/report
/api/creator/musician/mission/list
/api/cloudbean/exchange/list
/api/cloudbean/exchange/config
/api/cloudbean/product/list
/api/cloudbean/detail
/api/nmusician/workbench/cloudbean/product/list
/api/nmusician/workbench/cloudbean/exchange
/api/nmusician/workbench/cloudbean/detail
/api/nmusician/workbench/special/right/vip/task
/api/nmusician/workbench/special/right/vip/task/list
/api/nmusician/workbench/special/right/vip/detail
/api/nmusician/workbench/special/right/vip/obtain
/api/nmusician/workbench/special/right/vip/reward
/api/nmusician/workbench/special/right/vip/open
/api/nmusician/workbench/special/right/vip/apply
/api/nmusician/workbench/special/right/vip/progress
/api/nmusician/workbench/special/right/vip/play/count
/api/nmusician/workbench/special/right/vip/song/list
```
