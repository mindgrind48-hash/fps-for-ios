#!/usr/bin/env python3
"""hud_core.py — iPad Metal HUD 的核心逻辑

被 hud.py（命令行）和 hud_gui.pyw（图形界面）共用，本身不打印任何东西。

原理
  iPadOS 设置里的 Developer -> Show Graphics HUD 开关，只对带
  get-task-allow entitlement 的进程生效（Xcode 调试构建 / 自签应用）。
  App Store 应用没有这个 entitlement，所以那个开关对它们无效。

  但 Metal 运行时在进程启动时读取环境变量 MTL_HUD_ENABLED，
  这是进程级的，不检查应用签名，因此对 App Store 应用同样有效。
  用 USB 走 developer dvt launch --env 把它注入进去即可。

  这在 macOS 上是 devicectl device process launch -e，
  但 devicectl 只有 Mac 有 —— 这就是纯 Windows 方案少有人提的原因。

文件后半段是依赖自检与安装，供界面的「依赖检查 / 一键安装」用。
"""

import json
import os
import subprocess
import sys
import time

__all__ = [
    'HudError', 'list_devices', 'probe_device', 'fetch_apps', 'launch',
    'DEFAULT_DEVICE_OPTS', 'classify_game', 'mount_ddi', 'build_env',
    'kill_app',
    # 依赖自检与安装
    'REQUIRED_PACKAGE', 'APPLE_DOWNLOAD_URL', 'PYTHON_DOWNLOAD_URL',
    'check_environment', 'pip_install', 'install_apple_support', 'open_url',
    'package_version', 'python_info', 'pip_version', 'winget_state',
    'apple_support_state', 'usbmux_state',
]

# ---------------------------------------------------------------- 子进程

DEFAULT_DEVICE_OPTS = ('--userspace',)

# 防止 pythonw 下每次调用都闪一个黑窗
_CREATE_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0


def _base_python():
    """图形界面用 pythonw 启动时，子进程仍走 python.exe，避免管道异常。"""
    exe = sys.executable
    folder, name = os.path.split(exe)
    if name.lower() in ('pythonw.exe', 'pythonw'):
        cand = os.path.join(folder, 'python.exe')
        if os.path.exists(cand):
            return cand
    return exe


PY = _base_python()
_PMD3 = [PY, '-m', 'pymobiledevice3']


class HudError(Exception):
    """给界面直接显示的、带人话描述的错误。"""


def _run(args, timeout=240, _allow_fallback=True):
    """跑子进程，返回 (returncode, stdout, stderr)。

    优先用管道抓输出。某些受限环境（无控制台的 pythonw、
    或禁止子进程打开匿名管道的沙箱）会拒绝管道，此时自动退回到
    临时文件重定向 —— 这条路子进程写的是普通文件，不受管道限制。
    """
    try:
        p = subprocess.run(
            args, capture_output=True, text=True,
            encoding='utf-8', errors='replace', timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
        )
        return p.returncode, p.stdout or '', p.stderr or ''
    except FileNotFoundError as exc:
        raise HudError('找不到 Python 解释器：%s' % args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise HudError('命令超时（超过 %s 秒）' % timeout) from exc
    except OSError as exc:
        if not _allow_fallback:
            raise HudError('无法启动子进程：%r' % (exc,)) from exc
        return _run_via_files(args, timeout)


def _run_via_files(args, timeout):
    """管道不可用时的退路：把 stdout/stderr 重定向到临时文件。"""
    import tempfile

    out_path = err_path = None
    try:
        fd_o, out_path = tempfile.mkstemp(suffix='.out')
        os.close(fd_o)
        fd_e, err_path = tempfile.mkstemp(suffix='.err')
        os.close(fd_e)

        with open(out_path, 'w', encoding='utf-8') as fo, \
                open(err_path, 'w', encoding='utf-8') as fe:
            p = subprocess.run(args, stdout=fo, stderr=fe, timeout=timeout,
                               creationflags=_CREATE_NO_WINDOW)

        with open(out_path, 'r', encoding='utf-8', errors='replace') as f:
            out = f.read()
        with open(err_path, 'r', encoding='utf-8', errors='replace') as f:
            err = f.read()
        return p.returncode, out, err
    except subprocess.TimeoutExpired as exc:
        raise HudError('命令超时（超过 %s 秒）' % timeout) from exc
    except Exception as exc:
        raise HudError('无法启动子进程：%r' % (exc,)) from exc
    finally:
        for path in (out_path, err_path):
            if path:
                try:
                    os.unlink(path)
                except Exception:
                    pass


def _run_stream(args, timeout=1800, log=None, poll=0.4):
    """跑子进程，边跑边把新增输出喂给 log 回调。

    安装类命令（pip / winget）要跑几分钟，只给个转圈没法判断卡在哪，
    所以这里要实时输出。同样不走管道：子进程写普通文件，我们轮询读，
    这样在 pythonw 和受限沙箱里都不会被管道限制卡住。

    返回 (returncode, 全部输出文本)。124 表示超时。
    """
    import tempfile

    fd, path = tempfile.mkstemp(suffix='.stream')
    os.close(fd)
    read_pos = 0
    rc = None
    try:
        fout = open(path, 'wb')
        try:
            p = subprocess.Popen(
                args, stdout=fout, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=_CREATE_NO_WINDOW)
        except OSError as exc:
            fout.close()
            raise HudError('无法启动子进程：%r' % (exc,)) from exc

        t0 = time.time()
        reader = open(path, 'rb')
        try:
            while True:
                rc = p.poll()
                try:
                    reader.seek(read_pos)
                    data = reader.read()
                    read_pos = reader.tell()
                except Exception:
                    data = b''
                if data and log:
                    text = data.decode('utf-8', 'replace')
                    for line in text.splitlines():
                        if line.strip():
                            try:
                                log(line.rstrip())
                            except Exception:
                                pass
                if rc is not None:
                    break
                if time.time() - t0 > timeout:
                    p.kill()
                    p.wait()
                    rc = 124
                    break
                time.sleep(poll)
        finally:
            reader.close()
        fout.close()

        with open(path, 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
        if rc == 124:
            return 124, text + '\n（命令超时，已强制结束）'
        return rc, text
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def _tail(text, n=10):
    """取输出的最后 n 行非空内容，用来当错误摘要。"""
    lines = [l for l in (text or '').splitlines() if l.strip()]
    return '\n'.join(lines[-n:])


def _load_json(txt):
    """pymobiledevice3 偶尔会在 JSON 前后带日志行，这里容错解析。"""
    txt = (txt or '').strip()
    if not txt:
        raise ValueError('输出为空')
    try:
        return json.loads(txt)
    except Exception:
        pass
    lines = txt.splitlines()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith('[') or s.startswith('{'):
            try:
                return json.loads('\n'.join(lines[i:]))
            except Exception:
                continue
    raise ValueError('没有找到 JSON')


# ---------------------------------------------------------------- 设备


def list_devices():
    """返回 USB 上的设备列表（可能为空）。"""
    rc, out, err = _run(_PMD3 + ['usbmux', 'list'], 60)
    try:
        data = _load_json(out)
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    return [d for d in data if isinstance(d, dict)]


def probe_device():
    """返回第一台 USB 设备的信息 dict；没有设备时返回 None。"""
    devs = list_devices()
    if not devs:
        return None
    d = devs[0]
    return {
        'name': d.get('DeviceName') or '未知设备',
        'model': d.get('ProductType') or '',
        'os': d.get('ProductVersion') or '',
        'build': d.get('BuildVersion') or '',
        'udid': d.get('UniqueDeviceID') or d.get('Identifier') or '',
        'connection': d.get('ConnectionType') or 'USB',
    }


# ---------------------------------------------------------------- 应用

# 已知的游戏 / 图形类 bundle id 片段。App Store 应用无法离线读取
# 二进制来确认是否链接了 Metal.framework，这里用发行商前缀做启发式判断，
# 界面上明确标注为“疑似”，不假装是精确检测。
_GAME_ID_HINTS = (
    'mojang', 'gameloft', 'rockstar', 'rockstrgames', 'epicgames',
    'activision', 'ubisoft', 'supercell', 'roblox', 'innersloth', 'ustwo',
    'zynga', 'hyperbeard', 'devolver', 'playdead', 'fingersoft', 'imangi',
    'halfbrick', 'rovio', 'mediocre', 'noodlecake', 'sega', 'capcom',
    'square-enix', 'squareenix', 'bandainamco', 'koeitecmo', 'cygames',
    'mihoyo', 'hoyoverse', 'garena', 'vng.', 'pubg', 'freefire',
    'riotgames', 'blizzard', 'bethesda', 'take2', 'nintendo', 'pokemon',
    'niantic', 'scopely', 'dreamhaven', 'plarium', 'lilithgame',
    'archosaur', 'yoozoo', 'hypergryph', 'shootergame',
    'tencent.ig', 'tencent.tmgp', 'tencent.qqgame',
    'king.com', 'ea.gp', 'ea.', '2k.', 'igg.',
    # 国内发行商 / 具体游戏
    'netease.mc', 'netease.games', 'netease.moba', 'netease.onmyoji',
    'netease.identity', 'netease.reg', 'netease.tom',
    'pwrd.', 'tmgp.', 'smoba', 'xiaoheihe.game',
    'minecraft', 'roblox',
)

_GAME_NAME_HINTS = (
    'gta', 'asphalt', 'minecraft', 'roblox', 'among us', 'free fire',
    'pubg', 'call of duty', 'clash', 'brawl', 'clans', 'warzone',
    '原神', '崩坏', '王者', '和平精英', '使命召唤', '幻塔', '明日方舟',
    '第五人格', '我的世界', '香肠派对', '光遇', '游戏',
)


def classify_game(bundle_id, display_name):
    """粗略判断是不是游戏类应用（疑似用 Metal 渲染）。"""
    bid = (bundle_id or '').lower()
    name = (display_name or '').lower()
    for h in _GAME_ID_HINTS:
        if h in bid:
            return True
    for h in _GAME_NAME_HINTS:
        if h in name:
            return True
    return False


def fetch_apps(device_opts=DEFAULT_DEVICE_OPTS):
    """列出设备上用户安装的应用。

    返回 [{'bid','name','version','game','path'}, ...]，按名称排序。
    失败时抛 HudError。
    """
    rc, out, err = _run(
        _PMD3 + ['developer', 'dvt', 'applist'] + list(device_opts), 300)

    txt = (out or '').strip()
    if not txt:
        detail = (err or '').strip()[:300]
        if 'not connected' in detail.lower():
            raise HudError('设备未连接。请插好数据线、解锁 iPad，'
                           '并在弹窗中点“信任此电脑”。')
        raise HudError('读取应用列表失败。\n%s' % (detail or '无输出'))

    try:
        data = _load_json(txt)
    except Exception as exc:
        raise HudError('无法解析应用列表（%s）。\n%s' % (exc, txt[:200])) from exc

    seen = {}
    for a in data:
        if not isinstance(a, dict) or a.get('Type') != 'User':
            continue
        bid = a.get('CFBundleIdentifier')
        if not bid or bid in seen:
            continue
        name = a.get('DisplayName') or bid.split('.')[-1]
        seen[bid] = {
            'bid': bid,
            'name': name,
            'version': a.get('Version') or '',
            'game': classify_game(bid, name),
            'path': a.get('BundlePath') or '',
        }

    return sorted(seen.values(), key=lambda x: x['name'].lower())


# ---------------------------------------------------------------- 启动


def build_env(inject=True, scale=None, align=None):
    """构造要注入的环境变量列表。"""
    if not inject:
        return []
    envs = ['MTL_HUD_ENABLED=1']
    if scale is not None and str(scale).strip():
        envs.append('MTL_HUD_SCALE=%s' % scale)
    if align:
        envs.append('MTL_HUD_ALIGNMENT=%s' % align)
    return envs


def kill_app(bundle_id, device_opts=DEFAULT_DEVICE_OPTS):
    """结束已在运行的实例，忽略失败（本来就没在跑也会报错）。"""
    try:
        _run(_PMD3 + ['developer', 'dvt', 'kill'] + list(device_opts) + [bundle_id],
             120)
    except HudError:
        pass


def launch(bundle_id, inject=True, scale=None, align=None, kill_first=True,
           device_opts=DEFAULT_DEVICE_OPTS, log=None):
    """带 Metal HUD 启动应用。

    返回 (ok: bool, message: str)。log 是可选的单参数回调，用于逐步报进度。
    """
    def say(msg):
        if log:
            try:
                log(msg)
            except Exception:
                pass

    opts = list(device_opts)

    if kill_first:
        say('结束已在运行的实例…')
        kill_app(bundle_id, opts)
        time.sleep(1.2)

    envs = build_env(inject, scale, align)
    cmd = _PMD3 + ['developer', 'dvt', 'launch'] + opts
    for e in envs:
        cmd += ['--env', e]
    cmd += [bundle_id]

    say('注入 %s' % ('、'.join(envs) if envs else '(无)'))
    rc, out, err = _run(cmd, 300)

    msg = (out or '').strip() or (err or '').strip()
    msg = msg[:400]

    if rc != 0:
        low = msg.lower()
        if 'not connected' in low:
            hint = '设备未连接，请重新插线并在 iPad 上点“信任此电脑”。'
        elif 'invalid' in low and 'service' in low:
            hint = ('开发者服务不可用。请在界面点“依赖检查”，'
                    '或手动执行：\n'
                    'python -m pymobiledevice3 mounter auto-mount')
        elif 'not found' in low or 'no such' in low:
            hint = '找不到该 bundle id，请点“刷新”重新读取应用列表。'
        else:
            hint = ('启动失败。部分游戏有反调试保护，会拒绝以调试方式启动，'
                    '这类应用无法用本工具。')
        return False, '%s\n\n%s' % (msg or '(无输出)', hint)

    say('已启动：%s' % msg)
    return True, msg


def mount_ddi(device_opts=DEFAULT_DEVICE_OPTS):
    """挂载开发者磁盘镜像（applist 报服务错误时用）。"""
    rc, out, err = _run(_PMD3 + ['mounter', 'auto-mount'], 600)
    return rc == 0, ((out or '').strip() or (err or '').strip())[:400]


# ================================================================
#  依赖自检与安装
# ================================================================

REQUIRED_PACKAGE = 'pymobiledevice3'
APPLE_DOWNLOAD_URL = 'https://support.apple.com/zh-cn/106372'
PYTHON_DOWNLOAD_URL = 'https://www.python.org/downloads/windows/'

# winget 里可能提供 Apple 设备支持的包 id，按优先级排列。
# 不硬编码假设哪个存在，运行时先 search 确认再用。
_APPLE_WINGET_IDS = ('Apple.AppleDevices', 'Apple.iTunes')


def python_info():
    """当前解释器信息。"""
    return {
        'version': '%d.%d.%d' % sys.version_info[:3],
        'exe': PY,
        'ok': sys.version_info >= (3, 8),
    }


def package_version(name):
    """已安装则返回版本号，否则 None。

    走 importlib.metadata，在当前进程里直接查，不启子进程，很快。
    """
    try:
        from importlib.metadata import version as _v
        return _v(name)
    except Exception:
        return None


def pip_version():
    """返回 pip 版本行；不可用返回 None。"""
    try:
        rc, out, err = _run([PY, '-m', 'pip', '--version'], 90)
    except HudError:
        return None
    if rc != 0:
        return None
    lines = (out or err).strip().splitlines()
    return lines[0].strip() if lines else 'pip'


def _apple_support_dirs():
    """磁盘上 Apple 移动设备支持组件的可能位置。"""
    pf = os.environ.get('ProgramFiles') or r'C:\Program Files'
    pf86 = os.environ.get('ProgramFiles(x86)') or r'C:\Program Files (x86)'
    cands = [
        os.path.join(pf, 'Common Files', 'Apple', 'Mobile Device Support'),
        os.path.join(pf86, 'Common Files', 'Apple', 'Mobile Device Support'),
        os.path.join(pf, 'Apple', 'Apple Devices'),
        os.path.join(pf, 'Apple', 'Mobile Device Support'),
        os.path.join(pf86, 'Apple', 'Mobile Device Support'),
    ]
    return [p for p in cands if os.path.isdir(p)]


def _apple_services():
    """注册表里 Apple 移动设备相关的服务名。"""
    names = []
    try:
        import winreg
    except Exception:
        return names
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r'SYSTEM\CurrentControlSet\Services')
    except Exception:
        return names
    try:
        i = 0
        while True:
            try:
                n = winreg.EnumKey(key, i)
            except OSError:
                break
            i += 1
            low = n.lower()
            if any(t in low for t in ('applemobiledevice', 'usbmux',
                                      'appledevices')):
                names.append(n)
    finally:
        try:
            key.Close()
        except Exception:
            pass
    return sorted(set(names))


def apple_support_state():
    """本地探测 Apple 移动设备支持组件。返回 (ok, detail)。只读，不联网。"""
    dirs = _apple_support_dirs()
    svcs = _apple_services()
    if dirs:
        return True, '已安装（%s）' % dirs[0]
    if svcs:
        return True, '已安装（服务 %s）' % '、'.join(svcs[:2])
    return False, '未检测到 Apple 移动设备支持组件'


def usbmux_state():
    """能不能真的和 usbmux 说上话。返回 (ok, detail, devices)。

    这一项比查文件更有说服力：驱动装没装，试一次就知道。
    需要 pymobiledevice3 已安装，否则返回 False。
    """
    try:
        rc, out, err = _run(_PMD3 + ['usbmux', 'list'], 90)
    except HudError as exc:
        return False, str(exc), []
    txt = (out or '').strip()
    if rc != 0:
        lines = [l for l in ((err or out) or '').strip().splitlines() if l.strip()]
        return False, (lines[-1] if lines else 'usbmux 调用失败')[:160], []
    try:
        data = _load_json(txt)
    except Exception:
        return False, 'usbmux 返回了无法解析的内容', []
    if not isinstance(data, list):
        return False, 'usbmux 返回结构异常', []
    return True, '可用', [d for d in data if isinstance(d, dict)]


def winget_state():
    """winget 是否可用。返回 (ok, 版本行或原因)。"""
    try:
        rc, out, err = _run(['winget', '--version'], 90)
    except HudError:
        return False, '未找到 winget（可在 Microsoft Store 安装“应用安装程序”）'
    if rc != 0:
        # Windows 退出码有时以无符号 32 位回来，有时是有符号，
        # 统一掩到 32 位再比，两种写法都能认出 0x8A150001。
        rc_u = rc & 0xFFFFFFFF
        msg = ' '.join(((err or out) or '').split())[:160]
        # 0x8A150001 = APPINSTALLER_CLI_ERROR_INTERNAL_ERROR。
        # 在非交互会话（服务、被沙箱包裹的父进程）里跑 winget 很常见，
        # 用户双击启动时一般不会遇到。
        if rc_u == 0x8A150001 or '8a150001' in msg.lower():
            return False, ('winget 在当前会话中无法运行（0x8A150001），'
                           '双击启动本程序通常就正常了')
        return False, msg or ('winget 调用失败（退出码 0x%08X）' % rc_u)
    lines = (out or err).strip().splitlines()
    return True, (lines[0].strip() if lines else 'winget')


def check_environment():
    """跑一遍完整自检，返回检查项列表。

    每项是一个 dict：
      key     稳定标识
      label   显示名
      ok      True / False / None（None = 前置缺失，本项没测）
      detail  一句话说明
      fix     None / 'pip' / 'pymobiledevice3' / 'apple' / 'browser_apple'
              / 'browser_python'
    """
    items = []

    info = python_info()
    items.append({
        'key': 'python',
        'label': 'Python 解释器',
        'ok': info['ok'],
        'detail': '%s　%s' % (info['version'], info['exe']),
        'fix': None if info['ok'] else 'browser_python',
    })

    pipv = pip_version()
    items.append({
        'key': 'pip',
        'label': 'pip',
        'ok': bool(pipv),
        'detail': pipv or '不可用，建议重装 Python 并勾选 pip',
        'fix': None if pipv else 'pip',
    })

    pkg = package_version(REQUIRED_PACKAGE)
    items.append({
        'key': REQUIRED_PACKAGE,
        'label': REQUIRED_PACKAGE,
        'ok': bool(pkg),
        'detail': ('已安装 %s' % pkg) if pkg else '未安装（USB 通信全靠它）',
        'fix': REQUIRED_PACKAGE,
    })

    if pkg:
        uok, udetail, devs = usbmux_state()
    else:
        uok, udetail, devs = None, '需要先安装 %s' % REQUIRED_PACKAGE, []
    items.append({
        'key': 'usbmux',
        'label': 'usbmux 通信',
        'ok': uok,
        'detail': udetail,
        # If usbmux is unavailable on Windows, offer the Apple driver installer.
        'fix': 'apple',
    })

    lok, ldetail = apple_support_state()
    if uok:
        # 实测能通，比查文件可靠，就算本地没找到痕迹也判为就绪
        aok, adetail = True, '%s（usbmux 实测可用）' % ldetail
    else:
        aok, adetail = lok, ldetail
    items.append({
        'key': 'apple_driver',
        'label': 'Apple 移动设备支持',
        'ok': aok,
        'detail': adetail,
        'fix': 'apple',
    })

    if devs:
        d = devs[0]
        dok = True
        ddetail = '%s · %s %s · %s' % (
            d.get('DeviceName') or '未知设备',
            d.get('DeviceClass') or '',
            d.get('ProductVersion') or '',
            d.get('ConnectionType') or 'USB')
    elif uok:
        dok = False
        ddetail = '通信正常，但没有设备。插线并解锁 iPad。'
    else:
        dok = None
        ddetail = '需要 usbmux 可用后才能检测'
    items.append({
        'key': 'device',
        'label': 'iPad 连接',
        'ok': dok,
        'detail': ddetail,
        'fix': None,
    })

    return items


def pip_install(spec=None, upgrade=True, user=False, log=None, timeout=1800):
    """跑 pip install，输出实时喂给 log。返回 (ok, message)。

    spec 可以是包名，也可以是 'pip' 这种要升级的组件。
    """
    if not spec:
        spec = REQUIRED_PACKAGE
    args = [PY, '-m', 'pip', 'install']
    if upgrade:
        args.append('--upgrade')
    if user:
        args.append('--user')
    args.append(spec)

    if log:
        log('$ ' + ' '.join(args))

    try:
        rc, out = _run_stream(args, timeout, log)
    except HudError as exc:
        return False, str(exc)

    if rc == 0:
        return True, '安装完成。' + (
            '\n' + _tail(out, 3) if _tail(out, 3) else '')

    tail = _tail(out, 12)
    low = (out or '').lower()
    if 'access is denied' in low or 'permissionerror' in low \
            or 'winerror 5' in low:
        tail += ('\n\n提示：当前 Python 装在需要管理员权限的目录。'
                 '请关掉本程序，右键“以管理员身份运行”再试。')
    elif 'no matching distribution' in low or 'could not find a version' in low:
        tail += '\n\n提示：检查网络/代理。国内可加镜像源，例如\n' \
                '  pip install -U pymobiledevice3 -i ' \
                'https://pypi.tuna.tsinghua.edu.cn/simple'
    return False, tail


def install_apple_support(log=None, timeout=2400):
    """用 winget 装 Apple 设备支持。返回 (ok, message)。

    装之前先 winget search 确认包真的存在，不硬猜包 id。
    """
    ok, info = winget_state()
    if not ok:
        return False, ('%s\n\n可手动下载安装：%s'
                       % (info, APPLE_DOWNLOAD_URL))

    target = None
    for pid in _APPLE_WINGET_IDS:
        try:
            rc, out, err = _run(
                ['winget', 'search', '--id', pid, '--exact',
                 '--accept-source-agreements'], 180)
        except HudError:
            continue
        if rc == 0 and pid.lower() in (out or '').lower():
            target = pid
            break

    if target is None:
        return False, ('winget 源里没找到 Apple 设备支持包。\n'
                       '请点旁边的“去下载”，或手动访问：\n%s'
                       % APPLE_DOWNLOAD_URL)

    args = ['winget', 'install', '--id', target, '--exact',
            '--accept-package-agreements', '--accept-source-agreements']
    if log:
        log('$ ' + ' '.join(args))

    try:
        rc, out = _run_stream(args, timeout, log)
    except HudError as exc:
        return False, str(exc)

    if rc == 0:
        return True, ('已安装 %s。\n'
                      '如果马上插 iPad 没反应，重启一次电脑再试。' % target)
    return False, _tail(out, 12)


def open_url(url):
    """用系统默认浏览器打开链接。返回是否成功。"""
    try:
        if os.name == 'nt':
            os.startfile(url)  # noqa: S606 - 用户点按钮才会走到这里
        else:
            import webbrowser
            webbrowser.open(url)
        return True
    except Exception:
        return False