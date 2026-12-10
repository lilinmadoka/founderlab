"""Opt-in temporary, isolated synthetic judge preview. Local app remains the default."""
import argparse
from collections import deque
import os
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
import re
import secrets
import tempfile
import threading
import time

import app

class PreviewState:
    def __init__(self, directory, *, secure=True, ttl=1200, cap=48, max_analyses=6, global_analyses=30, max_concurrent=None, window=300):
        self.directory=Path(directory)
        self.secure=secure
        self.cookie='__Host-FounderLabTrial' if secure else 'FounderLabTrial'
        self.ttl=ttl; self.cap=cap; self.max_analyses=max_analyses; self.window=window
        self.lock=threading.Lock()
        if max_concurrent is None:
            default = '3' if app.MODEL_API in app.REMOTE_LABELS else '1'
            max_concurrent = int(os.getenv('FOUNDERLAB_MAX_CONCURRENT', default))
        if not 1 <= max_concurrent <= 16 or min(global_analyses, max_analyses, window, cap) < 1:
            raise ValueError('Invalid hosted preview limits (concurrency must be 1–16).')
        self.active_inference=threading.BoundedSemaphore(max_concurrent)
        self.sessions={}; self.live_history={}; self.global_history=deque()
        self.global_analyses=global_analyses

    def open(self, raw, now=None):
        now=time.monotonic() if now is None else now
        with self.lock:
            for sid,(last,active) in list(self.sessions.items()):
                if not active and now-last>self.ttl:
                    self.sessions.pop(sid)
                    self.live_history.pop(sid, None)
                    path=self.directory/(sid+'.sqlite3')
                    for part in (path,Path(str(path)+'-wal'),Path(str(path)+'-shm')):
                        part.unlink(missing_ok=True)
                    app.forget_request_db(path)
            fresh=raw not in self.sessions
            if fresh:
                if len(self.sessions)>=self.cap: return None
                raw=secrets.token_urlsafe(24)
            _, active=self.sessions.get(raw,(now,0))
            self.sessions[raw]=(now,active+1)
            return raw,fresh,self.directory/(raw+'.sqlite3')

    def close(self, sid):
        with self.lock:
            _, active=self.sessions[sid]
            self.sessions[sid]=(time.monotonic(),active-1)

    def admit_live(self, sid, now=None):
        """Reserve one real inference; a rejected request never consumes a quota."""
        now=time.monotonic() if now is None else now
        with self.lock:
            if sid not in self.sessions:
                raise ValueError('Session expired; reload the preview.')
            # Session histories are bounded by the session cap. The global window
            # stays in place even when sessions expire and new cookies are issued.
            history=self.live_history.setdefault(sid,deque())
            for q in (history, self.global_history):
                while q and q[0] <= now-self.window:
                    q.popleft()
            if len(history) >= self.max_analyses:
                return 'Your session reached its live-review limit. Try the static walkthrough or wait a few minutes.'
            if len(self.global_history) >= self.global_analyses:
                return 'The preview reached its shared live-review limit. Try the static walkthrough or wait a few minutes.'
            if not self.active_inference.acquire(False):
                return 'Live reviews are busy. Try the static walkthrough or retry later.'
            history.append(now)
            self.global_history.append(now)
            return None

class Handler(app.Handler):
    server_version='FounderLabTrial'
    _new_cookie=None

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def end_headers(self):
        if self._new_cookie:
            state=self.server.preview
            self.send_header('Set-Cookie',f'{state.cookie}={self._new_cookie}; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if state.secure else ''))
            self.send_header('Cache-Control','no-store')
        return super().end_headers()

    def _with_session(self, fn):
        state=self.server.preview
        cookie=SimpleCookie()
        try: cookie.load(self.headers.get('Cookie','')[:4096])
        except CookieError: cookie=SimpleCookie()
        raw=cookie[state.cookie].value if state.cookie in cookie else ''
        if not re.fullmatch(r'[A-Za-z0-9_-]{32}',raw): raw=''
        reserved=state.open(raw)
        if reserved is None:return self.reply({'error':'The synthetic trial is full; try again after inactive sessions expire.'},503)
        sid,fresh,db=reserved
        self._new_cookie=sid if fresh else None
        self._sid=sid
        token=app.REQUEST_DB.set(db); scope=app.SYNTHETIC_ONLY.set(True)
        try: return fn()
        finally:
            app.SYNTHETIC_ONLY.reset(scope); app.REQUEST_DB.reset(token); state.close(sid)

    def do_GET(self): return self._with_session(super().do_GET)

    def do_POST(self): return self._with_session(super().do_POST)

    def analyze_request(self, data):
        if data.get('mode') == 'demo':
            return app.analyze(data)
        if data.get('synthetic') is not True:
            raise ValueError('This temporary judge preview is synthetic-only. Use the local app for real interviews.')
        app.clean_input(data)  # Must precede admission; analyze also validates at its public boundary.
        state=self.server.preview
        reason=state.admit_live(self._sid)
        if reason:
            raise app.RequestRejected(reason,429)
        try:
            return app.analyze(data)
        finally:
            state.active_inference.release()

def main():
    if os.getenv('FOUNDERLAB_ENABLE_HOSTED_TRIAL')!='1':
        raise SystemExit('Hosted trial is off. Run app.py for the local experience.')
    cli=argparse.ArgumentParser()
    cli.add_argument('--host',default='127.0.0.1')
    cli.add_argument('--port',default=8765,type=int)
    cli.add_argument('--local-http',action='store_true',help='Loopback-only HTTP test; no production cookie exception.')
    args=cli.parse_args()
    if args.local_http and args.host not in ('localhost','127.0.0.1'):
        raise SystemExit('Insecure preview is restricted to loopback.')
    with tempfile.TemporaryDirectory(prefix='founderlab-trials-') as directory:
        with app.ThreadingHTTPServer((args.host,args.port),Handler) as server:
            server.preview=PreviewState(directory,secure=not args.local_http)
            print(f'FounderLab synthetic trial listening on {args.host}:{server.server_port}',flush=True)
            server.serve_forever()

if __name__=='__main__':main()
