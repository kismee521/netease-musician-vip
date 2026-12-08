# -*- coding: utf-8 -*-
import requests, json
B='http://127.0.0.1:8000'
NEW='Xh9K2mQp7'
def j(r):
    try: return r.status_code, r.json()
    except Exception: return r.status_code, r.text

s=requests.Session()
st,data=j(s.post(B+'/api/auth/login', json={'password':'123456'}))
print('login_default', st, data)
if isinstance(data,dict) and data.get('must_change_password'):
    st,data2=j(s.post(B+'/api/auth/change-password', json={'current_password':'123456','new_password':NEW}))
    print('change', st, data2)
    s=requests.Session()
    st,data=j(s.post(B+'/api/auth/login', json={'password':NEW}))
    print('login_new', st, data)
ck=s.cookies.get('netease_admin_session')
open(r'D:\dsh\_xh_session.txt','w').write(ck or '')
print('session_saved', bool(ck))

ids='3469792076,3469789770,3469792104,3469790406,3467961827,3467961264,3467957221,3467954631,3467953841,3467871262,3467853513,3467798458,3467608181,3467607493,3467607180,3467604580,3466908324,3466908238,3466905715,3466879269,3466845831,3466826030'
settings={'login_method':'qrcode','headless':'1','local_listen_daily_max':'5','local_listen_monthly_max':'650','local_listen_play_percent':'34','local_listen_start_time':'03:40','default_send_time':'03:30','execution_interval_days':'30','max_monthly_sends':'0'}
st,sv=j(s.put(B+'/api/settings', json={'values':settings}))
if isinstance(sv,dict):
    print('settings', st, {k:sv.get(k) for k in settings})
else:
    print('settings', st, sv)

st,cur=j(s.get(B+'/api/accounts'))
existing={a['phone']:a for a in (cur if isinstance(cur,list) else [])}
print('existing', list(existing.keys()))

accounts=[('10000000001','Xh9K2mQp7','musician'),
          ('10000000002','Xh9K2mQp7','player'),
          ('10000000003','Xh9K2mQp7','player')]
res={}
for phone,pw,role in accounts:
    if phone in existing:
        res[phone]=existing[phone]['id']; continue
    st,a=j(s.post(B+'/api/accounts', json={'phone':phone,'password':pw,'account_role':role}))
    print('create', phone, role, st, (a.get('id') if isinstance(a,dict) else a))
    if st<400 and isinstance(a,dict): res[phone]=a['id']

main_id=res.get('10000000001')
if main_id:
    st,a=j(s.patch(B+f'/api/accounts/{main_id}', json={'local_listen_enabled':True,'local_listen_item_id':ids}))
    if isinstance(a,dict):
        print('main_target', st, {k:a.get(k) for k in ('id','account_role','local_listen_enabled','local_listen_item_id')})
    else:
        print('main_target', st, a)
print('IDS', json.dumps(res))
