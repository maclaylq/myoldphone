"""离线数据边界、授权条件和本机加密传输校验。"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import ssl
import sys
import tempfile
import time
import unittest
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sources import Usage, Claude, badge, quota_windows
from host import Feed, USB, Server, prepare

class Checks(unittest.TestCase):
    def test_rolling(self):
        now = int(time.time())
        def event(ts,total,delta):
            data = {'type':'token_count','rate_limits': {'limit_id':'codex','primary':{
                   'used_percent':83,'window_minutes':10080,'resets_at':now+86400}},
                   'info':{'total_token_usage':{'total_tokens':total},
                   'last_token_usage':{'total_tokens':delta,'cached_input_tokens':delta//2}}}
            return json.dumps({'timestamp':datetime.fromtimestamp(ts,timezone.utc).isoformat(),
                    'payload':data})+'\n'
        with tempfile.TemporaryDirectory() as temp:
            reader=Usage(temp)
            a, b = [Path(temp)/p for p in ('sessions','archived_sessions')]
            a.mkdir()
            b.mkdir()
            path = a/'one.jsonl'
            path.write_text(event(now-86500,90000,90000)+event(now-86395,91000,1000)*2)
            (b/'two.jsonl').write_text(event(now-180,128,128))
            os.link(path,b/'hard.jsonl')
            self.assertEqual(reader.sample(now)['tokens'],1128)
            with path.open('a') as f:
                f.write(event(now,91105,105)+event(now,91115,10).strip())
            self.assertEqual(reader.sample(now+2)['tokens'],1128)
            self.assertEqual(reader.sample(now+16)['tokens'],233)
            with path.open('a') as f:
                f.write('\n')
            path.rename(b/'moved.jsonl')
            self.assertEqual(reader.sample(now+32)['tokens'],243)
            self.assertEqual(reader.sample(now+32)['windows'],{'10080':{'left':17,'reset':(now+86400)*1000}})
            (b/'moved.jsonl').write_text(event(now+35,170,170))
            self.assertEqual(reader.sample(now+50)['tokens'],298)
            self.assertEqual(reader.sample(now+86500)['tokens'],0)

    def test_limits(self):
        now=int(time.time())
        def w(minutes,pct):
            return {'used_percent':pct,'window_minutes':minutes,'resets_at':now+20}
        def window(a,b=None,name='codex'):
            return quota_windows({'rate_limits':{'primary':a,'secondary':b,'limit_id':name}},now)
        self.assertEqual(window(w(10080,0),w(300,32))['300']['left'],68)
        self.assertEqual(list(window(w(10080,1))),['10080'])
        self.assertIsNone(window(w(300,48),name='other'))
        self.assertIsNone(window(w(300,-1),w(300,105)))
        self.assertIsNone(window(w(600,27)))

    def test_badge(self):
        self.assertEqual([badge(n) for n in [None,'0','1','3','99+','100','2+','提示正文']],
                         ['','','1','3','99+','99+','2+','•'])

    def test_attention(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            reader=Claude(folder)
            def read(status, now):
                (folder/'test.json').write_text(json.dumps(dict(pid=os.getpid(),status=status,
                        name="项目",waitingFor="正文",sessionId="会话")))
                return reader.sample(now)
            self.assertEqual(read('busy',1), {'waiting':0,'completed':0})
            self.assertEqual(read('waiting',2), {'waiting':1,'completed':0})
            self.assertEqual(read('busy',3), {'waiting':0,'completed':0})
            self.assertEqual(read('idle',4), {'waiting':0,'completed':4000})
            self.assertEqual(read('idle',5), {'waiting':0,'completed':4000})

    def test_link(self):
        class Fake:
            def snapshot(self):
                return {'locked':True}
        import host
        with tempfile.TemporaryDirectory() as temp:
            old=host.PRIVATE
            self.addCleanup(setattr,host,'PRIVATE',old)
            host.PRIVATE = Path(temp)
            prepare()
            feed=Feed(Fake(),'client')
            code=feed.arm()
            self.assertIsNone(feed.read('wifi','/pair','Bearer '+code))
            self.assertEqual(feed.read('usb','/pair','Bearer '+code)['token'],'client')
            self.assertIsNone(feed.read('usb','/pair','Bearer '+code))
            self.assertIsNone(feed.read('usb','/snapshot',''))
            self.assertIsNone(feed.read('usb','/control','Bearer client'))
            self.assertEqual(feed.read('wifi','/snapshot','Bearer client'),{'locked':True,'route':'wifi'})
            with Server(USB,feed,0) as server:
                server.start()
                try:
                    context=ssl.create_default_context(cafile=str(host.PRIVATE/'cert.pem'))
                    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context))
                    url=f'https://{USB}:{server.server_port}/snapshot'
                    reply=client.open(urllib.request.Request(url,headers={'Authorization':'Bearer client'}))
                    self.assertEqual(json.load(reply),{'locked':True,'route':'usb'})
                    with self.assertRaises(urllib.error.HTTPError) as e:
                        client.open(url)
                    self.assertEqual(e.exception.code,403)
                    with self.assertRaises(urllib.error.HTTPError) as e:
                        client.open(urllib.request.Request(url,method='POST',headers={'Authorization':'Bearer client'}))
                    self.assertEqual(e.exception.code,501)
                finally:
                    server.shutdown()

if __name__=='__main__':
    unittest.main()
