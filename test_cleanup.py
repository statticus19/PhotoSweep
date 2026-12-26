from test_gateway import g
from unittest.mock import patch
import tempfile,pathlib,os,json,time
with tempfile.TemporaryDirectory() as d:
    env=g['connect'].__globals__
    env['VAR']=d
    root=pathlib.Path(d)
    uid=os.getuid()
    assert uid>0
    key=json.dumps([uid,'test'])
    photos=root/'Photos'
    photos.mkdir()
    for i in range(120):(photos/(str(i)+'.jpg')).write_bytes(b'test')
    db=g['connect']()
    g['getlib'](db,key)
    fd=os.open(root,os.O_PATH)
    g['index'](db,key,fd,uid)
    def call(action,**kw):
        with patch.dict(os.environ,HTTP_X_PHOTOSWEEP='1'),patch.dict(env,payload=lambda:kw,answer=lambda x:x):
            return g['v3']('test',uid,{'v3':[action]})
    with patch.dict(env,roots=lambda *a:os.dup(fd)):
        account=call('start')['account']
        pages=[call('page',mode='random')['rows'] for _ in range(3)]
        assert len({p[0]['id'] for p in pages})>1
        assert all(len(set(x['id'] for x in p))==50 for p in pages)
        a,b,c,e,f,h=pages[0][:6]
        def schedule(x):
            return call('schedule',account=account,path=x['path'],id=x['id'])
        now=int(time.time())
        with patch('time.time',return_value=now):
            schedule(a);schedule(b)
            cancelled=schedule(c)
            call('cancel',account=account,path=c['path'],id=c['id'],ticket=cancelled['ticket'])
            schedule(h)
            (root/b['path']).write_bytes(b'replaced')
            call('review',id=e['id'],mark={'keep':True})
            g['decisions'](db,key,f['id'],{'due':(now-1)*1000})
            db.execute('PRAGMA user_version=1')
            db=g['connect']()
            g['expire'](db)
            assert not (root/f['path']).exists()
            assert (root/a['path']).exists()
        with patch('time.time',return_value=now+2591999):
            g['expire'](db)
            assert (root/a['path']).exists()
        with patch('time.time',return_value=now+2592000):
            with patch('os.unlink',side_effect=PermissionError):g['expire'](db)
            assert (root/a['path']).exists()
            g['expire'](db)
            assert not (root/a['path']).exists() and not (root/h['path']).exists()
            assert all((root/x['path']).exists() for x in [b,c,e])
            assert len(list(photos.iterdir()))==117
    os.close(fd)
print('Temporary file expiration, legacy migration, retries, cancellation, changes and random sessions passed')
