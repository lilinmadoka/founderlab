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
        self.tmp = tempfile.TemporaryDirectory()
        self.server = app.ThreadingHTTPServer(('127.0.0.1', 0), hosted_trial.Handler)
        self.server.preview = hosted_trial.PreviewState(self.tmp.name, secure=False, max_analyses=2, global_max_analyses=4)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def client(self):
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self, client, path, body=None):
        hdr = {'Content-Type': 'application/json'}
        r = urllib.request.Request(self.url + path, data=None if body is None else json.dumps(body).encode(), headers=hdr)
        with client.open(r, timeout=5) as reply:
            return json.load(reply)

    def test_isolated_session_demo_bypass_and_model_rate_limit(self):
        reviewer_a, reviewer_b = self.client(), self.client()
        # Static demo does not consume live model inference quota even after repeated calls.
        a = self.call(reviewer_a, '/api/analyze', {'mode': 'demo'})
        self.call(reviewer_a, '/api/analyze', {'mode': 'demo'})
        self.call(reviewer_a, '/api/analyze', {'mode': 'demo'})
        self.assertEqual(self.call(reviewer_a, '/api/review/' + a['id'])['id'], a['id'])
        with self.assertRaises(HTTPError) as hidden:
            self.call(reviewer_b, '/api/review/' + a['id'])
        self.assertIn(hidden.exception.code, (400, 404))
        hidden.exception.close()

        # Non-synthetic 400 and invalid inputs fail before consuming inference quota.
        for _ in range(3):
            with self.assertRaises(HTTPError) as private_pack:
                self.call(reviewer_b, '/api/analyze', {'hypothesis': 'Testing a private evidence guard', 'synthetic': False})
            self.assertEqual(private_pack.exception.code, 400)
            self.assertIn(b'synthetic-only', private_pack.exception.read())
            private_pack.exception.close()

        # Live synthetic model calls DO consume per-session quota without blocking another session.
        fake_res = (app.demo_result(app.SAMPLE), {'model': 'fake', 'provider': 'groq'})
        with patch('app.model_analyze', return_value=fake_res):
            r1 = self.call(reviewer_b, '/api/analyze', app.SAMPLE)
            r2 = self.call(reviewer_b, '/api/analyze', app.SAMPLE)
            self.assertEqual(r1['mode'], 'model')
            self.assertEqual(r2['mode'], 'model')
            with self.assertRaises(HTTPError) as limited:
                self.call(reviewer_b, '/api/analyze', app.SAMPLE)
            self.assertEqual(limited.exception.code, 429)
            limited.exception.close()
            # reviewer_a has an independent per-session quota and can still run.
            ra = self.call(reviewer_a, '/api/analyze', app.SAMPLE)
            self.assertEqual(ra['mode'], 'model')

    def test_expired_inactive_session_is_replaced(self):
        state = hosted_trial.PreviewState(self.tmp.name, ttl=1, cap=1)
        old, _, path = state.open('', now=0)
        path.touch()
        state.sessions[old] = (0, 0)
        new, fresh, _ = state.open(old, now=2)
        self.assertTrue(fresh)
        self.assertNotEqual(new, old)
        self.assertFalse(Path(path).exists())
