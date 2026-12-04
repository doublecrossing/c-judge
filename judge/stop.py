# -*- coding: utf-8 -*-
"""judge/stop.py — 停止后台常驻的评测服务。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PS = r'''
$p = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
     Where-Object { $_.CommandLine -like '*judge\server.py*' }
if (-not $p) { Write-Output 'NOT_RUNNING'; exit 0 }
foreach ($x in $p) {
    try { Stop-Process -Id $x.ProcessId -Force; Write-Output ("KILLED " + $x.ProcessId) }
    catch { Write-Output ("FAIL " + $x.ProcessId) }
}
'''


def main():
    r = subprocess.run(['powershell', '-NoProfile', '-Command', PS],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = (r.stdout or '').strip()
    if 'NOT_RUNNING' in out:
        print('评测服务没有在运行。')
        return 0
    print(out or '已发送停止指令。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
