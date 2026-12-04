# -*- coding: utf-8 -*-
"""judge/launch.py — 一键启动：后台常驻服务 → 等就绪 → 打开浏览器。

和以前的区别：
1. 服务用独立进程启动（关掉黑窗口也不会停）；
2. 启动前先探测是否已在运行，在运行就直接开浏览器；
3. 自动等到 /api/status 返回 OK 再开浏览器，避免打开时页面还没起来；
4. 打不开浏览器时给出可点击的地址和日志位置。
"""
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
PORT_FILE = os.path.join(HERE, '.port')
LOG_FILE = os.path.join(HERE, 'server.log')
EDGE = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe']


def port_free(p):
    import socket
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1', p))
            return True
        except OSError:
            return False


def server_up(p, timeout=1.0):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/status' % p, timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def running_port():
    for p in range(8760, 8780):
        if server_up(p, 0.4):
            return p
    return None


def open_browser(url):
    for fn in (lambda: webbrowser.open(url),
               lambda: os.startfile(url),  # noqa: SIM115
               lambda: subprocess.Popen([next(x for x in EDGE if os.path.exists(x)), url])):
        try:
            fn()
            return True
        except Exception:  # noqa: BLE001
            continue
    return False


def main():
    port = running_port()
    if port:
        url = 'http://127.0.0.1:%d' % port
        print('评测服务已经在运行：%s' % url)
        open_browser(url)
        return 0

    free = next((p for p in range(8760, 8780) if port_free(p)), None)
    if free is None:
        print('8760-8779 端口都被占用，无法启动。')
        return 1

    print('正在启动评测服务（后台常驻）…')
    env = os.environ.copy()
    env['NO_BROWSER'] = '1'
    env['PYTHONUTF8'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    # DETACHED_PROCESS(0x08) + CREATE_NEW_PROCESS_GROUP(0x200)：脱离当前窗口
    flags = 0x00000008 | 0x00000200
    with open(LOG_FILE, 'w', encoding='utf-8') as log:
        subprocess.Popen([PY, os.path.join(HERE, 'server.py'),
                          '--port', str(free), '--no-browser'],
                         cwd=HERE, stdout=log, stderr=log, env=env,
                         creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL)

    ready = False
    for _ in range(80):          # 最多等 24 秒
        if server_up(free):
            ready = True
            break
        time.sleep(0.3)

    if not ready:
        print('启动失败：服务 24 秒内没有响应。日志：%s' % LOG_FILE)
        try:
            with open(LOG_FILE, encoding='utf-8', errors='replace') as f:
                print('\n'.join(f.read().splitlines()[-15:]))
        except OSError:
            pass
        return 1

    url = 'http://127.0.0.1:%d' % free
    print('服务已就绪：%s' % url)
    if not open_browser(url):
        print('浏览器没能自动打开，请手动复制上面的地址。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
