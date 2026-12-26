from test_gateway import g
import os,pwd,json,pathlib,threading,tempfile,socket,time
from unittest.mock import patch
uid=os.getuid()
assert uid>0
user=pwd.getpwuid(uid).pw_name
key=json.dumps([uid,user])
with tempfile.TemporaryDirectory() as d:
    env=g['connect'].__globals__
    addr='\0PhotoSweep.test.'+str(os.getpid())
    env.update(VAR=d,LOCAL_ADDRESS=addr,home=lambda u:(d,uid) if u==user else ('/nonexistent',uid+1))
    db=g['connect']()
    g['getlib'](db,key)
    root=pathlib.Path(d)
    photos=root/'Photos'
    photos.mkdir()
    for name in ['old','direct','changed','later','outside','unselected']:
        (photos/(name+'.jpg')).write_text(name)
    fd=os.open(d,os.O_PATH)
    g['index'](db,key,fd,uid)
    os.close(fd)
    for name in ['old','direct','changed','later','outside']:
        file=photos/(name+'.jpg')
        path='Photos/'+file.name
        item=g['identity'](path,file.stat())
        owner=key
        if name=='old':
            owner=json.dumps(['station',uid,user]);item=g['portable'](path,file.stat())
        if name=='outside':owner=json.dumps([uid+1,'other'])
        with db:db.execute('INSERT INTO marks VALUES(?,?,?)',(owner,item,json.dumps({'due':1 if name!='later' else 9999999999999,'ticket':name})))
    (photos/'changed.jpg').write_text('modified data')
    def task(mode):
        errors=[]
        client,conn=socket.socketpair()
        def serve():
            try:
                with conn:g['serve_account'](g['connect'](),conn)
            except Exception as e:errors.append(e)
        t=threading.Thread(target=serve,daemon=True);t.start()
        with patch.object(socket,'socket',return_value=client),patch.object(type(client),'connect',lambda self,address:None):
            try:g['scheduled_cleanup'](mode)
            except SystemExit as e:assert e.code==2
        t.join(3)
        assert not t.is_alive() and not errors,errors
    task('check')
    assert len(list(photos.iterdir()))==6
    task('run')
    assert {f.stem for f in photos.iterdir()}=={'later','changed','outside','unselected'}
    with patch('os.getuid',return_value=0):
        try:g['scheduled_cleanup']('run')
        except PermissionError:pass
        else:raise AssertionError()
print('Per-account cleanup passed')
