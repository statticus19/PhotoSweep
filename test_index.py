from test_gateway import g
import json,os,tempfile,pathlib
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    env=g['index'].__globals__
    uid=os.getuid()
    root=pathlib.Path(d)
    env['VAR']=d
    key=json.dumps([uid,'test'])
    db=g['connect']()
    g['getlib'](db,key)
    for sub in ['Photos/a','Drive/private','Drive/books']:
        (root/sub).mkdir(parents=True)
        for i in range(55):(root/sub/(str(i)+'.jpg')).write_bytes(b'x')
    (root/'Photos/link').symlink_to(root/'Drive/private')
    fd=os.open(d,os.O_PATH)
    rules={'Photos':True,'Photos/a':True,'Drive':True,'Drive/private':False}
    def scan(r):
        g['configure'](db,key,r)
        g['index'](db,key,fd,uid)
    def call(action,**kw):
        with patch.dict(os.environ,HTTP_X_PHOTOSWEEP='1'),patch.dict(env,roots=lambda *a:os.dup(fd),payload=lambda:kw,answer=lambda x:x):
            return g['v3']('test',uid,{'v3':[action]})
    scan(rules)
    p=call('page')
    assert len(p['rows'])==50 and p['counts']==[110,0,0,0]
    assert call('page',scope='Drive')['counts'][0]==55
    assert call('page',stats=True)['totals']['Drive']==[55,0,55]
    i=p['rows'][0]['id']
    call('review',id=i,mark={'due':123})
    scan({})
    assert not call('page')['rows']
    scan(rules)
    assert call('page',trash=True)['rows'][0]['id']==i
    call('review',id=i,mark=None)
    assert call('page')['counts']==[110,0,0,0]
    item=p['rows'][0]
    call('review',id=i,mark={'keep':True})
    station=json.dumps(['station',uid,'test'])
    file=root/item['path']
    portable=g['portable'](item['path'],file.stat())
    assert g['decisions'](db,station)[portable]=={'keep':True}
    import shutil
    shutil.copy2(file,root/'copy')
    os.replace(root/'copy',file)
    scan(rules)
    assert call('page')['counts']==[110,1,0,0]
    new_id=g['identity'](item['path'],file.stat())
    assert i!=new_id
    call('review',id=new_id,mark=None)
    assert portable not in g['decisions'](db,station)
    assert call('page')['counts'][1]==0
    import time
    account=call('start')['account']
    obj=dict(id=new_id,path=item['path'],account=account)
    def denied(action,**kwargs):
        try:call(action,**kwargs)
        except PermissionError:return
        raise AssertionError(action)
    call('review',id=new_id,mark={'due':123})
    denied('eligible',**obj)
    start=int(time.time())
    with patch('time.time',return_value=start):
        mark=call('schedule',**obj)
        assert mark['due']==(start+2592000)*1000
        obj['ticket']=mark['ticket']
        denied('eligible',**obj)
        assert call('page',trash=True)['rows'][0]['mark']==mark
        assert g['decisions'](db,station)[portable]==mark
        call('cancel',**obj)
        assert call('page')['counts'][2]==0
        newer=call('schedule',**obj)
    with patch('time.time',return_value=start+2592001):
        denied('eligible',**obj)
        obj['ticket']=newer['ticket']
        denied('eligible',**dict(obj,account='other'))
        denied('eligible',**dict(obj,path='Drive/private/1.jpg'))
        assert call('eligible',**obj)['portable']==portable
        file.write_bytes(b'changed')
        denied('eligible',**obj)
        call('cancel',**obj)
        st=dict(obj,station=True,id=portable)
        st['ticket']=call('schedule',**st)['ticket']
        denied('eligible',**st)
    with patch('time.time',return_value=start+5184002):
        assert call('eligible',**st)['portable']==portable
        call('completed',**st)
        denied('eligible',**st)
        assert portable not in g['decisions'](db,station)
    print('Queue lifecycle passed')
    for path in ['Drive/private/1.jpg','Photos/link/1.jpg','Drive/../Photos/a/1.jpg']:
        try:g['open_media'](fd,path,uid,rules)
        except OSError:pass
        else:raise AssertionError(path)
    os.close(fd)
    print('Index tests passed')
