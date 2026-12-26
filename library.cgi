#!/usr/bin/python3
"""PhotoSweep DSM media gateway. Writes only package-private decisions."""
import hashlib, json, os, pwd, re, sqlite3, stat, subprocess, sys
from urllib.parse import parse_qs

VAR = '/var/packages/PhotoSweep/var'
AUTH = '/usr/syno/synoman/webman/modules/authenticate.cgi'
TYPES = dict(jpg='image/jpeg', jpeg='image/jpeg', png='image/png', gif='image/gif',
             webp='image/webp', heic='image/heic', heif='image/heif', avif='image/avif',
             mov='video/quicktime', mp4='video/mp4', webm='video/webm', m4v='video/mp4')
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

def valid(name):
    return bool(name and not name.startswith(('.', '@', '#')) and '/' not in name and '\x00' not in name)

def home(user):
    account = pwd.getpwnam(user)
    path = os.path.realpath(account.pw_dir)
    if not valid(user) or not re.fullmatch('/volume[0-9]+/homes/' + re.escape(user), path):
        raise PermissionError
    return path, account.pw_uid

def allowed_owner(uid, owner, directory):
    # Called only within a canonical, account-specific home. System-owned
    # directories may contain user files. Never serve system-owned media.
    return uid > 0 and (owner == uid or (directory and owner == 0))

def child(parent, name, uid, directory):
    if not valid(name):
        raise PermissionError
    fd = os.open(name, DIR if directory else os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
    info = os.fstat(fd)
    if (not allowed_owner(uid, info.st_uid, directory) or info.st_dev != os.fstat(parent).st_dev or
            not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1)):
        os.close(fd)
        raise PermissionError
    return fd

def open_media(root, path, uid, rules=None):
    parts = path.split('/')
    if (not selected(rules,path) if rules is not None else parts[0] != 'Photos') or len(parts)>64 or not kind(path):
        raise PermissionError
    fd = os.dup(root)
    try:
        for name in parts[:-1]:
            new = child(fd, name, uid, True)
            os.close(fd)
            fd = new
        return child(fd, parts[-1], uid, False)
    finally:
        os.close(fd)

def kind(path):
    return TYPES.get(os.path.splitext(path)[1][1:].lower())

def identity(path, info):
    fields = [path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()

def scan(fd, uid, path='Photos'):
    if path.count('/') >= 63:
        return
    with os.scandir(fd) as entries:
        for e in entries:
            if not valid(e.name):
                continue
            full = path + '/' + e.name
            try:
                if e.is_dir(follow_symlinks=False):
                    sub = child(fd, e.name, uid, True)
                    try:
                        yield from scan(sub, uid, full)
                    finally:
                        os.close(sub)
                elif kind(full) and e.is_file(follow_symlinks=False):
                    info = e.stat(follow_symlinks=False)
                    if info.st_uid == uid and info.st_nlink == 1 and info.st_dev == os.fstat(fd).st_dev:
                        yield dict(path=full, name=e.name, id=identity(full, info),
                                   video=kind(full).startswith('video'), size=info.st_size)
            except OSError:
                continue

def respond(status, mime, extra=''):
    sys.stdout.write('Status: '+status+'\r\nContent-Type: '+mime+'\r\nCache-Control: private, no-store\r\nX-Content-Type-Options: nosniff\r\nCross-Origin-Resource-Policy: same-origin\r\n'+extra+'\r\n')
    sys.stdout.flush()

def bounds(header, size):
    if not header:
        return 0, size
    match = re.fullmatch(r'bytes=([0-9]*)-([0-9]*)', header)
    if not match or not any(match.groups()):
        raise ValueError
    a,b = match.groups()
    start = int(a) if a else max(0, size-int(b))
    end = min(size, int(b)+1) if a and b else size
    if start >= end:
        raise ValueError
    return start, end

def stream(fd, path, expected, download=False):
    info = os.fstat(fd)
    if identity(path, info) != expected:
        raise PermissionError
    size = info.st_size
    header = os.getenv('HTTP_RANGE')
    try:
        start,end = bounds(header,size)
    except ValueError:
        return respond('416 Range Not Satisfiable','text/plain',f'Content-Range: bytes */{size}\r\n')
    extra = f'X-PhotoSweep-Modified: {int(info.st_mtime)}\r\nAccept-Ranges: bytes\r\nContent-Length: {end-start}\r\n'
    if download:
        from urllib.parse import quote
        extra+="Content-Disposition: attachment; filename*=UTF-8''"+quote(os.path.basename(path),safe='')+"\r\n"
    if header:
        extra += f'Content-Range: bytes {start}-{end-1}/{size}\r\n'
    respond('206 Partial Content' if header else '200 OK', kind(path), extra)
    if os.getenv('REQUEST_METHOD')=='HEAD':return
    os.lseek(fd,start,0)
    while start < end:
        chunk = os.read(fd,min(end-start,262144))
        if not chunk:
            break
        sys.stdout.buffer.write(chunk)
        start += len(chunk)

def decisions(db, owner, item=None, mark=None):
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS marks(owner TEXT, item TEXT, value TEXT, PRIMARY KEY(owner,item))')
        if item is None:
            return {k:json.loads(v) for k,v in db.execute('SELECT item,value FROM marks WHERE owner=?',(owner,))}
        if mark is None:
            db.execute('DELETE FROM marks WHERE owner=? AND item=?',(owner,item))
        elif mark == {'keep':True} or (isinstance(mark,dict) and list(mark)==['due'] and type(mark['due']) is int):
            db.execute('INSERT OR REPLACE INTO marks VALUES(?,?,?)',(owner,item,json.dumps(mark)))
        else:
            raise ValueError

stage = 'PACKAGE'

def station_marks(uid,user):
    """Metadata only. File Station alone authorizes and serves the media."""
    global stage
    stage = 'REQUEST'
    if uid <= 0 or os.getenv('HTTP_X_PHOTOSWEEP') != '1':
        raise PermissionError
    owner = json.dumps(['station',uid,user])
    stage = 'DATABASE'
    db = sqlite3.connect(VAR+'/reviews.sqlite')
    if os.getenv('REQUEST_METHOD') == 'GET':
        marks = decisions(db,owner)
        respond('200 OK','application/json')
        print(json.dumps({'marks':marks}))
        return
    stage = 'REQUEST'
    if os.getenv('REQUEST_METHOD') != 'POST' or not 0 < int(os.getenv('CONTENT_LENGTH','0')) <= 16384:
        raise PermissionError
    data = json.loads(sys.stdin.buffer.read(int(os.environ['CONTENT_LENGTH'])))
    if not re.fullmatch('[a-f0-9]{64}',data['id']):
        raise ValueError
    decisions(db,owner,data['id'],data['mark'])
    if data['mark']=={'keep':True} or data['mark'] is None:
        db=connect()
        key=json.dumps([uid,user])
        with db:
            for row in db.execute('SELECT id FROM media WHERE owner=? AND portable=?',(key,data['id'])):
                db.execute('DELETE FROM marks WHERE owner=? AND item=? AND value LIKE ?', (key,row[0],'%"keep"%'))
                if data['mark']:db.execute('INSERT OR IGNORE INTO marks VALUES(?,?,?)',(key,row[0],json.dumps(data['mark'])))
    respond('204 No Content','text/plain')

"""Per-account index for the authenticated gateway and low-priority scanner."""
import os, json, sqlite3, time, hashlib, stat, fcntl, contextlib, secrets, sys
from urllib.parse import parse_qs
from contextlib import contextmanager

def connect():
    db=sqlite3.connect(VAR+'/reviews.sqlite',timeout=10)
    db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS marks(owner TEXT,item TEXT,value TEXT,PRIMARY KEY(owner,item));
    CREATE TABLE IF NOT EXISTS libraries(owner TEXT PRIMARY KEY,rules TEXT,rev INTEGER DEFAULT 1,
       scanned INTEGER DEFAULT 0,status TEXT DEFAULT 'waiting',skipped INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS media(owner TEXT,id TEXT,path TEXT,size INTEGER,video INTEGER,
       generation TEXT,PRIMARY KEY(owner,id));
    CREATE INDEX IF NOT EXISTS bypath ON media(owner,path);
    CREATE TABLE IF NOT EXISTS later(owner TEXT,item TEXT,stamp INTEGER,PRIMARY KEY(owner,item));
    CREATE TABLE IF NOT EXISTS prefs(owner TEXT PRIMARY KEY,value TEXT);
    """)
    if db.execute('PRAGMA user_version').fetchone()[0]==0:
        with db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('PRAGMA user_version').fetchone()[0]==0:
                db.execute('ALTER TABLE media ADD COLUMN portable TEXT')
                db.execute('CREATE INDEX portable_media ON media(owner,portable)')
                db.execute("UPDATE libraries SET scanned=0,status='waiting',rev=rev+1")
                db.execute('PRAGMA user_version=1')
    if db.execute('PRAGMA user_version').fetchone()[0]==1:migrate_holds(db)
    return db

def portable(path,s):
    # Match 0.3.1 File Station's JSON.stringify, including non-ASCII names.
    raw=json.dumps(['/home/'+path,s.st_size,s.st_mtime_ns//1000000000],ensure_ascii=False,separators=(',',':'))
    return hashlib.sha256(raw.encode()).hexdigest()

def clean(p):
    return isinstance(p,str) and 0<len(p)<=3000 and len(p.split('/'))<64 and all(valid(n) for n in p.split('/'))

def selected(rules,p):
    while p:
        if p in rules:return rules[p]
        p=p.rpartition('/')[0]
    return False

def bases(rules):
    return [p for p in rules if rules[p] and not selected(rules,p.rpartition('/')[0])]

def getlib(db,key):
    with db:
        db.execute("""INSERT OR IGNORE INTO libraries(owner,rules) VALUES(?,?)""",(key,'{"Photos":true}'))
    return db.execute('SELECT * FROM libraries WHERE owner=?',(key,)).fetchone()

def configure(db,key,rules):
    if not isinstance(rules,dict) or len(rules)>256 or not all(clean(p) and type(v)==bool for p,v in rules.items()):
        raise ValueError
    with db:
        db.execute("UPDATE libraries SET rules=?,rev=rev+1,scanned=0,status='waiting',skipped=0 WHERE owner=?",(json.dumps(rules),key))
        db.execute('DELETE FROM media WHERE owner=?',(key,))

@contextmanager
def folder(root,p,uid):
    fd=os.dup(root)
    try:
        if p and not clean(p):raise PermissionError
        if not p:
            new=os.open('.',DIR,dir_fd=fd)
            os.close(fd);fd=new
        else:
            for name in p.split('/'):
                new=child(fd,name,uid,True)
                os.close(fd);fd=new
        yield fd
    finally:os.close(fd)

def walk_media(root,uid,rules,errors):
    rng=secrets.SystemRandom()
    stack=bases(rules)
    while stack:
        i=rng.randrange(len(stack))
        stack[i],stack[-1]=stack[-1],stack[i]
        p=stack.pop()
        try:
            with folder(root,p,uid) as fd,os.scandir(fd) as entries:
                dev=os.fstat(fd).st_dev
                shuffled=list(entries)
                rng.shuffle(shuffled)
                for e in shuffled:
                    if not valid(e.name):continue
                    path=p+'/'+e.name
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if clean(path) and rules.get(path,True):stack.append(path)
                        elif kind(path) and e.is_file(follow_symlinks=False):
                            s=e.stat(follow_symlinks=False)
                            if s.st_dev==dev and s.st_uid==uid and s.st_nlink==1:
                                yield identity(path,s),path,s.st_size,int(kind(path).startswith('video')),portable(path,s)
                            else:errors[0]+=1
                    except OSError:errors[0]+=1
        except OSError:errors[0]+=1

def roots(user,uid):
    path,current=home(user)
    if uid<=0 or current!=uid:raise PermissionError
    root=os.open(path,os.O_PATH|os.O_DIRECTORY|os.O_NOFOLLOW)
    if not allowed_owner(uid,os.fstat(root).st_uid,True):
        os.close(root);raise PermissionError
    return root

def index(db,key,root,uid):
    lib=getlib(db,key)
    station_key=json.dumps(['station',*json.loads(key)])
    gen=secrets.token_hex(12)
    errors=[0]
    batch=[]
    limit=12
    def flush(final):
        with db:
            change=db.execute('UPDATE libraries SET status=?,skipped=?,scanned=? WHERE owner=? AND rev=?',
                ('ready' if final else 'scanning',errors[0],int(time.time()) if final else 0,key,lib['rev']))
            if not change.rowcount:return False
            db.executemany('INSERT OR REPLACE INTO media VALUES(?,?,?,?,?,?,?)',batch)
            # Bridge old direct keeps before obsolete index entries disappear.
            db.executemany("""INSERT OR IGNORE INTO marks SELECT ?,?,value FROM marks
                WHERE owner=? AND item=? AND (value LIKE '%"keep"%' OR value LIKE '%"ticket"%')""",
                ((station_key,r[-1],key,r[1]) for r in batch))
            db.executemany("""INSERT OR IGNORE INTO marks SELECT ?,?,value FROM marks
                WHERE owner=? AND item=? AND (value LIKE '%"keep"%' OR value LIKE '%"ticket"%')""",
                ((key,r[1],station_key,r[-1]) for r in batch))
            if final:db.execute('DELETE FROM media WHERE owner=? AND generation<>?',(key,gen))
        batch.clear()
        return True
    if not flush(False):return
    for row in walk_media(root,uid,json.loads(lib['rules']),errors):
        batch.append((key,*row[:-1],gen,row[-1]))
        if len(batch)>=limit:
            if not flush(False):return
            limit=384
    flush(True)

def migrate_holds(db):
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('PRAGMA user_version').fetchone()[0]!=1:return
        for owner,item,value in db.execute("""SELECT owner,item,value FROM marks WHERE value LIKE '%"due"%'""").fetchall():
            mark=json.loads(value)
            if type(mark.get('due')) is int and mark['due']>0 and not mark.get('ticket'):
                mark['ticket']=secrets.token_hex(16)
                db.execute('UPDATE marks SET value=? WHERE owner=? AND item=?',(json.dumps(mark),owner,item))
        db.execute('PRAGMA user_version=2')

def expire(db):
    """Serialize with Restore. Only process indexed, unchanged, user-owned media."""
    now=int(time.time()*1000)
    jobs=db.execute("""SELECT a.owner,a.item,a.value FROM marks a
        WHERE a.value LIKE '%"ticket"%'""").fetchall()
    for key,item,value in jobs:
        try:
            mark=json.loads(value)
            if type(mark.get('due')) is not int or not 0<mark['due']<=now:continue
            ids=json.loads(key)
            if len(ids)!=2:continue
            uid,user=ids
            other=json.dumps(['station',uid,user])
            with db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute("""SELECT m.path,m.portable,l.rules FROM media m JOIN libraries l ON m.owner=l.owner
                  JOIN marks a ON m.owner=a.owner AND m.id=a.item
                  WHERE m.owner=? AND m.id=? AND a.value=?""",(key,item,value)).fetchone()
                if not row:continue
                path,portable_id,raw=row
                if not clean(path) or not kind(path) or not selected(json.loads(raw),path):continue
                peer=db.execute('SELECT value FROM marks WHERE owner=? AND item=?',(other,portable_id)).fetchone()
                if peer and json.loads(peer[0])!=mark:continue
                root=roots(user,uid)
                try:
                    parent,_,name=path.rpartition('/')
                    with folder(root,parent,uid) as directory:
                        fd=child(directory,name,uid,False)
                        try:
                            st=os.fstat(fd)
                            if identity(path,st)!=item or portable(path,st)!=portable_id:continue
                            last=os.stat(name,dir_fd=directory,follow_symlinks=False)
                            if last.st_nlink!=1 or last.st_uid!=uid or identity(path,last)!=item:continue
                            os.unlink(name,dir_fd=directory)
                        finally:os.close(fd)
                finally:os.close(root)
                db.execute('DELETE FROM media WHERE owner=? AND id=?',(key,item))
                db.executemany('DELETE FROM marks WHERE owner=? AND item=?',[(key,item),(other,portable_id)])
        except (OSError,ValueError,KeyError,sqlite3.Error):
            continue

# Optional DSM Task Scheduler bridge. Local Linux sockets only, no network listener.
import socket,struct,threading
LOCAL_ADDRESS='\0PhotoSweep.cleanup.v1'

def peer_uid(sock):
    return struct.unpack('3i',sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]

def send_line(sock,data):
    sock.sendall((json.dumps(data)+'\n').encode())

def read_line(f):
    raw=f.readline(65537)
    if not raw.endswith(b'\n') or len(raw)>65536:raise ValueError
    return json.loads(raw)

def serve_account(db,sock):
    uid=peer_uid(sock)
    if uid<=0:raise PermissionError
    user=pwd.getpwuid(uid).pw_name
    if home(user)[1]!=uid:raise PermissionError
    key=json.dumps([uid,user])
    other=json.dumps(['station',uid,user])
    def rules():
        row=db.execute('SELECT rules FROM libraries WHERE owner=?',(key,)).fetchone()
        if not row:raise PermissionError
        return json.loads(row[0])
    def decision(owner,item):
        r=db.execute('SELECT value FROM marks WHERE owner=? AND item=?',(owner,item)).fetchone()
        return json.loads(r[0]) if r else None
    with sock.makefile('rb') as f:
        mode=read_line(f)
        if mode not in ('check','run'):raise ValueError
        active=rules()
        send_line(sock,active)
        # Old File Station records contain hashes only. The helper resolves them
        # locally in its own selected directories when the hold has expired.
        now=int(time.time()*1000)
        pending={}
        for owner,item,value in db.execute("""SELECT owner,item,value FROM marks
                WHERE owner IN (?,?) AND value LIKE '%"ticket"%'""",(key,other)):
            m=json.loads(value)
            if type(m.get('due')) is not int or not 0<m['due']<=now:continue
            record=pending.setdefault(m['ticket'],[m,None,None,None])
            if owner==key:
                record[1]=item
                row=db.execute('SELECT path,portable FROM media WHERE owner=? AND id=?',(key,item)).fetchone()
                if row:record[3],record[2]=row
            else:record[2]=item
            if m.get('path'):record[3]=m['path']
        for ticket,(m,direct,port,path) in pending.items():
            send_line(sock,[ticket,direct,port,path])
        send_line(sock,None)
        sock.settimeout(900)
        while True:
            request=read_line(f)
            if request is None:
                send_line(sock,'done')
                return
            ticket,path=request
            m,direct,port,expected=pending.pop(ticket)
            if mode!='run' or not clean(path) or not kind(path) or (expected and expected!=path):
                raise PermissionError
            with db:
                db.execute('BEGIN IMMEDIATE')
                pairs=[]
                if direct:pairs.append((key,direct))
                if port:pairs.append((other,port))
                values=[decision(*pair) for pair in pairs]
                if (not selected(rules(),path) or m not in values or
                    any(v not in (None,m) for v in values) or m['due']>int(time.time()*1000)):
                    send_line(sock,False)
                    continue
                # Keep the authorization interval short and serialize with Restore.
                sock.settimeout(3)
                send_line(sock,True)
                removed=read_line(f)
                sock.settimeout(900)
                if removed is True:
                    db.executemany('DELETE FROM marks WHERE owner=? AND item=?',pairs)
                    db.execute('DELETE FROM media WHERE owner=? AND path=? AND (id=? OR portable=?)',
                               (key,path,direct,port))
            send_line(sock,'recorded')

def cleanup_listener():
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
        listener.bind(LOCAL_ADDRESS)
        listener.listen(8)
        db=connect()
        while True:
            client,_=listener.accept()
            with client:
                client.settimeout(5)
                try:serve_account(db,client)
                except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):pass

def scheduled_cleanup(mode):
    uid=os.getuid()
    if not uid or uid!=os.geteuid():raise PermissionError('Run as the home owner')
    user=pwd.getpwuid(uid).pw_name
    root=roots(user,uid)
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
            sock.settimeout(30)
            sock.connect(LOCAL_ADDRESS)
            if peer_uid(sock)!=os.stat(VAR).st_uid:raise PermissionError('Wrong package identity')
            send_line(sock,mode)
            with sock.makefile('rb') as f:
                rules=read_line(f)
                print('PhotoSweep',user,mode,flush=True)
                failures=0
                for base in bases(rules):
                    try:
                        with folder(root,base,uid) as fd:
                            if not os.access('.',os.W_OK|os.X_OK,dir_fd=fd):raise PermissionError
                        print('Writable',repr(base))
                    except OSError:
                        print('Check access',repr(base));failures+=1
                jobs=[]
                while True:
                    job=read_line(f)
                    if job is None:break
                    jobs.append(job)
                missing={j[1] or j[2]:j for j in jobs if not j[3]}
                if missing:
                    errors=[0]
                    for item,path,size,video,port in walk_media(root,uid,rules,errors):
                        for identifier in (item,port):
                            if identifier in missing:missing.pop(identifier)[3]=path
                        if not missing:break
                removed=0
                for ticket,direct,port,path in jobs:
                    if not path or not clean(path) or not kind(path) or not selected(rules,path):
                        failures+=1;continue
                    parent,_,name=path.rpartition('/')
                    try:
                        with folder(root,parent,uid) as directory:
                            fd=child(directory,name,uid,False)
                            try:
                                st=os.fstat(fd)
                                if ((direct and identity(path,st)!=direct) or
                                    (port and portable(path,st)!=port) or not (port or direct)):
                                    raise PermissionError
                                if not os.access('.',os.W_OK|os.X_OK,dir_fd=directory):raise PermissionError
                                if mode=='check':continue
                                send_line(sock,[ticket,path])
                                if read_line(f) is not True:
                                    failures+=1;continue
                                ok=False
                                try:
                                    last=os.stat(name,dir_fd=directory,follow_symlinks=False)
                                    if last.st_uid==uid and last.st_nlink==1 and identity(path,last)==identity(path,st):
                                        os.unlink(name,dir_fd=directory)
                                        removed+=1;ok=True
                                finally:
                                    send_line(sock,ok)
                                    if read_line(f)!='recorded':raise ValueError
                                if not ok:failures+=1
                            finally:os.close(fd)
                    except OSError:failures+=1
                send_line(sock,None)
                if read_line(f)!='done':raise ValueError
                print('Due',len(jobs),'Deleted',removed,'Access or identity issues',failures)
                if failures:raise SystemExit(2)
    finally:os.close(root)

def worker():
    os.umask(0o077)
    os.nice(10)
    with open(VAR+'/scanner.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        db=connect()
        threading.Thread(target=cleanup_listener,daemon=True).start()
        deadline=0
        while os.path.isfile(VAR+'/enabled'):
            if time.monotonic()>=deadline:
                expire(db)
                deadline=time.monotonic()+300
            for job in db.execute('SELECT owner FROM libraries WHERE scanned<? ORDER BY scanned',(int(time.time())-900,)).fetchall():
                key=job[0]
                try:
                    uid,user=json.loads(key)
                    root=roots(user,uid)
                    try:index(db,key,root,uid)
                    finally:os.close(root)
                except (ValueError,KeyError,OSError,sqlite3.Error):
                    with db:db.execute("UPDATE libraries SET status='unavailable',scanned=? WHERE owner=?",(int(time.time()),key))
            time.sleep(2)

def answer(obj):
    respond('200 OK','application/json')
    print(json.dumps(obj))

def payload():
    if os.getenv('REQUEST_METHOD')!='POST':raise PermissionError
    n=int(os.getenv('CONTENT_LENGTH','0'))
    if not 0<n<=65536:raise ValueError
    obj=json.loads(sys.stdin.buffer.read(n))
    if not isinstance(obj,dict):raise ValueError
    return obj

def queue_action(db,key,uid,user,rules,action,obj):
    """The gateway only validates and records decisions. DSM authorizes each file operation."""
    item=obj['id']
    path=obj['path']
    if not clean(path) or not kind(path) or not selected(rules,path) or not re.fullmatch('[0-9a-f]{64}',item):
        raise PermissionError
    station=obj.get('station') is True
    station_key=json.dumps(['station',uid,user])
    account=hashlib.sha256(key.encode()).hexdigest()[:24]
    if obj.get('account')!=account:raise PermissionError
    now=int(time.time()*1000)
    with db:
        db.execute('BEGIN IMMEDIATE')
        if station:
            portable_id=item
            row=db.execute('SELECT id FROM media WHERE owner=? AND path=? AND portable=?',(key,path,item)).fetchone()
            direct=row[0] if row else None
        else:
            row=db.execute('SELECT portable FROM media WHERE owner=? AND path=? AND id=?',(key,path,item)).fetchone()
            if not row or not row[0]:raise PermissionError
            direct=item
            portable_id=row[0]
            if action not in ('completed','cancel'):
                root=roots(user,uid)
                try:
                    fd=open_media(root,path,uid,rules)
                    try:
                        if identity(path,os.fstat(fd))!=item:raise PermissionError
                    finally:os.close(fd)
                finally:os.close(root)
        pairs=[(station_key,portable_id)]
        if direct:pairs.append((key,direct))
        def current(pair):
            saved=db.execute('SELECT value FROM marks WHERE owner=? AND item=?',pair).fetchone()
            return json.loads(saved[0]) if saved else None
        previous=current((station_key if station else key,item))
        if action=='schedule':
            if previous and previous.get('ticket'):return previous
            if any((current(pair) or {}).get('keep') for pair in pairs):raise PermissionError
            mark={'due':now+30*86400000,'ticket':secrets.token_hex(16)}
            if station:mark['path']=path
            for pair in pairs:
                db.execute('INSERT OR REPLACE INTO marks VALUES(?,?,?)',(*pair,json.dumps(mark)))
                db.execute('DELETE FROM later WHERE owner=? AND item=?',pair)
            return mark
        if not previous or not previous.get('ticket') or previous['ticket']!=obj.get('ticket'):
            raise PermissionError
        if action!='cancel':
            if previous['due']>now or any(current(pair) not in (None,previous) for pair in pairs):raise PermissionError
            if action=='eligible':return {'portable':portable_id}
            db.execute('DELETE FROM media WHERE owner=? AND path=? AND portable=?',(key,path,portable_id))
        for pair in pairs:
            if current(pair)==previous:db.execute('DELETE FROM marks WHERE owner=? AND item=?',pair)
        return {'ok':True}

def v3(user,uid,q):
    global stage
    stage='REQUEST'
    if uid<=0 or os.getenv('HTTP_X_PHOTOSWEEP')!='1':raise PermissionError
    key=json.dumps([uid,user])
    action=q['v3'][0]
    db=connect()
    lib=getlib(db,key)
    rules=json.loads(lib['rules'])
    if action in ('schedule','cancel','eligible','completed'):
        return answer(queue_action(db,key,uid,user,rules,action,payload()))
    if action=='settings':
        obj=payload()
        if 'rules' in obj:configure(db,key,obj['rules'])
        if 'prefs' in obj:
            with db:db.execute('INSERT OR REPLACE INTO prefs VALUES(?,?)',(key,json.dumps(obj['prefs'])))
        if obj.get('refresh'):
            with db:db.execute("UPDATE libraries SET rev=rev+1,scanned=0,status='waiting' WHERE owner=?",(key,))
        return answer({'ok':True})
    if action=='start':
        pref=db.execute('SELECT value FROM prefs WHERE owner=?',(key,)).fetchone()
        return answer(dict(rules=rules,prefs=json.loads(pref[0]) if pref else {},account=hashlib.sha256(key.encode()).hexdigest()[:24]))
    stage='HOME_ACCESS'
    root=roots(user,uid)
    try:
        if action=='folders':
            p=q.get('dir',[''])[0]
            with folder(root,p,uid) as fd,os.scandir(fd) as entries:
                names=sorted(e.name for e in entries if valid(e.name) and e.is_dir(follow_symlinks=False) and allowed_owner(uid,e.stat(follow_symlinks=False).st_uid,True))
            return answer(dict(names=names))
        if action=='review':
            obj=payload()
            item=obj['id']
            row=db.execute('SELECT path,portable FROM media WHERE owner=? AND id=?',(key,item)).fetchone()
            mark=obj.get('mark')
            if mark is not None:
                if not row:raise PermissionError
                fd=open_media(root,row[0],uid,rules)
                try:
                    if identity(row[0],os.fstat(fd))!=item:raise PermissionError
                finally:os.close(fd)
            if obj.get('skip'):
                with db:db.execute('INSERT OR REPLACE INTO later VALUES(?,?,?)',(key,item,int(time.time()*1000)))
            else:
                decisions(db,key,item,mark)
                if row and row[1] and (mark is None or mark=={'keep':True}):
                    station_key=json.dumps(['station',uid,user])
                    with db:
                        db.execute('DELETE FROM marks WHERE owner=? AND item=? AND value LIKE ?', (station_key,row[1],'%"keep"%'))
                        if mark:db.execute('INSERT OR IGNORE INTO marks VALUES(?,?,?)',(station_key,row[1],json.dumps(mark)))
                with db:db.execute('DELETE FROM later WHERE owner=? AND item=?',(key,item))
            return answer({'ok':True})
        if action!='page':raise ValueError
        opts=payload()
        scope=opts.get('scope','')
        if scope and not clean(scope):raise ValueError
        source=' FROM media m LEFT JOIN marks a ON m.owner=a.owner AND m.id=a.item '
        where=' WHERE m.owner=?'
        args=[key]
        if scope:
            where+=' AND substr(m.path,1,?)=?'
            args.extend([len(scope)+1,scope+'/'])
        if opts.get('type') in ('photo','video'):
            where+=' AND m.video=?'
            args.append(int(opts['type']=='video'))
        if opts.get('mode')=='large':where+=' AND m.size>=10485760'
        if opts.get('mode')=='screens':where+=" AND lower(m.path) LIKE '%screenshot%'"
        if opts.get('mode')=='duplicates':
            where+=' AND m.size IN (SELECT size FROM media WHERE owner=? GROUP BY size HAVING count(*)>1)'
            args.append(key)
        if opts.get('stats'):
            rows=db.execute("SELECT m.path,m.video,m.size"+source+where,args)
            totals={}
            for p,v,s in rows:
                d=p.rpartition('/')[0]
                while d:
                    counts=totals.setdefault(d,[0,0,0])
                    counts[v]+=1;counts[2]+=s
                    d=d.rpartition('/')[0]
            return answer({'totals':totals})
        totals=db.execute("""SELECT count(*),count(a.item),coalesce(sum(a.value LIKE '%"due"%'),0),coalesce(sum(CASE WHEN a.value LIKE '%"due"%' THEN m.size ELSE 0 END),0)"""+source+where,args).fetchone()
        source+=' LEFT JOIN later l ON m.owner=l.owner AND m.id=l.item '
        trash=opts.get('trash')
        where+= """ AND a.value LIKE '%"due"%'""" if trash else ' AND a.item IS NULL'
        order={'large':'m.size DESC','path':'m.path','duplicates':'m.size DESC,m.path'}.get(opts.get('mode'),'m.id')
        if trash:order="""(a.value NOT LIKE '%"ticket"%'),a.value"""
        if not trash and order=='m.id':order='random()'
        offset=max(0,int(opts.get('offset',0))) if trash else 0
        query='SELECT m.id,m.path,m.video,m.size,a.value'+source+where+' ORDER BY coalesce(l.stamp,0),'+order+',m.id LIMIT 50 OFFSET ?'
        rows=[dict(id=i,path=p,name=p.split('/')[-1],video=bool(v),size=s,mark=json.loads(a) if a else None)
              for i,p,v,s,a in db.execute(query,args+[offset])]
        empty=not db.execute('SELECT 1 FROM media WHERE owner=? LIMIT 1',(key,)).fetchone()
        return answer(dict(rows=rows,counts=list(totals),status=lib['status'],skipped=lib['skipped'],empty=empty))
    finally:os.close(root)

def main():
    global stage
    os.umask(0o077)
    try:
        os.stat(VAR+'/enabled')
    except PermissionError:
        stage = 'PACKAGE_ACCESS'
        raise
    if not os.path.isfile(VAR+'/enabled'):
        raise PermissionError
    stage = "COOKIE_MISSING"
    if not os.environ.get("HTTP_COOKIE"):
        raise PermissionError
    stage = "AUTH_HELPER"
    try:
        # Preserve the original DSM CGI environment and leave the POST body intact.
        result = subprocess.run([AUTH], timeout=8, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        stage = "AUTH_TIMEOUT"
        raise
    stage = "AUTH_EXIT"
    if result.returncode:
        raise PermissionError
    stage = "AUTH_REJECTED" if os.getenv("HTTP_X_SYNO_TOKEN") else "TOKEN_ABSENT"
    user = result.stdout.decode().rstrip('\r\n')
    if not valid(user) or any(ord(c)<32 for c in user):
        raise PermissionError
    stage = "HOME_MAP"
    path,uid = home(user)
    query=parse_qs(os.getenv('QUERY_STRING',''),max_num_fields=5)
    if 'v3' in query:return v3(user,uid,query)
    if os.getenv('QUERY_STRING') == 'action=marks':
        return station_marks(uid,user)
    stage = "HOME_ACCESS"
    # Traversal is enough. Never enumerate the home directory.
    root = os.open(path,os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
    stage = "HOME_OWNER"
    if uid == 0:
        stage = 'ACCOUNT_ROOT'
        raise PermissionError
    if not allowed_owner(uid, os.fstat(root).st_uid, True):
        raise PermissionError
    stage = 'REQUEST'
    q = parse_qs(os.getenv('QUERY_STRING',''),max_num_fields=5)
    method = os.getenv('REQUEST_METHOD')
    if method in ('GET','HEAD') and 'path' in q:
        file = q['path'][0]
        rules=json.loads(getlib(connect(),json.dumps([uid,user]))['rules'])
        return stream(open_media(root,file,uid,rules),file,q['id'][0],q.get('download')==['1'])
    if os.getenv('HTTP_X_PHOTOSWEEP') != '1':
        raise PermissionError
    stage = "DATABASE"
    db = sqlite3.connect(VAR+'/reviews.sqlite')
    owner = json.dumps([uid,user])
    if method=='POST':
        length = int(os.getenv('CONTENT_LENGTH','0'))
        if not 0 < length <= 16384:
            raise ValueError
        payload = json.loads(sys.stdin.buffer.read(length))
        file = payload['path']
        item = identity(file,os.fstat(open_media(root,file,uid)))
        if item != payload['id']:
            raise PermissionError
        decisions(db,owner,item,payload['mark'])
        return respond('204 No Content','text/plain')
    if method != 'GET':
        raise PermissionError
    stage = "PHOTOS_ACCESS"
    try:
        photos = child(root,'Photos',uid,True)
    except PermissionError as error:
        if error.errno is None:
            stage = 'PHOTOS_BOUNDARY'
        raise
    except FileNotFoundError:
        stage = "PHOTOS_MISSING" 
        raise
    stage = "SCAN"
    rows = sorted(scan(photos,uid), key=lambda x:x['path'])
    stage = "DATABASE"
    saved = decisions(db,owner)
    result = json.dumps([dict(x,mark=saved.get(x['id'])) for x in rows])
    respond('200 OK','application/json')
    print(result)

if __name__ == '__main__':
    if sys.argv[1:] in (['--check-home'],['--clean-home']) and 'REQUEST_METHOD' not in os.environ:
        scheduled_cleanup('check' if sys.argv[1]=='--check-home' else 'run')
        sys.exit()
    if sys.argv[1:]==['--worker'] and 'REQUEST_METHOD' not in os.environ:
        worker()
        sys.exit()
    try:
        main()
    except BrokenPipeError:
        pass
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError, sqlite3.Error):
        # A list request can return a typed failure without an HTTP error
        # page replacing the body. Never return any rows on failure.
        listing = (os.getenv('REQUEST_METHOD') == 'GET' and
                   os.getenv('QUERY_STRING') == 'action=list' and
                   os.getenv('HTTP_X_PHOTOSWEEP') == '1')
        listing=listing or (os.getenv('QUERY_STRING','').startswith('v3=') and os.getenv('HTTP_X_PHOTOSWEEP')=='1')
        respond('200 OK' if listing else '403 Forbidden','application/json')
        print(json.dumps({'photosweep':stage}))
