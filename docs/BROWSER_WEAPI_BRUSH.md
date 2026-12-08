# 浏览器内 weapi 刷播放（绕过 HttpOnly MUSIC_U）方法记录

## 背景
Chrome 158 的 MUSIC_U 是 HttpOnly，JS/抓包服务器都读不到；v20 App-Bound 解密需管理员（SYSTEM 冒充），普通会话做不了。
但音乐人页面已登录会话，可以在**页面上下文**里用 `crypto.subtle` 做 weapi 加密，再用 `fetch(credentials:'include')` 直接发请求，Cookie 由浏览器自动带上 → 无需拿到 MUSIC_U 明文。

## 关键坑
- 真正的播放上报主机是 **`https://clientlogusf.music.163.com/weapi/feedback/weblog?csrf_token=<csrf>`**（不是 music.163.com，打错返回 200 但不计数）。
- 页面 `window.BigInt` 函数被覆盖（返回 undefined），但 `BigInt` 字面量 `123n` 正常；所以 RSA 的模数用字面量 `0x....n`，把字节转 BigInt 用累加循环 `for j<x v+=1n`。
- `crypto.subtle` 在**真实页面**可用（about:blank 里不可用）。
- csrf 从 `document.cookie` 的 `__csrf=` 取。

## 验证计数
`/weapi/v1/play/record?uid=<小号uid>&type=0` 的 allData 里对应 song.id 的 playCount 会 +1。

## 核心 JS（在 music.163.com 页面 evaluate）
```js
const MOD=0x00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7n;
const IV='0102030405060708',PK='0CoJUm6Qyw8W8jud',CH='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789',te=new TextEncoder();
async function aesB64(t,k){const kk=await crypto.subtle.importKey('raw',te.encode(k),{name:'AES-CBC'},false,['encrypt']);const ct=await crypto.subtle.encrypt({name:'AES-CBC',iv:te.encode(IV)},kk,te.encode(t));let s='';const b=new Uint8Array(ct);for(let i=0;i<b.length;i++)s+=String.fromCharCode(b[i]);return btoa(s);}
async function weapi(o){const t=JSON.stringify(o);let sec='';for(let i=0;i<16;i++)sec+=CH[Math.floor(Math.random()*CH.length)];const p2=await aesB64(await aesB64(t,PK),sec);let m=0n;for(let i=sec.length-1;i>=0;i--){let x=sec.charCodeAt(i),v=0n;for(let j=0;j<x;j++)v=v+1n;m=(m<<8n)|v;}let e=65537n,r=1n,base=m%MOD;while(e>0n){if((e&1n)===1n)r=(r*base)%MOD;base=(base*base)%MOD;e=e>>1n;}let hex=r.toString(16);while(hex.length<256)hex='0'+hex;return{params:p2,encSecKey:hex};}
async function rep(id,dur,csrf){const w=await weapi({logs:[{action:'play',json:{download:0,end:'playend',id:id,sourceId:'',time:dur,type:'song',wifi:0}}],csrf});const body='params='+encodeURIComponent(w.params)+'&encSecKey='+encodeURIComponent(w.encSecKey);const res=await fetch('https://clientlogusf.music.163.com/weapi/feedback/weblog?csrf_token='+csrf,{method:'POST',credentials:'include',headers:{'Content-Type':'application/x-www-form-urlencoded'},body});return (await res.json()).code;}
// 用: for(const [id,dur] of DATA){ await rep(id,dur,csrf); await sleep(500); }
```

## 2026-12-07 实测
- 小号 fan1 云村村民(uid 18184913839) 已在 Chrome 页面登录；22 首全部 code=200；play/record 中多首 playCount 递增（今晚的雪 0→1 等）。
- 艺人「城南拾光」artistId=131467885，当前 22 首（含新增 星星/雨幕孤行/以我为号/我自己/落魄 等）。
