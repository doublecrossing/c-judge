# -*- coding: utf-8 -*-
"""judge/server.py — 本地评测服务（只用 Python 标准库，无需安装任何依赖）。

启动：python server.py [端口]
浏览器打开 http://127.0.0.1:8760
"""
import json
import os
import sys
import collections
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_RATE_CALLS = collections.deque()
_RATE_LOCK = threading.Lock()
_RATE_MAX = 60          # 10 分钟内最多 60 次提交（够个人用，防公网被刷）
_RATE_WINDOW = 600

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, 'web')
sys.path.insert(0, HERE)

import remote  # noqa: E402
import coach  # noqa: E402
from problems import PROBLEMS, build_tests  # noqa: E402
from runner import run_custom  # noqa: E402

STATE = {'ready': False, 'error': '', 'online': None, 'checked': 0.0}


def check_backend(force=False):
    now = time.time()
    if not force and STATE['checked'] and now - STATE['checked'] < 120:
        return STATE
    ok = remote.available()
    STATE['online'] = ok
    STATE['checked'] = now
    STATE['ready'] = ok
    STATE['error'] = '' if ok else '无法连接在线执行服务（ce.judge0.com），请检查网络或代理'
    return STATE


def warmup():
    try:
        check_backend(force=True)
    except Exception as e:  # noqa: BLE001
        STATE['error'] = str(e)


def public_problems():
    out = []
    for p in PROBLEMS:
        tests = build_tests(p['id'])
        out.append({
            'id': p['id'], 'title': p['title'], 'filename': p['filename'],
            'score': p['score'], 'tags': p['tags'], 'statement': p['statement'],
            'testCount': len(tests),
            'sampleCount': sum(1 for t in tests if not t['hidden']),
        })
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = 'C-Judge/1.1'

    def log_message(self, fmt, *args):
        try:
            msg = fmt % args if args else str(fmt)
        except Exception:  # noqa: BLE001
            msg = str(fmt)
        if '/api/' in msg:
            sys.stderr.write('[api] %s\n' % msg)

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _file(self, name, ctype):
        path = os.path.join(WEB, name)
        if not os.path.exists(path):
            self.send_error(404)
            return
        with open(path, 'rb') as f:
            body = f.read()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(n).decode('utf-8')) if n else {}

    def do_GET(self):
        self.path = self.path.split('?', 1)[0]
        if self.path in ('/', '/index.html'):
            self._file('index.html', 'text/html; charset=utf-8')
        elif self.path == '/app.js':
            self._file('app.js', 'application/javascript; charset=utf-8')
        elif self.path == '/style.css':
            self._file('style.css', 'text/css; charset=utf-8')
        elif self.path == '/preview':
            self._file('preview.html', 'text/html; charset=utf-8')
        elif self.path == '/api/problems':
            self._json({'problems': public_problems()})
        elif self.path == '/api/status':
            st = check_backend()
            self._json({'ready': st['ready'], 'error': st['error'],
                        'backend': 'Judge0 · gcc', 'online': st['online']})
        else:
            self.send_error(404)

    def _rate_ok(self):
        now = time.time()
        with _RATE_LOCK:
            while _RATE_CALLS and now - _RATE_CALLS[0] > _RATE_WINDOW:
                _RATE_CALLS.popleft()
            if len(_RATE_CALLS) >= _RATE_MAX:
                return False
            _RATE_CALLS.append(now)
            return True

    def do_POST(self):
        try:
            self.path = self.path.split('?', 1)[0]
            if self.path in ('/api/judge', '/api/improve', '/api/run') and not self._rate_ok():
                return self._json({'error': '请求太频繁，请等一两分钟再试（公共服务配额有限）'}, 429)
            if self.path == '/api/judge':
                data = self._body()
                code = data.get('code') or ''
                if not code.strip():
                    return self._json({'error': '代码是空的'}, 400)
                return self._json(coach.judge(data.get('pid'), code,
                                              data.get('mode') or 'all'))
            if self.path == '/api/improve':
                data = self._body()
                return self._json(coach.improve(data.get('pid'), data.get('code') or ''))
            if self.path == '/api/run':
                data = self._body()
                return self._json(run_custom(data.get('pid'), data.get('code') or '',
                                             data.get('input') or ''))
            self.send_error(404)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)


def port_free(port):
    import socket
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def judge_running(port):
    """该端口上是不是已经在跑我们这个评测服务。"""
    import urllib.request
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/status' % port, timeout=2) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def free_port(start=8760):
    for p in range(start, start + 40):
        if port_free(p):
            return p
    return start


def main():
    args = sys.argv[1:]
    port = None
    host = os.environ.get('HOST', '127.0.0.1')
    no_browser = os.environ.get('NO_BROWSER') == '1'
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--port' and i + 1 < len(args):
            port = int(args[i + 1])
            i += 2
            continue
        if a == '--host' and i + 1 < len(args):
            host = args[i + 1]
            i += 2
            continue
        if a == '--no-browser':
            no_browser = True
            i += 1
            continue
        if a.isdigit():
            port = int(a)
        i += 1

    if port is None and os.environ.get('PORT'):
        port = int(os.environ['PORT'])

    if port is None:
        if not port_free(8760) and judge_running(8760):
            print('已有评测服务在 http://127.0.0.1:8760 运行，直接打开该地址。')
            if not no_browser:
                webbrowser.open('http://127.0.0.1:8760')
            return
        port = free_port()

    threading.Thread(target=warmup, daemon=True).start()

    httpd = ThreadingHTTPServer((host, port), Handler)
    url = 'http://127.0.0.1:%d' % port
    try:
        with open(os.path.join(HERE, '.port'), 'w', encoding='ascii') as f:
            f.write(str(port))
    except OSError:
        pass
    print('=' * 62)
    print('  C 语言在线评测 已启动')
    print('  地址：%s' % url)
    print('  URL: %s' % url)
    print('  执行后端：Judge0 / Wandbox 自动切换（gcc）')
    print('  停止服务：双击「停止评测.bat」')
    print('=' * 62)
    if not no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')


if __name__ == '__main__':
    main()
