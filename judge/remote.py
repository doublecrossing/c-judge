# -*- coding: utf-8 -*-
"""judge/remote.py — 用 gcc 编译并运行代码（远程执行）。

为什么不在本机跑：这台机器开启了 Smart App Control
（HKLM\\SYSTEM\\CurrentControlSet\\Control\\CI\\Policy\\VerifiedAndReputablePolicyState = 1），
新编译出来的 exe/dll 会被"应用程序控制策略"拦截，无法稳定执行。

因此这里做两级后端：
1. 首选 Judge0 公共接口（正常 2 秒内返回；偶尔排队会慢）；
2. Judge0 超时 / 出错时，自动切到 Wandbox（gcc 13，通常 3~10 秒）。
两者结果结构一致，上层不需要关心用的是谁。
"""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import threading

JUDGE0 = os.environ.get('JUDGE0_URL', 'https://ce.judge0.com').rstrip('/')
LANG_ID = 50            # C (GCC 9.2.0)
CPU_LIMIT = 2           # 秒
WALL_LIMIT = 5
MEM_LIMIT = 65536       # KB
JUDGE0_TIMEOUT = 12     # 单次请求最多等 12 秒，超时立刻换后端

WANDBOX = 'https://wandbox.org/api/compile.json'
WANDBOX_COMPILER = 'gcc-13.2.0'
WANDBOX_TIMEOUT = 20


class RemoteError(Exception):
    """所有后端都不可用。"""


def _b64(s):
    return base64.b64encode(s.encode('utf-8')).decode('ascii')


def _unb64(s):
    if not s:
        return ''
    try:
        return base64.b64decode(s).decode('utf-8', 'replace')
    except Exception:  # noqa: BLE001
        return ''


def _post(url, payload, timeout, headers=None, form=False):
    if form:
        data = urllib.parse.urlencode(payload).encode('utf-8')
        hdrs = {'Content-Type': 'application/x-www-form-urlencoded'}
    else:
        data = json.dumps(payload).encode('utf-8')
        hdrs = {'Content-Type': 'application/json'}
    hdrs['User-Agent'] = 'c-judge/1.0 (local study tool)'
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method='POST')
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return raw, round((time.perf_counter() - t0) * 1000, 1)


# ---------------------------------------------------------------- Judge0
def _submit_judge0(code, stdin, timeout=JUDGE0_TIMEOUT):
    payload = {
        'source_code': _b64(code),
        'language_id': LANG_ID,
        'stdin': _b64(stdin),
        'cpu_time_limit': CPU_LIMIT,
        'wall_time_limit': WALL_LIMIT,
        'memory_limit': MEM_LIMIT,
    }
    raw, wall = _post(JUDGE0 + '/submissions?base64_encoded=true&wait=true',
                      payload, timeout)
    data = json.loads(raw)
    return {
        'status_id': (data.get('status') or {}).get('id'),
        'status': (data.get('status') or {}).get('description', ''),
        'stdout': _unb64(data.get('stdout')),
        'stderr': _unb64(data.get('stderr')),
        'compile_output': _unb64(data.get('compile_output')),
        'message': _unb64(data.get('message')),
        'time': data.get('time'),
        'memory': data.get('memory'),
        'wall_ms': wall,
        'backend': 'Judge0 · gcc 9.2',
    }


# ---------------------------------------------------------------- Wandbox
def _submit_wandbox(code, stdin, timeout=WANDBOX_TIMEOUT):
    payload = {
        'code': code,
        'compiler': WANDBOX_COMPILER,
        'stdin': stdin,
        'options': 'warning',
        'compiler-option-raw': '-O2',
        'runtime-option-raw': '',
    }
    try:
        raw, wall = _post(WANDBOX + '?', payload, timeout)
    except urllib.error.HTTPError:
        raw, wall = _post(WANDBOX, payload, timeout)
    data = json.loads(raw)
    status = str(data.get('status', ''))
    cerr = data.get('compiler_error') or ''
    cout = data.get('compiler_output') or ''
    perr = data.get('program_error') or ''
    pout = data.get('program_output') or ''

    infra = ('OCI runtime error' in cout + cerr) or ('Resource temporarily unavailable' in cout + cerr)
    if infra:
        raise RuntimeError('wandbox busy')

    if status != '0' and (cerr or cout):
        return {'status_id': 6, 'status': 'Compilation Error', 'stdout': '',
                'stderr': perr, 'compile_output': cout + '\n' + cerr,
                'message': '', 'time': None, 'memory': None,
                'wall_ms': wall, 'backend': 'Wandbox · gcc 13'}
    if status != '0':
        sig = data.get('signal') or ''
        return {'status_id': 11, 'status': 'Runtime Error (NZEC)', 'stdout': pout,
                'stderr': perr, 'compile_output': cout,
                'message': ('signal: ' + sig) if sig else perr,
                'time': None, 'memory': None, 'wall_ms': wall,
                'backend': 'Wandbox · gcc 13'}
    return {'status_id': 3, 'status': 'Accepted', 'stdout': pout, 'stderr': perr,
            'compile_output': cout, 'message': '', 'time': None, 'memory': None,
            'wall_ms': wall, 'backend': 'Wandbox · gcc 13'}


# ---------------------------------------------------------------- 对外
_COOLDOWN = {'judge0_until': 0.0}
_WB_SEM = threading.Semaphore(4)   # Wandbox 对并发敏感，压到 4 个


def submit(code, stdin='', timeout=None, retries=0):
    """Judge0 正常时约 2 秒；一旦发现它排队变慢，就冷却 3 分钟改用 Wandbox。"""
    now = time.time()
    errs = []
    if now >= _COOLDOWN['judge0_until']:
        t0 = time.perf_counter()
        try:
            r = _submit_judge0(code, stdin)
            if time.perf_counter() - t0 > 8:
                _COOLDOWN['judge0_until'] = now + 180
            return r
        except urllib.error.HTTPError as e:
            errs.append('judge0 HTTP %s' % e.code)
            _COOLDOWN['judge0_until'] = now + 60
        except Exception as e:  # noqa: BLE001
            errs.append('judge0 %s' % type(e).__name__)
            _COOLDOWN['judge0_until'] = now + 60

    for attempt in range(2):
        try:
            with _WB_SEM:
                t0 = time.perf_counter()
                r = _submit_wandbox(code, stdin)
            if time.perf_counter() - t0 > 25:
                errs.append('wandbox slow')
            return r
        except Exception as e:  # noqa: BLE001
            errs.append('wandbox %s' % type(e).__name__)
            time.sleep(0.8 * (attempt + 1))
    raise RemoteError('; '.join(errs) or 'no backend')


def available(timeout=8):
    try:
        r = submit('int main(void){return 0;}', '')
        return r.get('status_id') in (3, 6, 5)
    except RemoteError:
        return False
