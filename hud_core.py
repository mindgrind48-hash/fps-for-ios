#!/usr/bin/env python3
"""hud_core.py — Core logic for the iPad Metal Performance HUD

Shared by hud.py (CLI) and the desktop UI. This module does not print directly.

How it works
  The Developer > Show Graphics HUD toggle in iPadOS Settings only works for processes with the
  get-task-allow entitlement (Xcode debug builds or self-signed apps).
  App Store apps do not have this entitlement, so that Settings toggle does not affect them.

  The Metal runtime reads the MTL_HUD_ENABLED environment variable when a process starts.
  This variable is process-specific and does not check the app signature, so it also works with App Store apps.
  Pass it at launch over USB using the developer dvt launch --env command.

  On macOS, the equivalent command is devicectl device process launch -e.
  However, devicectl is only available on Mac, which is why pure-Windows solutions are uncommon.

The second half of this file handles dependency checks and installation for the desktop UI.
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
    # Dependency checks and installation
    'REQUIRED_PACKAGE', 'APPLE_DOWNLOAD_URL', 'PYTHON_DOWNLOAD_URL',
    'check_environment', 'pip_install', 'install_apple_support', 'open_url',
    'package_version', 'python_info', 'pip_version', 'winget_state',
    'apple_support_state', 'usbmux_state',
]

# ---------------------------------------------------------------- Subprocesses

DEFAULT_DEVICE_OPTS = ('--userspace',)

# Prevent a console window from flashing for each call when running under pythonw
_CREATE_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0


def _base_python():
    """When the GUI is started with pythonw, run child processes with python.exe to avoid pipe issues."""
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
    """An error with a user-friendly message that can be displayed directly in the UI."""


def _run(args, timeout=240, _allow_fallback=True):
    """Run a subprocess and return (returncode, stdout, stderr).

    Prefer capturing output through pipes. Some restricted environments (pythonw without a console,
    or sandboxes that block anonymous pipes for child processes) reject pipes. In that case, fall back
    to temporary-file redirection. Child processes can write to ordinary files without pipe restrictions.
    """
    try:
        p = subprocess.run(
            args, capture_output=True, text=True,
            encoding='utf-8', errors='replace', timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
        )
        return p.returncode, p.stdout or '', p.stderr or ''
    except FileNotFoundError as exc:
        raise HudError('Python interpreter not found: %s' % args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise HudError('Command timed out after %s seconds.' % timeout) from exc
    except OSError as exc:
        if not _allow_fallback:
            raise HudError('Could not start subprocess: %r' % (exc,)) from exc
        return _run_via_files(args, timeout)


def _run_via_files(args, timeout):
    """Fallback for environments where pipes are unavailable: redirect stdout and stderr to temporary files."""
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
        raise HudError('Command timed out after %s seconds.' % timeout) from exc
    except Exception as exc:
        raise HudError('Could not start subprocess: %r' % (exc,)) from exc
    finally:
        for path in (out_path, err_path):
            if path:
                try:
                    os.unlink(path)
                except Exception:
                    pass


def _run_stream(args, timeout=1800, log=None, poll=0.4):
    """Run a subprocess and stream newly written output to the log callback.

    Installation commands (pip / winget) can take several minutes. A spinner alone does not show where it is stuck,
    so this function streams output in real time. It also avoids pipes: the child process writes to a regular file,
    which is polled so pythonw and restricted sandboxes do not get blocked by pipe limitations.

    Return (returncode, complete output text). Exit code 124 indicates a timeout.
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
            raise HudError('Could not start subprocess: %r' % (exc,)) from exc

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
            return 124, text + '\n(Command timed out and was forcefully stopped.)'
        return rc, text
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def _tail(text, n=10):
    """Return the last n non-empty output lines as an error summary."""
    lines = [l for l in (text or '').splitlines() if l.strip()]
    return '\n'.join(lines[-n:])


def _load_json(txt):
    """pymobiledevice3 sometimes writes log lines before or after JSON. Parse the JSON defensively."""
    txt = (txt or '').strip()
    if not txt:
        raise ValueError('Output was empty.')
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
    raise ValueError('No JSON data was found.')


# ---------------------------------------------------------------- Device


def list_devices():
    """Return the list of USB-connected devices (possibly empty)."""
    rc, out, err = _run(_PMD3 + ['usbmux', 'list'], 60)
    try:
        data = _load_json(out)
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    return [d for d in data if isinstance(d, dict)]


def probe_device():
    """Return information about the first USB device, or None if no device is connected."""
    devs = list_devices()
    if not devs:
        return None
    d = devs[0]
    return {
        'name': d.get('DeviceName') or 'Unknown Device',
        'model': d.get('ProductType') or '',
        'os': d.get('ProductVersion') or '',
        'build': d.get('BuildVersion') or '',
        'udid': d.get('UniqueDeviceID') or d.get('Identifier') or '',
        'connection': d.get('ConnectionType') or 'USB',
    }


# ---------------------------------------------------------------- Apps

# Known game/graphics-related bundle ID fragments. App Store app binaries cannot be inspected offline
# to confirm whether they link Metal.framework, so publisher prefixes are used as a heuristic.
# The UI labels these as potential games; this is not an exact detection.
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
    # Additional publisher prefixes and game identifiers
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
    """Heuristically classify whether an app is a game (and may use Metal rendering)."""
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
    """List user-installed apps on the connected device.

    Return [{'bid','name','version','game','path'}, ...], sorted by display name.
    Raise HudError if the operation fails.
    """
    rc, out, err = _run(
        _PMD3 + ['developer', 'dvt', 'applist'] + list(device_opts), 300)

    txt = (out or '').strip()
    if not txt:
        detail = (err or '').strip()[:300]
        if 'not connected' in detail.lower():
            raise HudError('Device not connected. Connect the USB cable and unlock your iPad, '
                           'and tap “Trust This Computer” when prompted.')
        raise HudError('Could not read the app list.\n%s' % (detail or 'no output'))

    try:
        data = _load_json(txt)
    except Exception as exc:
        raise HudError('Could not parse the app list (%s).\n%s' % (exc, txt[:200])) from exc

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


# ---------------------------------------------------------------- Launch


def build_env(inject=True, scale=None, align=None):
    """Build the list of environment variables to pass to the app."""
    if not inject:
        return []
    envs = ['MTL_HUD_ENABLED=1']
    if scale is not None and str(scale).strip():
        envs.append('MTL_HUD_SCALE=%s' % scale)
    if align:
        envs.append('MTL_HUD_ALIGNMENT=%s' % align)
    return envs


def kill_app(bundle_id, device_opts=DEFAULT_DEVICE_OPTS):
    """Stop an existing app instance. Ignore errors because the app may not already be running."""
    try:
        _run(_PMD3 + ['developer', 'dvt', 'kill'] + list(device_opts) + [bundle_id],
             120)
    except HudError:
        pass


def launch(bundle_id, inject=True, scale=None, align=None, kill_first=True,
           device_opts=DEFAULT_DEVICE_OPTS, log=None):
    """Launch an app with the Metal HUD enabled.

    Return (ok: bool, message: str). The optional single-argument log callback reports progress.
    """
    def say(msg):
        if log:
            try:
                log(msg)
            except Exception:
                pass

    opts = list(device_opts)

    if kill_first:
        say('Closing the existing app instance…')
        kill_app(bundle_id, opts)
        time.sleep(1.2)

    envs = build_env(inject, scale, align)
    cmd = _PMD3 + ['developer', 'dvt', 'launch'] + opts
    for e in envs:
        cmd += ['--env', e]
    cmd += [bundle_id]

    say('Enabling HUD environment: %s' % (', '.join(envs) if envs else '(none)'))
    rc, out, err = _run(cmd, 300)

    msg = (out or '').strip() or (err or '').strip()
    msg = msg[:400]

    if rc != 0:
        low = msg.lower()
        if 'not connected' in low:
            hint = 'Device not connected. Reconnect the USB cable and tap “Trust This Computer” on your iPad.'
        elif 'invalid' in low and 'service' in low:
            hint = ('Developer services are unavailable. Open “Environment” in the app, '
                    'or run this command manually:\n'
                    'python -m pymobiledevice3 mounter auto-mount')
        elif 'not found' in low or 'no such' in low:
            hint = 'Bundle ID not found. Click “Refresh” to reload the app list.'
        else:
            hint = ('Launch failed. Some games have anti-debugging protection and may refuse developer-service launches. '
                    'This tool cannot launch those apps.')
        return False, '%s\n\n%s' % (msg or '(no output)', hint)

    say('Launched: %s' % msg)
    return True, msg


def mount_ddi(device_opts=DEFAULT_DEVICE_OPTS):
    """Mount the developer disk image (use this if applist reports a service error)."""
    rc, out, err = _run(_PMD3 + ['mounter', 'auto-mount'], 600)
    return rc == 0, ((out or '').strip() or (err or '').strip())[:400]


# ================================================================
#  依赖自检与安装
# ================================================================

REQUIRED_PACKAGE = 'pymobiledevice3'
APPLE_DOWNLOAD_URL = 'https://support.apple.com/en-us/106372'
PYTHON_DOWNLOAD_URL = 'https://www.python.org/downloads/windows/'

# Possible winget package IDs for Apple device support, ordered by preference.
# Search at runtime to confirm a package exists instead of assuming a fixed package ID.
_APPLE_WINGET_IDS = ('Apple.AppleDevices', 'Apple.iTunes')


def python_info():
    """Return information about the current Python interpreter."""
    return {
        'version': '%d.%d.%d' % sys.version_info[:3],
        'exe': PY,
        'ok': sys.version_info >= (3, 8),
    }


def package_version(name):
    """Return the installed version, or None if the package is not installed.

    Use importlib.metadata in the current process. This is fast and does not start a subprocess.
    """
    try:
        from importlib.metadata import version as _v
        return _v(name)
    except Exception:
        return None


def pip_version():
    """Return the pip version line, or None if pip is unavailable."""
    try:
        rc, out, err = _run([PY, '-m', 'pip', '--version'], 90)
    except HudError:
        return None
    if rc != 0:
        return None
    lines = (out or err).strip().splitlines()
    return lines[0].strip() if lines else 'pip'


def _apple_support_dirs():
    """Return possible on-disk locations of Apple Mobile Device Support."""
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
    """Return Apple mobile-device-related service names from the Windows registry."""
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
    """Check locally for Apple Mobile Device Support. Return (ok, detail); this does not access the network."""
    dirs = _apple_support_dirs()
    svcs = _apple_services()
    if dirs:
        return True, 'Installed (%s)' % dirs[0]
    if svcs:
        return True, 'Installed (service: %s)' % ', '.join(svcs[:2])
    return False, 'Apple Mobile Device Support was not detected.'


def usbmux_state():
    """Check whether usbmux communication actually works. Return (ok, detail, devices).

    This is more reliable than checking for files: it tests whether the driver actually works.
    Requires pymobiledevice3 to be installed; otherwise returns False.
    """
    try:
        rc, out, err = _run(_PMD3 + ['usbmux', 'list'], 90)
    except HudError as exc:
        return False, str(exc), []
    txt = (out or '').strip()
    if rc != 0:
        lines = [l for l in ((err or out) or '').strip().splitlines() if l.strip()]
        return False, (lines[-1] if lines else 'usbmux command failed')[:160], []
    try:
        data = _load_json(txt)
    except Exception:
        return False, 'usbmux returned data that could not be parsed.', []
    if not isinstance(data, list):
        return False, 'usbmux returned an unexpected data structure.', []
    return True, 'Available', [d for d in data if isinstance(d, dict)]


def winget_state():
    """Check whether winget is available. Return (ok, version line or reason)."""
    try:
        rc, out, err = _run(['winget', '--version'], 90)
    except HudError:
        return False, 'winget was not found. Install “App Installer” from the Microsoft Store.'
    if rc != 0:
        # # Windows exit codes may be returned as unsigned or signed 32-bit values.
        # # Mask to 32 bits before comparison so both representations of 0x8A150001 are recognized.
        rc_u = rc & 0xFFFFFFFF
        msg = ' '.join(((err or out) or '').split())[:160]
        # # 0x8A150001 = APPINSTALLER_CLI_ERROR_INTERNAL_ERROR.
        # # winget often fails in non-interactive sessions (services or sandboxed parent processes).
        # # Users usually do not encounter this when launching the app by double-clicking it.
        if rc_u == 0x8A150001 or '8a150001' in msg.lower():
            return False, ('winget cannot run in this session (0x8A150001). '
                           'Launching this app by double-clicking it usually works.')
        return False, msg or ('winget failed (exit code 0x%08X).' % rc_u)
    lines = (out or err).strip().splitlines()
    return True, (lines[0].strip() if lines else 'winget')


def check_environment():
    """Run the complete environment check and return a list of results.

    Each item is a dictionary:
      key     stable identifier
      label   display name
      ok      True / False / None (None = prerequisite missing; this item was not tested)
      detail  short explanation
      fix     None / 'pip' / 'pymobiledevice3' / 'apple' / 'browser_apple'
              / 'browser_python'
    """
    items = []

    info = python_info()
    items.append({
        'key': 'python',
        'label': 'Python Interpreter',
        'ok': info['ok'],
        'detail': '%s　%s' % (info['version'], info['exe']),
        'fix': None if info['ok'] else 'browser_python',
    })

    pipv = pip_version()
    items.append({
        'key': 'pip',
        'label': 'pip',
        'ok': bool(pipv),
        'detail': pipv or 'Unavailable. Reinstall Python and make sure pip is selected.',
        'fix': None if pipv else 'pip',
    })

    pkg = package_version(REQUIRED_PACKAGE)
    items.append({
        'key': REQUIRED_PACKAGE,
        'label': REQUIRED_PACKAGE,
        'ok': bool(pkg),
        'detail': ('Installed: %s' % pkg) if pkg else 'Not installed (required for USB communication).',
        'fix': REQUIRED_PACKAGE,
    })

    if pkg:
        uok, udetail, devs = usbmux_state()
    else:
        uok, udetail, devs = None, 'Install %s first.' % REQUIRED_PACKAGE, []
    items.append({
        'key': 'usbmux',
        'label': 'usbmux Connection',
        'ok': uok,
        'detail': udetail,
        # If usbmux is unavailable on Windows, offer the Apple driver installer.
        'fix': 'apple',
    })

    lok, ldetail = apple_support_state()
    if uok:
        # 实测能通，比查文件可靠，就算本地没找到痕迹也判为就绪
        aok, adetail = True, '%s (usbmux connection verified)' % ldetail
    else:
        aok, adetail = lok, ldetail
    items.append({
        'key': 'apple_driver',
        'label': 'Apple Mobile Device Support',
        'ok': aok,
        'detail': adetail,
        'fix': 'apple',
    })

    if devs:
        d = devs[0]
        dok = True
        ddetail = '%s · %s %s · %s' % (
            d.get('DeviceName') or 'Unknown Device',
            d.get('DeviceClass') or '',
            d.get('ProductVersion') or '',
            d.get('ConnectionType') or 'USB')
    elif uok:
        dok = False
        ddetail = 'USB communication is working, but no device was found. Connect and unlock your iPad.'
    else:
        dok = None
        ddetail = 'Device detection requires a working usbmux connection.'
    items.append({
        'key': 'device',
        'label': 'iPad Connection',
        'ok': dok,
        'detail': ddetail,
        'fix': None,
    })

    return items


def pip_install(spec=None, upgrade=True, user=False, log=None, timeout=1800):
    """Run pip install and stream its output to the log. Return (ok, message).

    spec can be a package name or a component such as 'pip' that needs upgrading.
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
        return True, 'Installation complete.' + (
            '\n' + _tail(out, 3) if _tail(out, 3) else '')

    tail = _tail(out, 12)
    low = (out or '').lower()
    if 'access is denied' in low or 'permissionerror' in low \
            or 'winerror 5' in low:
        tail += ('\n\nTip: Python is installed in a directory that requires administrator privileges.'
                 'Close this app, right-click it, and choose “Run as administrator”.')
    elif 'no matching distribution' in low or 'could not find a version' in low:
        tail += '\n\nTip: Check your network or proxy settings. You can use a package mirror, for example:\n' \
                '  pip install -U pymobiledevice3 -i ' \
                'https://pypi.tuna.tsinghua.edu.cn/simple'
    return False, tail


def install_apple_support(log=None, timeout=2400):
    """Install Apple device support with winget. Return (ok, message).

    Run winget search first to confirm the package exists; do not guess package IDs.
    """
    ok, info = winget_state()
    if not ok:
        return False, ('%s\n\nYou can download and install it manually: %s'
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
        return False, ('The winget sources do not contain an Apple device support package.\n'
                       'Click “Download” next to this item, or visit:\n%s'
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
        return True, ('Installed: %s.\n'
                      'If your iPad is not detected after installation, restart your PC and try again.' % target)
    return False, _tail(out, 12)


def open_url(url):
    """Open a link in the system default browser. Return whether it succeeded."""
    try:
        if os.name == 'nt':
            os.startfile(url)  # noqa: S606 - This is called only after the user clicks the button
        else:
            import webbrowser
            webbrowser.open(url)
        return True
    except Exception:
        return False