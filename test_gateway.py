import os, runpy, sqlite3, tempfile, unittest, pathlib, subprocess, json
from unittest.mock import patch
g=runpy.run_path('library.cgi')

class Gateway(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=pathlib.Path(tmp.name)
        self.photos=self.root/'Photos'
        self.photos.mkdir()
        self.sub=self.photos/'iPhone'
        self.sub.mkdir()
        self.file=self.sub/'test #1.JPG'
        self.file.write_bytes(b'contents')
        self.fd=os.open(self.root,g['DIR'])
        self.addCleanup(os.close,self.fd)
        self.uid=os.getuid()
    def rows(self):
        fd=g['child'](self.fd,'Photos',self.uid,True)
        try:return list(g['scan'](fd,self.uid))
        finally:os.close(fd)
    def test_owner_policy(self):
        allowed = g['allowed_owner']
        for directory in (True, False):
            self.assertTrue(allowed(1026,1026,directory))
            self.assertFalse(allowed(1026,1027,directory))
            self.assertFalse(allowed(0,0,directory))
        self.assertTrue(allowed(1026,0,True))
        self.assertFalse(allowed(1026,0,False))

    def test_synology_home_mapping(self):
        with patch.object(g['pwd'],'getpwnam') as account, patch.object(os.path,'realpath') as resolve:
            account.return_value.pw_uid=1026
            account.return_value.pw_dir='/var/services/homes/alice'
            resolve.return_value='/volume2/homes/alice'
            self.assertEqual(g['home']('alice'),('/volume2/homes/alice',1026))
            for wrong in ['/volume2/homes/bob','/volume2/homes/alice/Photos','/home']:
                resolve.return_value=wrong
                with self.assertRaises(PermissionError):
                    g['home']('alice')

    def test_boundaries(self):
        outside=self.root/'private.jpg'
        outside.touch()
        (self.photos/'link.jpg').symlink_to(outside)
        (self.photos/'sub').symlink_to(self.root)
        os.link(outside,self.photos/'hard.jpg')
        for folder in ['@eaDir','#recycle','.hidden']:
            (self.photos/folder).mkdir()
            (self.photos/folder/'img.png').touch()
        self.assertEqual(len(self.rows()),1)
        for p in ['Photos/../private.jpg','Photos/sub/private.jpg','Photos/link.jpg',
                  'Photos/hard.jpg','Photos/@eaDir/img.png','/etc/passwd','private.jpg']:
            with self.assertRaises(OSError):g['open_media'](self.fd,p,self.uid)
        with self.assertRaises(PermissionError):g['child'](self.fd,'Photos',self.uid+1,True)
    def test_change(self):
        item=self.rows()[0]
        fd=g['open_media'](self.fd,item['path'],self.uid)
        self.addCleanup(os.close,fd)
        self.assertEqual(os.read(fd,100),b'contents')
        self.file.write_bytes(b'changed file')
        self.assertNotEqual(item['id'],self.rows()[0]['id'])
        with self.assertRaises(PermissionError):g['stream'](fd,item['path'],item['id'])
    def test_users(self):
        path=self.root/'marks.db'
        db=sqlite3.connect(path)
        save=g['decisions']
        save(db,'alice','one',{'keep':True})
        save(db,'bob','one',{'due':123})
        db.close()
        db=sqlite3.connect(path)
        self.addCleanup(db.close)
        self.assertEqual(save(db,'alice'),{'one':{'keep':True}})
        save(db,'alice','one',None)
        self.assertEqual(save(db,'alice'),{})
        self.assertEqual(save(db,'bob'),{'one':{'due':123}})
        self.assertEqual(self.file.read_bytes(),b'contents')
    def test_ranges(self):
        for h,v in [('bytes=1-2',(1,3)),('bytes=2-',(2,6)),('bytes=-3',(3,6)),('bytes=0-99',(0,6))]:
            self.assertEqual(g['bounds'](h,6),v)
        for h in ['bytes=9-','bytes=-0','bytes=4-2','bytes=1-2,3-4']:
            with self.assertRaises(ValueError):g['bounds'](h,6)
    def test_disabled(self):
        self.assertIn(b'403 Forbidden',subprocess.check_output(['python3','library.cgi']))
    def test_end_to_end(self):
        from urllib.parse import urlencode
        # Replace only the DSM session and home lookup in an isolated CGI process.
        (self.root/'enabled').touch()
        helper=self.root/'auth'
        helper.write_text('#!/bin/sh\nprintf tester\n')
        helper.chmod(0o700)
        source=pathlib.Path('library.cgi').read_text().replace("VAR = '/var/packages/PhotoSweep/var'",'VAR = '+repr(str(self.root))).replace("AUTH = '/usr/syno/synoman/webman/modules/authenticate.cgi'",'AUTH = '+repr(str(helper))).replace('path,uid = home(user)','path,uid = VAR,os.getuid()')
        if not self.uid:self.skipTest('requires unprivileged account')
        def request(data=None,query='',header='1',range_='',cookie='test',token='fixture',method='GET'):
            body=json.dumps(data).encode() if data else b''
            env=dict(os.environ,HTTP_COOKIE=cookie,HTTP_X_SYNO_TOKEN=token,REQUEST_METHOD='POST' if data else method,HTTP_X_PHOTOSWEEP=header,CONTENT_LENGTH=str(len(body)),QUERY_STRING=query,HTTP_RANGE=range_)
            return subprocess.check_output(['python3','-c',source],env=env,input=body)
        def first():return json.loads(request().split(b'\r\n\r\n')[1])[0]
        self.assertIn(b'COOKIE_MISSING',request(cookie=''))
        helper.write_text('#!/bin/sh\nexit 1\n')
        self.assertIn(b'AUTH_EXIT',request())
        helper.write_text('#!/bin/sh\nexit 0\n')
        self.assertIn(b'TOKEN_ABSENT',request(token=''))
        self.assertIn(b'AUTH_REJECTED',request())
        helper.write_text('#!/bin/sh\ntest "$HTTP_X_SYNO_TOKEN" = fixture && printf tester\n')
        item=first()
        mark={"id":"a"*64,"mark":{"keep":True}}
        self.assertIn(b"403 Forbidden",request(mark,query="action=marks",header=""))
        self.assertIn(b"204 No Content",request(mark,query="action=marks"))
        self.assertIn(b"a"*64,request(query="action=marks"))
        self.assertIsNone(first()["mark"])
        self.assertIn(b"403 Forbidden",request(query="action=marks",cookie=""))
        self.assertIn(b'REQUEST',request(header=''))
        self.photos.rename(self.root/'backup')
        self.assertIn(b'PHOTOS_MISSING',request())
        diagnostic=request(query='action=list')
        self.assertIn(b'200 OK',diagnostic)
        self.assertEqual(json.loads(diagnostic.split(b'\r\n\r\n')[1]),{'photosweep':'PHOTOS_MISSING'})
        self.assertIn(b'403 Forbidden',request(query='action=list',header=''))
        (self.root/'backup').rename(self.photos)
        self.root.chmod(0o311)
        self.assertEqual(first()['id'],item['id'])
        self.root.chmod(0o700)
        self.assertIn(b'403 Forbidden',request(item,header=''))
        item['mark']={'due':12345}
        self.assertIn(b'204 No Content',request(item))
        self.assertEqual(first()['mark'],item['mark'])
        query=urlencode({k:item[k] for k in ('path','id')})
        download=request(query=query+'&download=1')
        self.assertIn(b'Content-Disposition: attachment;',download)
        self.assertEqual(download.split(b'\r\n\r\n')[1],request(query=query).split(b'\r\n\r\n')[1])
        head=request(query=query,method='HEAD')
        self.assertIn(b'Accept-Ranges: bytes',head)
        self.assertTrue(head.endswith(b'\r\n\r\n'))
        self.assertTrue(request(query=query,range_='bytes=0-1').endswith(b'\r\n\r\nco'))
        self.assertTrue(request(query=query,range_='bytes=1-3').endswith(b'\r\n\r\nont'))
        item['mark']=None
        request(item)
        self.assertIsNone(first()['mark'])
        self.assertEqual(self.file.read_bytes(),b'contents')

if __name__=='__main__':unittest.main()
