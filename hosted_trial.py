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
import traceback

import app


class PreviewState:
    def __init__(self, directory, *, secure=True, ttl=1200, cap=48, max_analyses=6, global_max_analyses=30, window=300, max_concurrent=3):
        self.directory = Path(directory)
        self.secure = secure
        self.cookie = '__Host-FounderLabTrial' if secure else 'FounderLabTrial'
        self.ttl = ttl
        self.cap = cap
        self.max_analyses = max_analyses
        self.global_max_analyses = global_max_analyses
        self.window = window
        self.lock = threading.Lock()
        self.active_inference = threading.BoundedSemaphore(max(1, int(max_concurrent)))
        self.sessions = {}
        self.per_session = {}
        self.global_history = deque()

    def open(self, raw, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            for sid, (last, active) in list(self.sessions.items()):
                if not active and now - last > self.ttl:
                    self.sessions.pop(sid)
                    self.per_session.pop(sid, None)
                    path = self.directory / (sid + '.sqlite3')
                    for part in (path, Path(str(path) + '-wal'), Path(str(path) + '-shm')):
                        part.unlink(missing_ok=True)
                    app.forget_request_db(path)
            fresh = raw not in self.sessions
            if fresh:
                if len(self.sessions) >= self.cap:
                    return None
                raw = secrets.token_urlsafe(24)
            _, active = self.sessions.get(raw, (now, 0))
            self.sessions[raw] = (now, active + 1)
            return raw, fresh, self.directory / (raw + '.sqlite3')

    def close(self, sid):
        with self.lock:
            _, active = self.sessions[sid]
            self.sessions[sid] = (time.monotonic(), active - 1)

    def allow(self, session_id, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            while self.global_history and self.global_history[0] <= now - self.window:
                self.global_history.popleft()
            if len(self.global_history) >= self.global_max_analyses:
                return False
            for key, hist in list(self.per_session.items()):
                while hist and hist[0] <= now - self.window:
                    hist.popleft()
                if not hist:
                    self.per_session.pop(key)
            hist = self.per_session.setdefault(session_id, deque())
            if len(hist) >= self.max_analyses:
                return False
            hist.append(now)
            self.global_history.append(now)
            return True


class Handler(app.Handler):
    server_version = 'FounderLabTrial'
    _new_cookie = None

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def end_headers(self):
        if self._new_cookie:
            state = self.server.preview
            self.send_header('Set-Cookie', f'{state.cookie}={self._new_cookie}; Path=/; HttpOnly; SameSite=Strict' + ('; Secure' if state.secure else ''))
            self.send_header('Cache-Control', 'no-store')
        return super().end_headers()

    def _with_session(self, fn):
        state = self.server.preview
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', '')[:4096])
        except CookieError:
            cookie = SimpleCookie()
        raw = cookie[state.cookie].value if state.cookie in cookie else ''
        if not re.fullmatch(r'[A-Za-z0-9_-]{32}', raw):
            raw = ''
        reserved = state.open(raw)
        if reserved is None:
            return self.reply({'error': 'The synthetic trial is full; try again after inactive sessions expire.'}, 503)
        sid, fresh, db = reserved
        self._new_cookie = sid if fresh else None
        token = app.REQUEST_DB.set(db)
        scope = app.SYNTHETIC_ONLY.set(True)
        try:
            return fn(sid)
        finally:
            app.SYNTHETIC_ONLY.reset(scope)
            app.REQUEST_DB.reset(token)
            state.close(sid)

    def do_GET(self):
        return self._with_session(lambda _sid: super(Handler, self).do_GET())

    def do_POST(self):
        if self.path != '/api/analyze':
            return self._with_session(lambda _sid: super(Handler, self).do_POST())
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        if origin and origin not in ('http://' + host, 'https://' + host):
            return self.reply({'error': 'Cross-origin request rejected'}, 403)
        if 'application/json' not in self.headers.get('Content-Type', ''):
            return self.reply({'error': 'JSON required'}, 415)
        try:
            data = self._read_json_body()
        except (ValueError, TypeError, KeyError) as exc:
            return self.reply({'error': str(exc)}, 400)

        def run_analyze(sid):
            # Static demo does not call any model; never consume live inference quota or semaphore.
            if data.get('mode') == 'demo':
                try:
                    return self.reply(app.analyze(data))
                except (ValueError, TypeError, KeyError) as exc:
                    return self.reply({'error': str(exc)}, 400)
            # Pre-validate synthetic guard and inputs BEFORE consuming inference quota.
            if data.get('synthetic') is not True:
                return self.reply({'error': 'This temporary judge preview is synthetic-only. Use the local app for real interviews.'}, 400)
            try:
                app.clean_input(data)
            except (ValueError, TypeError, KeyError) as exc:
                return self.reply({'error': str(exc)}, 400)
            state = self.server.preview
            if not state.active_inference.acquire(False):
                return self.reply({'error': 'Another synthetic review is running. Please retry shortly.'}, 429)
            try:
                if not state.allow(sid):
                    return self.reply({'error': 'Synthetic trial rate limit reached for this session. Wait a few minutes and try again.'}, 429)
                return self.reply(app.analyze(data))
            except (ValueError, TypeError, KeyError) as exc:
                return self.reply({'error': str(exc)}, 400)
            except Exception:
                traceback.print_exc()
                return self.reply({'error': 'Internal error; no result claimed. Check local server logs.'}, 500)
            finally:
                state.active_inference.release()

        return self._with_session(run_analyze)


def main():
    if os.getenv('FOUNDERLAB_ENABLE_HOSTED_TRIAL') != '1':
        raise SystemExit('Hosted trial is off. Run app.py for the local experience.')
    cli = argparse.ArgumentParser()
    cli.add_argument('--host', default='127.0.0.1')
    cli.add_argument('--port', default=8765, type=int)
    cli.add_argument('--local-http', action='store_true', help='Loopback-only HTTP test; no production cookie exception.')
    args = cli.parse_args()
    if args.local_http and args.host not in ('localhost', '127.0.0.1'):
        raise SystemExit('Insecure preview is restricted to loopback.')
    max_conc = int(os.getenv('FOUNDERLAB_MAX_CONCURRENT', '3' if app.MODEL_API in app.REMOTE_APIS else '1'))
    with tempfile.TemporaryDirectory(prefix='founderlab-trials-') as directory:
        with app.ThreadingHTTPServer((args.host, args.port), Handler) as server:
            server.preview = PreviewState(directory, secure=not args.local_http, max_concurrent=max_conc)
            print(f'FounderLab synthetic trial listening on {args.host}:{server.server_port}', flush=True)
            server.serve_forever()


if __name__ == '__main__':
    main()
