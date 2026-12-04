# -*- coding: utf-8 -*-
"""judge/autostart.py — 安装/卸载"开机自动启动评测服务"。

实现方式：在用户启动目录写一个 .vbs，用隐藏窗口启动 server.py（无控制台）。
用法：python autostart.py install | uninstall | status
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
STARTUP = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs\Startup')
LNK = os.path.join(STARTUP, 'C-Judge.vbs')
PY = sys.executable
SERVER = os.path.join(HERE, 'server.py')

VBS = '''Set sh = CreateObject("WScript.Shell")
sh.Run """{py}"" ""{srv}"" --port 8760 --no-browser", 0, False
'''


def install():
    os.makedirs(STARTUP, exist_ok=True)
    with open(LNK, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(VBS.format(py=PY, srv=SERVER))
    print('已安装开机自启：%s' % LNK)
    print('下次登录 Windows 时，评测服务会自动在 http://127.0.0.1:8760 运行。')
    print('（现在也可以先双击「启动评测.bat」生效）')


def uninstall():
    if os.path.exists(LNK):
        os.remove(LNK)
        print('已取消开机自启。')
    else:
        print('当前没有安装开机自启。')


def status():
    print('已安装' if os.path.exists(LNK) else '未安装', LNK)


if __name__ == '__main__':
    action = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'install': install, 'uninstall': uninstall, 'status': status}.get(action, status)()
