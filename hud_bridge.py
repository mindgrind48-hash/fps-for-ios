#!/usr/bin/env python3
"""hud_bridge.py — JSON-lines bridge between the WPF frontend and hud_core.py.

Each output line is a JSON object:{"type":"log","text":...} / {"type":"result",...}
The WPF app calls this script as a subprocess:
    python hud_bridge.py refresh [--preview]
    python hud_bridge.py launch "<json>"
    python hud_bridge.py check
    python hud_bridge.py installall
    python hud_bridge.py installfix <spec>
    python hud_bridge.py openurl <apple|python|injector>
"""

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import hud_core as core
from demo_data import DEMO_APPS, DEMO_DEVICE


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def log(msg):
    emit({"type": "log", "text": str(msg)})


def result(**kwargs):
    emit({"type": "result", **kwargs})


def cmd_refresh(args):
    if "--preview" in args:
        n_game = sum(1 for a in DEMO_APPS if a.get("game"))
        log("Preview: loaded %d sample apps (%d potential games)." % (len(DEMO_APPS), n_game))
        log("Sample data is for display only and does not represent a real device.")
        result(
            ok=True, preview=True, device=dict(DEMO_DEVICE),
            apps=[dict(a) for a in DEMO_APPS], apps_error=None, error=None,
        )
        return 0

    state = {"logged": False}

    def say(msg):
        state["logged"] = True
        log(msg)

    error = None
    dev = None
    try:
        dev = core.probe_device()
    except core.HudError as exc:
        say("[Error] %s" % exc)
    except Exception as exc:
        error = "Device detection failed: %r" % (exc,)
        say("[Error] %s" % error)

    if dev is None:
        if not state["logged"]:
            say("No device detected. Connect your iPad, unlock it, and trust this computer.")
        result(ok=True, preview=False, device=None, apps=[],
               apps_error=None, error=error)
        return 0

    apps = []
    apps_error = None
    try:
        apps = core.fetch_apps()
        if apps:
            n_game = sum(1 for a in apps if a.get("game"))
            say("Loaded %d apps (%d potential games). Double-click a row to launch an app."
                % (len(apps), n_game))
        else:
            say("Device connected, but no installed apps were returned.")
    except core.HudError as exc:
        apps_error = str(exc)
        say("[Error] %s" % apps_error)
        say("    If components are missing, open “Environment” to check and fix your setup.")
    except Exception as exc:
        apps_error = "Could not read the app list: %r" % (exc,)
        say("[Error] %s" % apps_error)

    result(ok=True, preview=False, device=dev, apps=apps,
           apps_error=apps_error, error=error)
    return 0


def cmd_launch(args):
    payload = json.loads(args[0]) if args else {}
    bundle_id = str(payload.get("bundle_id") or "")
    inject = bool(payload.get("inject", True))
    scale = payload.get("scale") or None
    kill_first = bool(payload.get("kill_first", True))
    log("─" * 40)
    log("Launching %s" % bundle_id)
    try:
        ok, msg = core.launch(
            bundle_id, inject=inject, scale=scale, kill_first=kill_first,
            log=log)
    except core.HudError as exc:
        ok, msg = False, str(exc)
    except Exception as exc:
        log(traceback.format_exc())
        ok, msg = False, "Unexpected error: %r" % (exc,)
    if ok:
        log("[Success] %s" % msg)
        if inject:
            log("    Check the upper-right corner of your iPad screen for the FPS HUD.")
    else:
        log("[Failed] %s" % str(msg).replace("\n", " "))
    result(ok=bool(ok), message=str(msg), inject=inject)
    return 0


def cmd_check(_args):
    try:
        items = core.check_environment()
    except Exception as exc:
        log("[Error] Environment check failed: %r" % (exc,))
        result(ok=False, items=[], error=repr(exc))
        return 0
    for it in items:
        mark = "✓" if it.get("ok") is True else ("✗" if it.get("ok") is False else "·")
        log("  %s %s — %s" % (mark, it.get("label", ""), it.get("detail", "")))
    result(ok=True, items=items, error=None)
    return 0


def _run_tasks(tasks):
    results = []
    for name, fn in tasks:
        log("")
        log(">>> %s" % name)
        try:
            ok, msg = fn()
        except Exception as exc:
            log(traceback.format_exc())
            ok, msg = False, "Unexpected error: %r" % (exc,)
        results.append((name, bool(ok)))
        for line in str(msg).splitlines():
            log("    " + line)
        log("<<< %s: %s" % (name, "Success" if ok else "Failed"))
    bad = [n for n, ok in results if not ok]
    log("")
    if bad:
        log("%d task(s) failed: %s" % (len(bad), ", ".join(bad)))
    else:
        log("All installation tasks completed. Checking the environment again…")
    return results


def cmd_installall(_args):
    log("Checking first. Only missing components will be installed…")
    try:
        items = core.check_environment()
    except Exception as exc:
        log("[Error] Environment check failed: %r" % (exc,))
        result(ok=False, error=repr(exc), installed=[], failed=[])
        return 0
    need = {it["key"]: it for it in items if it.get("ok") is not True}
    tasks = []
    if "pip" in need:
        tasks.append(("pip", lambda: (
            False,
            "pip is missing. Reinstall Python and select pip, or run:\n"
            "  %s -m ensurepip --upgrade" % core.PY)))
    if core.REQUIRED_PACKAGE in need:
        tasks.append((
            "%s (install with pip)" % core.REQUIRED_PACKAGE,
            lambda: core.pip_install(core.REQUIRED_PACKAGE, log=log)))
    if "apple_driver" in need:
        tasks.append((
            "Apple Mobile Device Support (install with winget)",
            lambda: core.install_apple_support(log=log)))
    if not tasks:
        log("No missing components. Nothing to install.")
        log("If your iPad still will not connect, check the cable, unlock the screen, and tap “Trust This Computer”.")
        result(ok=True, installed=[], failed=[])
        return 0
    log("%d component(s) need to be installed." % len(tasks))
    results = _run_tasks(tasks)
    result(ok=True,
           installed=[n for n, ok in results if ok],
           failed=[n for n, ok in results if not ok])
    return 0


def cmd_installfix(args):
    spec = args[0] if args else ""
    if spec == "pip":
        log("pip is normally installed with Python.")
        log("If it is missing, reinstall Python and select pip, or run:")
        log("  %s -m ensurepip --upgrade" % core.PY)
        results = []
    elif spec == "apple":
        results = _run_tasks([(
            "Apple Mobile Device Support (install with winget)",
            lambda: core.install_apple_support(log=log))])
    else:
        results = _run_tasks([(
            "%s (install with pip)" % spec,
            lambda: core.pip_install(spec, log=log))])
    result(ok=True,
           installed=[n for n, ok in results if ok],
           failed=[n for n, ok in results if not ok])
    return 0


def cmd_openurl(args):
    kind = args[0] if args else ""
    urls = {
        "apple": core.APPLE_DOWNLOAD_URL,
        "python": core.PYTHON_DOWNLOAD_URL,
        "injector": "https://github.com/wurezhwe/iOS-MetalHUD-Injector",
    }
    url = urls.get(kind)
    if not url:
        result(ok=False, error="unknown link")
        return 0
    try:
        core.open_url(url)
        result(ok=True)
    except Exception as exc:
        result(ok=False, error=repr(exc))
    return 0


COMMANDS = {
    "refresh": cmd_refresh,
    "launch": cmd_launch,
    "check": cmd_check,
    "installall": cmd_installall,
    "installfix": cmd_installfix,
    "openurl": cmd_openurl,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        result(ok=False, error="unknown command")
        return 2
    cmd = sys.argv[1]
    args = sys.argv[2:]
    try:
        return COMMANDS[cmd](args)
    except Exception as exc:
        log(traceback.format_exc())
        result(ok=False, error=repr(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
