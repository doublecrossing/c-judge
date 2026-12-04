# -*- coding: utf-8 -*-
"""judge/tunnel.py — 把本机评测服务映射到公网，手机/任何终端都能打开。

原理：用 Windows 自带的 ssh 客户端连接 localhost.run（免费、免注册），
建立反向端口转发，得到一个 https://xxxx.app.lhr.life 地址。
断线会自动重连（地址会变，脚本会打印新的并写入 judge/.tunnel）。

用法：
    python judge/tunnel.py            # 前台运行，Ctrl+C 停止
    python judge/tunnel.py --once     # 只建立一次，失败不重试

注意：
- 本机服务要先用「启动评测.bat」跑起来；
- 本机关机/睡眠/断网，公网地址立即失效；
- localhost.run 免费版每次连接地址都会变；需要固定地址要注册账号+SSH key，
  或者改用 Cloudflare 命名隧道（见 README）。
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TUNNEL_FILE = os.path.join(HERE, '.tunnel')
SSH = r'C:\Windows\System32\OpenSSH\ssh.exe'
URL_RE = re.compile(r'https://([a-z0-9]{6,}\.(?:app\.)?lhr\.life)')

ARGS = ['-o', 'StrictHostKeyChecking=accept-new',
        '-o', 'ExitOnForwardFailure=yes',
        '-o', 'ServerAliveInterval=20',
        '-o', 'ServerAliveCountMax=3',
        '-T']


def local_port():
    try:
        with open(os.path.join(HERE, '.port'), encoding='ascii') as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 8760


def run_once(port):
    import subprocess
    cmd = [SSH] + ARGS + ['-R', '80:127.0.0.1:%d' % port, 'nokey@localhost.run']
    print('正在连接 localhost.run …')
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, text=True, encoding='utf-8',
                         errors='replace', bufsize=1)
    url = None
    for line in p.stdout:
        line = line.rstrip()
        if not line:
            continue
        m = URL_RE.search(line)
        if m:
            url = 'https://' + m.group(1)
            with open(TUNNEL_FILE, 'w', encoding='ascii') as f:
                f.write(url)
            print('\n' + '=' * 64)
            print('  公网地址（手机/任何终端都能打开）：%s' % url)
            print('  本机地址（同一台电脑）：http://127.0.0.1:%d' % port)
            print('  关闭本窗口或按 Ctrl+C 即断开公网访问')
            print('=' * 64 + '\n')
        elif ('Permission denied' in line or 'Connection refused' in line
              or 'Cannot listen' in line):
            print('[ssh] %s' % line)
    p.wait()
    return url, p.returncode


def main():
    once = '--once' in sys.argv
    port = local_port()
    try:
        import urllib.request
        with urllib.request.urlopen('http://127.0.0.1:%d/api/status' % port, timeout=3):
            pass
    except Exception:  # noqa: BLE001
        print('本机评测服务没有在运行（端口 %d）。请先双击「启动评测.bat」。' % port)
        return 2

    attempt = 0
    while True:
        attempt += 1
        try:
            url, code = run_once(port)
        except KeyboardInterrupt:
            print('已断开。')
            return 0
        if once:
            return 0 if url else 1
        wait = min(5 * attempt, 30)
        print('隧道断开（code=%s），%d 秒后重连…（第 %d 次）' % (code, wait, attempt))
        try:
            time.sleep(wait)
        except KeyboardInterrupt:
            print('已断开。')
            return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
