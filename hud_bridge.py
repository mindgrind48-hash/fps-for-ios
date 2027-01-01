#!/usr/bin/env python3
"""hud_bridge.py — WPF 前端与 hud_core.py 之间的 JSON-lines 桥。

每条输出一行 JSON：{"type":"log","text":...} / {"type":"result",...}
WPF 通过子进程调用：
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
        log("界面预览：已载入 %d 个示例应用（%d 个疑似游戏）。" % (len(DEMO_APPS), n_game))
        log("示例数据仅用于界面展示，不代表真实设备。")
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
        say("[错误] %s" % exc)
    except Exception as exc:
        error = "检测设备失败：%r" % (exc,)
        say("[错误] %s" % error)

    if dev is None:
        if not state["logged"]:
            say("未检测到设备：请连接 iPad、解锁并信任此电脑。")
        result(ok=True, preview=False, device=None, apps=[],
               apps_error=None, error=error)
        return 0

    apps = []
    apps_error = None
    try:
        apps = core.fetch_apps()
        if apps:
            n_game = sum(1 for a in apps if a.get("game"))
            say("已读取 %d 个应用（其中 %d 个疑似游戏）。双击一行即可启动。"
                % (len(apps), n_game))
        else:
            say("已连接设备，但没有读取到已安装的应用。")
    except core.HudError as exc:
        apps_error = str(exc)
        say("[错误] %s" % apps_error)
        say("    如果提示缺少组件，打开「运行环境」检查处理。")
    except Exception as exc:
        apps_error = "读取应用列表失败：%r" % (exc,)
        say("[错误] %s" % apps_error)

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
    log("启动 %s" % bundle_id)
    try:
        ok, msg = core.launch(
            bundle_id, inject=inject, scale=scale, kill_first=kill_first,
            log=log)
    except core.HudError as exc:
        ok, msg = False, str(exc)
    except Exception as exc:
        log(traceback.format_exc())
        ok, msg = False, "未预期的错误：%r" % (exc,)
    if ok:
        log("[成功] %s" % msg)
        if inject:
            log("    现在看 iPad 屏幕右上角，应出现 FPS 面板。")
    else:
        log("[失败] %s" % str(msg).replace("\n", " "))
    result(ok=bool(ok), message=str(msg), inject=inject)
    return 0


def cmd_check(_args):
    try:
        items = core.check_environment()
    except Exception as exc:
        log("[错误] 检查失败：%r" % (exc,))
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
            ok, msg = False, "未预期的错误：%r" % (exc,)
        results.append((name, bool(ok)))
        for line in str(msg).splitlines():
            log("    " + line)
        log("<<< %s：%s" % (name, "成功" if ok else "失败"))
    bad = [n for n, ok in results if not ok]
    log("")
    if bad:
        log("有 %d 项没成功：%s" % (len(bad), "、".join(bad)))
    else:
        log("全部安装完成，重新检查一遍…")
    return results


def cmd_installall(_args):
    log("先检查一遍，只装缺的部分…")
    try:
        items = core.check_environment()
    except Exception as exc:
        log("[错误] 检查失败：%r" % (exc,))
        result(ok=False, error=repr(exc), installed=[], failed=[])
        return 0
    need = {it["key"]: it for it in items if it.get("ok") is not True}
    tasks = []
    if "pip" in need:
        tasks.append(("pip", lambda: (
            False,
            "pip 缺失。请重装 Python 并勾选 pip，或运行：\n"
            "  %s -m ensurepip --upgrade" % core.PY)))
    if core.REQUIRED_PACKAGE in need:
        tasks.append((
            "%s（pip 安装）" % core.REQUIRED_PACKAGE,
            lambda: core.pip_install(core.REQUIRED_PACKAGE, log=log)))
    if "apple_driver" in need:
        tasks.append((
            "Apple 移动设备支持（winget 安装）",
            lambda: core.install_apple_support(log=log)))
    if not tasks:
        log("没有缺失项，无需安装。")
        log("如果 iPad 仍连不上，检查数据线、解锁屏幕、点“信任此电脑”。")
        result(ok=True, installed=[], failed=[])
        return 0
    log("需要安装 %d 项。" % len(tasks))
    results = _run_tasks(tasks)
    result(ok=True,
           installed=[n for n, ok in results if ok],
           failed=[n for n, ok in results if not ok])
    return 0


def cmd_installfix(args):
    spec = args[0] if args else ""
    if spec == "pip":
        log("pip 通常随 Python 一起安装。")
        log("如果它真的缺失，请重装 Python 并勾选 pip，或者运行：")
        log("  %s -m ensurepip --upgrade" % core.PY)
        results = []
    elif spec == "apple":
        results = _run_tasks([(
            "Apple 移动设备支持（winget 安装）",
            lambda: core.install_apple_support(log=log))])
    else:
        results = _run_tasks([(
            "%s（pip 安装）" % spec,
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
