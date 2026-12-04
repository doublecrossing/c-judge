# -*- coding: utf-8 -*-
"""judge/local.py — 本机 MSVC 编译检查（仅在无法连接远程执行服务时兜底）。

注意：这里只编译、不运行。本机开了 Smart App Control，新编译的二进制会被拦截，
所以真正的运行交给 remote.py（Judge0 上的 gcc）。
"""
import os
import re
import subprocess

VCVARS_CANDIDATES = [
    r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat',
    r'C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat',
    r'C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat',
    r'C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat',
]

LOG_LINE = re.compile(
    r'^(?P<file>[^(]+?)\((?P<line>\d+)(?:,(?P<col>\d+))?\)\s*:\s*'
    r'(?P<sev>fatal error|error|warning)\s*(?P<code>[A-Z]+\d+)?\s*:\s*(?P<msg>.*)$')


def _decode(data):
    for enc in ('utf-8', 'gbk'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode('utf-8', errors='replace')


class LocalCompiler:
    def __init__(self):
        self._env = None
        self._cl = 'cl'

    def _setup(self):
        vcvars = next((p for p in VCVARS_CANDIDATES if os.path.exists(p)), None)
        if not vcvars:
            for base in (r'C:\Program Files\Microsoft Visual Studio',
                         r'C:\Program Files (x86)\Microsoft Visual Studio'):
                if not os.path.isdir(base):
                    continue
                for ver in os.listdir(base):
                    p = os.path.join(base, ver, 'Community', 'VC', 'Auxiliary', 'Build', 'vcvars64.bat')
                    if os.path.exists(p):
                        vcvars = p
                        break
        if not vcvars:
            return None
        out = subprocess.run('call "%s" >nul 2>&1 && set' % vcvars,
                             shell=True, capture_output=True)
        env = {}
        for line in _decode(out.stdout or b'').splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                env[k] = v
        tools = env.get('VCToolsInstallDir') or ''
        cand = os.path.join(tools, 'bin', 'Hostx64', 'x64', 'cl.exe')
        self._cl = cand if os.path.exists(cand) else 'cl'
        self._env = env
        return env

    def check(self, code, workdir):
        """返回 (ok, [message...], log)。只编译，不链接运行。"""
        os.makedirs(workdir, exist_ok=True)
        src = os.path.join(workdir, 'student.c')
        with open(src, 'w', encoding='utf-8', newline='\n') as f:
            f.write(code)
        env = self._env or self._setup()
        if env is None:
            return False, [], '本机没有找到 Visual Studio 的 C 编译器'
        cmd = [self._cl, '/nologo', '/c', '/W3', '/utf-8',
               '/D_CRT_SECURE_NO_WARNINGS', 'student.c']
        try:
            proc = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return False, [], '编译超时'
        log = _decode((proc.stdout or b'') + (proc.stderr or b''))
        messages = []
        for line in log.splitlines():
            m = LOG_LINE.match(line.strip())
            if not m or not m.group('file').lower().endswith('student.c'):
                continue
            messages.append({
                'line': int(m.group('line')),
                'col': int(m.group('col')) if m.group('col') else None,
                'severity': m.group('sev'),
                'code': m.group('code') or '',
                'message': m.group('msg').strip(),
            })
        ok = not any(x['severity'] in ('error', 'fatal error') for x in messages)
        return ok, messages, log
