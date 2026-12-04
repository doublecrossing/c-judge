# -*- coding: utf-8 -*-
"""judge/doctor.py — 启动自检：Python、文件、端口、在线执行服务。

用法：python judge/doctor.py
"""
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OK = '[OK]  '
BAD = '[FAIL]'
WARN = '[WARN]'

REQUIRED = ['server.py', 'problems.py', 'runner.py', 'remote.py',
            'diagnosis.py', 'local.py', os.path.join('web', 'index.html')]


def port_free(port):
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def in_use_by_judge(port):
    """8760 被占用时，看看是不是我们自己的服务。"""
    import urllib.request
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/status' % port, timeout=3) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def main():
    print('=' * 56)
    print(' C 语言在线评测 · 启动自检')
    print('=' * 56)

    print(OK, 'Python', sys.version.split()[0])
    print(OK, '工作目录', HERE)

    missing = [f for f in REQUIRED if not os.path.exists(os.path.join(HERE, f))]
    if missing:
        print(BAD, '缺少文件：', '、'.join(missing))
        return 1
    print(OK, '程序文件齐全（%d 个）' % len(REQUIRED))

    running = [p for p in range(8760, 8780) if in_use_by_judge(p)]
    if running:
        print(OK, '评测服务正在运行，端口：%s' % running)
        print('-' * 56)
        print('在浏览器里打开：http://127.0.0.1:%d' % running[0])
        print('如果浏览器没反应：按 Win+R，输入上面的地址；或先用「停止评测.bat」再「启动评测.bat」')
        return 0

    print(WARN, '评测服务当前没有运行')
    print('-' * 56)
    print('解决办法：双击「启动评测.bat」（它会在后台常驻并自动打开浏览器）')
    print('如果双击后没反应，把 judge/server.log 的内容发出来即可定位。')
    return 1

    free = [p for p in range(8760, 8781) if port_free(p)]
    if free:
        print(OK, '端口 8760 可用（若被占用会自动顺延，实际用 %d）' % free[0])
    else:
        busy = [p for p in range(8760, 8771) if not port_free(p)]
        print(WARN, '8760-8770 都被占用：', busy)

    try:
        import remote
        online = remote.available()
        print(OK if online else WARN,
              '在线执行服务（Judge0）' + ('可用' if online else '连不上：判题会退回"仅编译检查"'))
    except Exception as e:  # noqa: BLE001
        print(WARN, '在线执行服务检测失败：%s' % e)

    print('-' * 56)
    print('结论：环境正常，双击「启动评测.bat」即可。')
    print('如果浏览器没自动弹出，手动打开终端里显示的 http://127.0.0.1:端口')
    return 0


if __name__ == '__main__':
    sys.exit(main())
