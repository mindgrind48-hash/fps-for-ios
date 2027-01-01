#!/usr/bin/env python3
"""hud.py — iPad Metal HUD 命令行工具

图形界面版见 hud_gui.pyw（双击即可运行，无需命令行）。

用法
  python hud.py list
  python hud.py run com.mojang.minecraftpe
  python hud.py run com.mojang.minecraftpe --scale 0.35
  python hud.py run com.mojang.minecraftpe --no-hud      # 对照组
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hud_core as core


def cmd_list(args):
    dev = core.probe_device()
    if dev is None:
        print('[!] 没有检测到设备。插好数据线、解锁 iPad，'
              '并在弹窗点“信任此电脑”。')
        return 1
    print('[*] %s | %s | iPadOS %s | %s'
          % (dev['name'], dev['model'], dev['os'], dev['connection']))
    try:
        apps = core.fetch_apps()
    except core.HudError as exc:
        print('[!] %s' % exc)
        return 1
    for a in apps:
        print('%-46s %-24s %s'
              % (a['bid'], a['name'], '疑似游戏' if a['game'] else ''))
    print('--- 共 %d 个应用 ---' % len(apps))
    return 0


def cmd_run(args):
    dev = core.probe_device()
    if dev is None:
        print('[!] 没有检测到设备。插好数据线、解锁 iPad，'
              '并在弹窗点“信任此电脑”。')
        return 1
    print('[*] %s | iPadOS %s' % (dev['name'], dev['os']))
    try:
        ok, msg = core.launch(
            args.bundle, inject=not args.no_hud, scale=args.scale,
            align=args.align, kill_first=not args.no_kill,
            log=lambda m: print('    %s' % m))
    except core.HudError as exc:
        print('[!] %s' % exc)
        return 1

    if not ok:
        print('[!] %s' % msg)
        return 1

    if args.shot:
        print('[*] 等待 %.0f 秒后截图…' % args.shot_delay)
        time.sleep(args.shot_delay)
        import subprocess
        subprocess.run(
            [core.PY, '-m', 'pymobiledevice3', 'developer', 'dvt',
             'screenshot', '--userspace', args.shot])
        if os.path.exists(args.shot):
            print('[*] 已保存 %s (%d 字节)'
                  % (args.shot, os.path.getsize(args.shot)))
        else:
            print('[!] 截图失败')
    return 0


def main():
    ap = argparse.ArgumentParser(
        description='在 Windows 上给 App Store 应用开启 Metal Performance HUD'
                    '（实时帧率）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='示例:\n'
               '  python hud.py list\n'
               '  python hud.py run com.mojang.minecraftpe\n'
               '  python hud.py run com.mojang.minecraftpe --scale 0.35\n')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('list', help='列出设备上的应用及 bundle id')
    p.set_defaults(func=cmd_list)

    p = sub.add_parser('run', help='带 HUD 启动一个应用')
    p.add_argument('bundle', help='应用的 bundle id')
    p.add_argument('--no-hud', action='store_true', help='不注入（对照组）')
    p.add_argument('--scale', default=None, help='HUD 缩放，如 0.35')
    p.add_argument('--align', default=None, help='HUD 对齐，如 top-right')
    p.add_argument('--no-kill', action='store_true', help='不先结束旧实例')
    p.add_argument('--shot', metavar='PNG', help='启动后截图存证')
    p.add_argument('--shot-delay', type=float, default=15.0,
                   help='截图前等待秒数，默认 15')
    p.set_defaults(func=cmd_run)

    args = ap.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())