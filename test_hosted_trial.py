from http.cookiejar import CookieJar
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
from urllib.error import HTTPError

import app
import hosted_trial

class TestPreview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=app.ThreadingHTTPServer(('127.0.0.1',0),hosted_trial.Handler)
        self.server.preview=hosted_trial.PreviewState(self.tmp.name,secure=False,max_analyses=3)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url='http://127.0.0.1:'+str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()

    def client(self):return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self,client,path,body=None):
        hdr={'Content-Type':'application/json'}
        r=urllib.request.Request(self.url+path,data=None if body is None else json.dumps(body).encode(),headers=hdr)
        with client.open(r,timeout=5) as reply:return json.load(reply)

    def test_isolated_session_and_rate_limit_and_synthetic_only(self):
        reviewer_a,reviewer_b=self.client(),self.client()
        a=self.call(reviewer_a,'/api/analyze',{'mode':'demo'})
        self.assertEqual(self.call(reviewer_a,'/api/review/'+a['id'])['id'],a['id'])
        with self.assertRaises(HTTPError) as hidden:
            self.call(reviewer_b,'/api/review/'+a['id'])
        self.assertIn(hidden.exception.code,(400,404))
        hidden.exception.close()
        with self.assertRaises(HTTPError) as private_pack:
            self.call(reviewer_b,'/api/analyze',{'hypothesis':'Testing a private evidence guard','synthetic':False})
        self.assertIn(b'synthetic-only',private_pack.exception.read());private_pack.exception.close()
        self.call(reviewer_b,'/api/analyze',{'mode':'demo'})
        with self.assertRaises(HTTPError) as limited:
            self.call(reviewer_a,'/api/analyze',{'mode':'demo'})
        self.assertEqual(limited.exception.code,429)
        limited.exception.close()

    def test_expired_inactive_session_is_replaced(self):
        state=hosted_trial.PreviewState(self.tmp.name,ttl=1,cap=1)
        old,_,path=state.open('', now=0)
        path.touch()
        state.sessions[old]=(0,0)
        new, fresh,_=state.open(old,now=2)
        self.assertTrue(fresh)
        self.assertNotEqual(new,old)
        self.assertFalse(Path(path).exists())
