from http.cookiejar import CookieJar
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.request
from urllib.error import HTTPError

import app
import hosted_trial

class TestPreview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=app.ThreadingHTTPServer(('127.0.0.1',0),hosted_trial.Handler)
        self.server.preview=hosted_trial.PreviewState(self.tmp.name,secure=False,max_analyses=3,max_concurrent=1)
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

    def rejected(self, client, body, status, message=None):
        with self.assertRaises(HTTPError) as caught:
            self.call(client,'/api/analyze',body)
        with caught.exception as response:
            self.assertEqual(response.code,status)
            if message is not None:self.assertIn(message,response.read())

    def test_isolated_review_and_synthetic_only(self):
        a,b=self.client(),self.client()
        review=self.call(a,'/api/analyze',{'mode':'demo'})
        self.assertEqual(self.call(a,'/api/review/'+review['id'])['id'],review['id'])
        with self.assertRaises(HTTPError) as hidden:
            self.call(b,'/api/review/'+review['id'])
        with hidden.exception as response:self.assertEqual(response.code,404)
        self.rejected(b,{'synthetic':False},400,b'synthetic-only')

    def test_walkthrough_and_invalid_inputs_do_not_use_live_budget_or_slot(self):
        state=self.server.preview; client=self.client()
        # Hold the one model slot; walkthrough and validation still work.
        with patch.object(app, 'model_analyze', side_effect=AssertionError('no inference expected')):
            self.assertTrue(state.active_inference.acquire(False))
            try:
                for _ in range(5):
                    self.assertEqual(self.call(client,'/api/analyze',{'mode':'demo'})['mode'],'demo')
                self.rejected(client,dict(app.SAMPLE,evidence=[],synthetic=True),400)
                self.rejected(client,[],400)
                self.rejected(client,{'mode':'demo','precommitment':42},400)
                self.rejected(client,dict(app.SAMPLE,synthetic=True),429,b'busy')
            finally:
                state.active_inference.release()
        self.assertFalse(state.global_history)
        self.assertFalse(any(state.live_history.values()))

    def test_live_session_independence_shared_cap_and_demo_after_exhaustion(self):
        state=self.server.preview;state.max_analyses=1;state.global_analyses=2
        a,b,c=self.client(),self.client(),self.client()
        data=dict(app.SAMPLE,synthetic=True)
        def model(clean):return app.demo_result(clean),{'provider':'unit-test-double'}
        with patch.object(app,'model_analyze',side_effect=model) as mocked:
            self.assertEqual(self.call(a,'/api/analyze',data)['mode'],'model')
            self.rejected(a,data,429,b'Your session')
            self.assertEqual(self.call(b,'/api/analyze',data)['mode'],'model')
            self.rejected(c,data,429,b'shared')
            self.assertEqual(self.call(c,'/api/analyze',{'mode':'demo'})['mode'],'demo')
            self.assertEqual(mocked.call_count,2)

    def test_sliding_window_and_configurable_concurrency(self):
        with patch.dict('os.environ',{'FOUNDERLAB_MAX_CONCURRENT':'2'}):
            state=hosted_trial.PreviewState(self.tmp.name,window=10,max_analyses=2,global_analyses=2)
        a=state.open('')[0];b=state.open('')[0]
        self.assertIsNone(state.admit_live(a,now=10));self.assertIsNone(state.admit_live(b,now=10))
        self.assertFalse(state.active_inference.acquire(False))
        state.active_inference.release();state.active_inference.release()
        self.assertIn('shared',state.admit_live(b,now=19))
        self.assertIsNone(state.admit_live(b,now=20));state.active_inference.release()

    def test_expired_inactive_session_is_replaced(self):
        state=hosted_trial.PreviewState(self.tmp.name,ttl=1,cap=1)
        old,_,path=state.open('', now=0)
        path.touch()
        state.sessions[old]=(0,0)
        new, fresh,_=state.open(old,now=2)
        self.assertTrue(fresh)
        self.assertNotEqual(new,old)
        self.assertFalse(Path(path).exists())
