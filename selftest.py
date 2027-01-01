#!/usr/bin/env python3
"""selftest.py — 自检

验证 hud_core 的逻辑、依赖检查、无设备时的错误处理，
以及 GUI 能不能正常构建。不需要连 iPad，也不会真的安装东西。

    python selftest.py
"""

import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FAIL = 0


def check(label, got, want):
    global FAIL
    ok = got == want
    if not ok:
        FAIL += 1
    print('  [%s] %-46s -> %s' % ('ok ' if ok else 'BAD', label, got))
    return ok


def section(n, title):
    print('')
    print('=' * 68)
    print('%s. %s' % (n, title))
    print('=' * 68)


# ================================================================
section(1, '游戏分类（用实测抓到的真实 bundle id 校验）')
# ================================================================
import hud_core as core

print('  子进程解释器: %s' % core.PY)
if not core.PY.lower().endswith('python.exe'):
    print('  [BAD] 子进程应使用 python.exe（pythonw 会导致管道异常）')
    FAIL += 1

CASES = [
    ('com.mojang.minecraftpe', 'Minecraft', True),
    ('com.gameloft.asphalt9', 'Asphalt 9', True),
    ('com.rockstargames.gta3sa', 'GTA: SA', True),
    ('com.rockstrgames.gta3jpnios', 'GTA III', True),
    ('com.netease.mc', '我的世界', True),
    ('com.pwrd.yh.ios', '幻塔', True),
    ('com.tencent.tmgp.pubgmhd', '和平精英', True),
    ('com.miHoYo.GenshinImpact', '原神', True),
    ('com.deepseek.chat', 'DeepSeek', False),
    ('com.openai.chat', 'ChatGPT', False),
    ('com.tencent.xin', 'WeChat', False),
    ('com.alipay.iphoneclient', 'Alipay', False),
    ('com.apple.Preferences', '设置', False),
]
for bid, name, want in CASES:
    check('%s (%s)' % (bid, name), core.classify_game(bid, name), want)

print('')
print('  build_env:')
check('注入开启', core.build_env(inject=True), ['MTL_HUD_ENABLED=1'])
check('注入+缩放', core.build_env(inject=True, scale='0.35'),
      ['MTL_HUD_ENABLED=1', 'MTL_HUD_SCALE=0.35'])
check('注入关闭', core.build_env(inject=False), [])


# ================================================================
section(2, '依赖自检 check_environment()')
# ================================================================
try:
    items = core.check_environment()
except Exception as exc:
    print('  [BAD] check_environment 抛异常: %r' % (exc,))
    traceback.print_exc()
    items = []
    FAIL += 1

KEYS = ['python', 'pip', core.REQUIRED_PACKAGE, 'usbmux',
        'apple_driver', 'device']
got_keys = [it['key'] for it in items]
check('检查项齐全', got_keys, KEYS)

for it in items:
    mark = ('ok ' if it['ok'] is True
            else ('BAD' if it['ok'] is False else '·  '))
    print('  [%s] %-22s %s' % (mark, it['label'], it['detail']))

by_key = {it['key']: it for it in items}
check('Python 判定为可用', by_key.get('python', {}).get('ok'), True)
check('pip 判定为可用', by_key.get('pip', {}).get('ok'), True)
check('pymobiledevice3 判定为已装',
      by_key.get(core.REQUIRED_PACKAGE, {}).get('ok'), True)

missing_fix = [it['key'] for it in items if 'fix' not in it]
check('每项都带 fix 字段', missing_fix, [])

dead_end = [it['key'] for it in items
            if it['ok'] is not True and it['key'] != 'device'
            and not it['fix']]
check('缺失项都给出了修复方式', dead_end, [])


# ================================================================
section(3, '安装流程（不真装，只验证决策与流式输出）')
# ================================================================

need = {it['key']: it for it in items if it['ok'] is not True}
check('已装的 pymobiledevice3 不在待装列表',
      core.REQUIRED_PACKAGE in need, False)
print('  待装项: %s' % (list(need) or '（无）'))

# 流式子进程：能拿到输出、退出码正确
try:
    lines = []
    rc, out = core._run_stream(
        [core.PY, '-c', "print('hello'); print('world')"],
        timeout=60, log=lines.append)
    check('流式命令退出码', rc, 0)
    check('捕获到输出', 'hello' in out and 'world' in out, True)
    check('回调收到输出行', len(lines) >= 2, True)
except Exception as exc:
    print('  [BAD] _run_stream 异常: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

# 失败路径：非零退出码要如实返回，stderr 要合并进输出
try:
    rc, out = core._run_stream(
        [core.PY, '-c', "import sys; sys.stderr.write('boom'); sys.exit(3)"],
        timeout=60)
    check('失败命令退出码透传', rc, 3)
    check('stderr 被合并进输出', 'boom' in out, True)
except Exception as exc:
    print('  [BAD] 失败路径异常: %r' % (exc,))
    FAIL += 1

# 超时要被强制结束，而不是永久挂住
try:
    rc, out = core._run_stream(
        [core.PY, '-c', 'import time; time.sleep(30)'], timeout=3)
    check('超时返回 124', rc, 124)
except Exception as exc:
    print('  [BAD] 超时路径异常: %r' % (exc,))
    FAIL += 1

# 这两个探测不该崩，有没有装都算正常
try:
    wok, wdetail = core.winget_state()
    print('  [ok ] winget: %s — %s' % ('可用' if wok else '不可用', wdetail))
except Exception as exc:
    print('  [BAD] winget_state 异常: %r' % (exc,))
    FAIL += 1

try:
    aok, adetail = core.apple_support_state()
    print('  [ok ] Apple 组件本地探测: %s — %s'
          % ('已装' if aok else '未装', adetail))
except Exception as exc:
    print('  [BAD] apple_support_state 异常: %r' % (exc,))
    FAIL += 1

# 安装入口必须存在且可调用（不真的调用，只看签名）
for fn in ('pip_install', 'install_apple_support', 'open_url'):
    if not callable(getattr(core, fn, None)):
        print('  [BAD] hud_core.%s 不存在' % fn)
        FAIL += 1
print('  [ok ] 安装入口齐全: pip_install / install_apple_support / open_url')


# ================================================================
section(4, '无设备时的错误处理')
# ================================================================
try:
    dev = core.probe_device()
    print('  probe_device() -> %r' % (dev,))
except Exception as exc:
    print('  [BAD] probe_device 抛出异常: %r' % (exc,))
    FAIL += 1
    dev = None

try:
    apps = core.fetch_apps()
    print('  fetch_apps() -> %d 个应用（设备已连接）' % len(apps))
except core.HudError as exc:
    print('  fetch_apps() 抛 HudError（预期行为）:')
    print('    %s' % str(exc).replace('\n', '\n    '))
except Exception as exc:
    print('  [BAD] 抛出了非 HudError: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1


# ================================================================
section(5, 'WPF 桥接（hud_bridge.py，不依赖 Tkinter/pywebview）')
# ================================================================
import json
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(ROOT, 'hud_bridge.py')


def run_bridge(*args):
    proc = subprocess.run(
        [sys.executable, BRIDGE, *args], capture_output=True, text=True,
        encoding='utf-8', timeout=120)
    events = []
    result = None
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        events.append(msg)
        if msg.get('type') == 'result':
            result = msg
    return proc, events, result


try:
    proc, events, res = run_bridge('refresh', '--preview')
    check('桥接 refresh --preview 退出码', proc.returncode, 0)
    check('桥接返回 result', res is not None, True)
    check('预览标记', (res or {}).get('preview'), True)
    check('预览设备为 iPad Pro', (res or {}).get('device', {}).get('name'), 'iPad Pro')
    check('预览应用数量', len((res or {}).get('apps', [])), 24)
    check('预览标记为非真实设备',
          (res or {}).get('device', {}).get('udid'), '00008110-DEMO-PREVIEW')
    logs = [e.get('text') for e in events if e.get('type') == 'log']
    check('预览返回日志', len(logs) >= 1, True)
except Exception as exc:
    print('  [BAD] 桥接预览测试失败: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

try:
    proc, events, res = run_bridge('check')
    check('桥接 check 退出码', proc.returncode, 0)
    items = (res or {}).get('items', [])
    check('环境检查项齐全', [it['key'] for it in items],
          ['python', 'pip', core.REQUIRED_PACKAGE, 'usbmux',
           'apple_driver', 'device'])
    check('桥接 check 返回状态', (res or {}).get('ok'), True)
except Exception as exc:
    print('  [BAD] 桥接环境检查测试失败: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

check('WPF 项目文件存在',
      os.path.exists(os.path.join(ROOT, 'wpf', 'MetalHudLauncher',
                                  'MetalHudLauncher.csproj')), True)
print('  hud_bridge.py 与 wpf/ 项目文件存在；GUI 需在 Windows 上用 dotnet 构建。')


print('')
print('=' * 68)
if FAIL == 0:
    print('全部通过')
else:
    print('有 %d 项失败' % FAIL)
print('=' * 68)
sys.exit(1 if FAIL else 0)