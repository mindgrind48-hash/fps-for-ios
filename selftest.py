#!/usr/bin/env python3
"""selftest.py — Automated self-tests

Verify hud_core logic, dependency checks, and error handling when no device is connected.
The tests also check the WPF bridge. No iPad is required, and nothing is actually installed.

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
section(1, 'Game classification (validated against observed bundle IDs)')
# ================================================================
import hud_core as core

print('  Subprocess interpreter: %s' % core.PY)
if not core.PY.lower().endswith('python.exe'):
    print('  [BAD] Child processes should use python.exe (pythonw can cause pipe issues)')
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
check('HUD injection enabled', core.build_env(inject=True), ['MTL_HUD_ENABLED=1'])
check('HUD injection with scale', core.build_env(inject=True, scale='0.35'),
      ['MTL_HUD_ENABLED=1', 'MTL_HUD_SCALE=0.35'])
check('HUD injection disabled', core.build_env(inject=False), [])


# ================================================================
section(2, 'Dependency check: check_environment()')
# ================================================================
try:
    items = core.check_environment()
except Exception as exc:
    print('  [BAD] check_environment raised an exception: %r' % (exc,))
    traceback.print_exc()
    items = []
    FAIL += 1

KEYS = ['python', 'pip', core.REQUIRED_PACKAGE, 'usbmux',
        'apple_driver', 'device']
got_keys = [it['key'] for it in items]
check('All check items are present', got_keys, KEYS)

for it in items:
    mark = ('ok ' if it['ok'] is True
            else ('BAD' if it['ok'] is False else '·  '))
    print('  [%s] %-22s %s' % (mark, it['label'], it['detail']))

by_key = {it['key']: it for it in items}
check('Python is reported as available', by_key.get('python', {}).get('ok'), True)
check('pip is reported as available', by_key.get('pip', {}).get('ok'), True)
check('pymobiledevice3 is reported as installed',
      by_key.get(core.REQUIRED_PACKAGE, {}).get('ok'), True)

missing_fix = [it['key'] for it in items if 'fix' not in it]
check('Every item has a fix field', missing_fix, [])

dead_end = [it['key'] for it in items
            if it['ok'] is not True and it['key'] != 'device'
            and not it['fix']]
check('Every missing requirement has a repair option', dead_end, [])


# ================================================================
section(3, 'Installation flow (decision logic and streamed output; no actual installation)')
# ================================================================

need = {it['key']: it for it in items if it['ok'] is not True}
check('Installed pymobiledevice3 is not in the pending-install list',
      core.REQUIRED_PACKAGE in need, False)
print('  Pending items: %s' % (list(need) or '(none)'))

# Streaming subprocess returns output and the correct exit code
try:
    lines = []
    rc, out = core._run_stream(
        [core.PY, '-c', "print('hello'); print('world')"],
        timeout=60, log=lines.append)
    check('Streaming command exit code', rc, 0)
    check('Output was captured', 'hello' in out and 'world' in out, True)
    check('Log callback received output lines', len(lines) >= 2, True)
except Exception as exc:
    print('  [BAD] _run_stream raised an exception: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

# Failure path: preserve non-zero exit code and merge stderr into output
try:
    rc, out = core._run_stream(
        [core.PY, '-c', "import sys; sys.stderr.write('boom'); sys.exit(3)"],
        timeout=60)
    check('Failure exit code is preserved', rc, 3)
    check('stderr was merged into output', 'boom' in out, True)
except Exception as exc:
    print('  [BAD] Failure path raised an exception: %r' % (exc,))
    FAIL += 1

# Timed-out commands are terminated instead of hanging forever
try:
    rc, out = core._run_stream(
        [core.PY, '-c', 'import time; time.sleep(30)'], timeout=3)
    check('Timeout returns 124', rc, 124)
except Exception as exc:
    print('  [BAD] Timeout path raised an exception: %r' % (exc,))
    FAIL += 1

# These probes should not crash, whether or not the components are installed
try:
    wok, wdetail = core.winget_state()
    print('  [ok ] winget: %s — %s' % ('Available' if wok else 'Unavailable', wdetail))
except Exception as exc:
    print('  [BAD] winget_state raised an exception: %r' % (exc,))
    FAIL += 1

try:
    aok, adetail = core.apple_support_state()
    print('  [ok ] Local Apple component check: %s — %s'
          % ('Installed' if aok else 'Not installed', adetail))
except Exception as exc:
    print('  [BAD] apple_support_state raised an exception: %r' % (exc,))
    FAIL += 1

# Installation entry points must exist and be callable (checked without invoking them)
for fn in ('pip_install', 'install_apple_support', 'open_url'):
    if not callable(getattr(core, fn, None)):
        print('  [BAD] hud_core.%s does not exist' % fn)
        FAIL += 1
print('  [ok ] All installation entry points are present: pip_install / install_apple_support / open_url')


# ================================================================
section(4, 'Error handling when no device is connected')
# ================================================================
try:
    dev = core.probe_device()
    print('  probe_device() -> %r' % (dev,))
except Exception as exc:
    print('  [BAD] probe_device raised an exception: %r' % (exc,))
    FAIL += 1
    dev = None

try:
    apps = core.fetch_apps()
    print('  fetch_apps() -> %d app(s) (device connected)' % len(apps))
except core.HudError as exc:
    print('  fetch_apps() raised HudError (expected behavior):')
    print('    %s' % str(exc).replace('\n', '\n    '))
except Exception as exc:
    print('  [BAD] A non-HudError exception was raised: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1


# ================================================================
section(5, 'WPF bridge (hud_bridge.py; no Tkinter or pywebview dependency)')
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
    check('Bridge refresh --preview exit code', proc.returncode, 0)
    check('Bridge returned a result', res is not None, True)
    check('Preview flag', (res or {}).get('preview'), True)
    check('Preview device is iPad Pro', (res or {}).get('device', {}).get('name'), 'iPad Pro')
    check('Number of preview apps', len((res or {}).get('apps', [])), 24)
    check('Preview device uses a demo identifier',
          (res or {}).get('device', {}).get('udid'), '00008110-DEMO-PREVIEW')
    logs = [e.get('text') for e in events if e.get('type') == 'log']
    check('Preview returned log messages', len(logs) >= 1, True)
except Exception as exc:
    print('  [BAD] Bridge preview test failed: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

try:
    proc, events, res = run_bridge('check')
    check('Bridge check exit code', proc.returncode, 0)
    items = (res or {}).get('items', [])
    check('All environment check items are present', [it['key'] for it in items],
          ['python', 'pip', core.REQUIRED_PACKAGE, 'usbmux',
           'apple_driver', 'device'])
    check('Bridge check reports success', (res or {}).get('ok'), True)
except Exception as exc:
    print('  [BAD] Bridge environment check failed: %r' % (exc,))
    traceback.print_exc()
    FAIL += 1

check('WPF project file exists',
      os.path.exists(os.path.join(ROOT, 'wpf', 'MetalHudLauncher',
                                  'MetalHudLauncher.csproj')), True)
print('  hud_bridge.py and the WPF project files are present; build the GUI on Windows with dotnet.')


print('')
print('=' * 68)
if FAIL == 0:
    print('All tests passed')
else:
    print('%d test(s) failed' % FAIL)
print('=' * 68)
sys.exit(1 if FAIL else 0)