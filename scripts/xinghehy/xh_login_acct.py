# -*- coding: utf-8 -*-
# 触发某账号扫码登录，并把推送来的二维码 data URI 存成 PNG，等待登录成功。
import asyncio, websockets, json, base64, sys, requests
acct=int(sys.argv[1]); out=sys.argv[2]
ck=open(r'D:\dsh\_xh_session.txt').read().strip()
B='http://127.0.0.1:8000'

async def main():
    uri='ws://127.0.0.1:8000/ws'
    headers={'Cookie':'netease_admin_session='+ck}
    async with websockets.connect(uri, additional_headers=headers, max_size=4*1024*1024) as ws:
        # 先订阅，再触发登录，避免漏掉二维码事件
        def trigger():
            s=requests.Session(); s.cookies.set('netease_admin_session', ck)
            r=s.post(B+f'/api/login/{acct}')
            return r.status_code, r.text
        st,txt=await asyncio.to_thread(trigger)
        print('trigger_login', st, txt)
        loop=asyncio.get_event_loop()
        deadline=loop.time()+330
        saved=False
        while True:
            left=deadline-loop.time()
            if left<=0:
                print('TIMEOUT'); return
            try:
                msg=await asyncio.wait_for(ws.recv(), timeout=left)
            except asyncio.TimeoutError:
                print('TIMEOUT'); return
            try: d=json.loads(msg)
            except Exception: continue
            if str(d.get('account_id'))!=str(acct): continue
            t=d.get('type')
            if t=='qrcode':
                url=d.get('qr_url','')
                if url.startswith('data:image'):
                    b64=url.split(',',1)[1]
                    open(out,'wb').write(base64.b64decode(b64)); saved=True
                    print('QR_SAVED', out, len(b64))
                else:
                    print('QR_URL', url)
            elif t=='log':
                print('LOG', d.get('line'))
            elif t=='status':
                print('STATUS', d.get('status'), d.get('detail'))
                if d.get('status')=='login_ok':
                    print('LOGIN_OK'); return
asyncio.run(main())
