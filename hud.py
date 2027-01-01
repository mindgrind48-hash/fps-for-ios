#!/usr/bin/env python3
"""hud.py — iPad Metal HUD command-line tool

For the graphical interface, use the desktop launcher. Double-click its Windows startup script; no command line is needed.

Usage
  python hud.py list
  python hud.py run com.mojang.minecraftpe
  python hud.py run com.mojang.minecraftpe --scale 0.35
  python hud.py run com.mojang.minecraftpe --no-hud      # comparison run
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
        print('[!] No device detected. Connect the USB cable and unlock your iPad, '
              'and tap “Trust This Computer” when prompted.')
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
              % (a['bid'], a['name'], 'Potential game' if a['game'] else ''))
    print('--- %d app(s) total ---' % len(apps))
    return 0


def cmd_run(args):
    dev = core.probe_device()
    if dev is None:
        print('[!] No device detected. Connect the USB cable and unlock your iPad, '
              'and tap “Trust This Computer” when prompted.')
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
        print('[*] Taking a screenshot in %.0f seconds…' % args.shot_delay)
        time.sleep(args.shot_delay)
        import subprocess
        subprocess.run(
            [core.PY, '-m', 'pymobiledevice3', 'developer', 'dvt',
             'screenshot', '--userspace', args.shot])
        if os.path.exists(args.shot):
            print('[*] Saved %s (%d bytes)'
                  % (args.shot, os.path.getsize(args.shot)))
        else:
            print('[!] Screenshot failed')
    return 0


def main():
    ap = argparse.ArgumentParser(
        description='Enable Apple's Metal Performance HUD for App Store apps on Windows'
                    '(live frame rate)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Examples:\n'
               '  python hud.py list\n'
               '  python hud.py run com.mojang.minecraftpe\n'
               '  python hud.py run com.mojang.minecraftpe --scale 0.35\n')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('list', help='List apps on the connected device and their bundle IDs')
    p.set_defaults(func=cmd_list)

    p = sub.add_parser('run', help='Launch an app with the Metal HUD')
    p.add_argument('bundle', help='The app's bundle ID')
    p.add_argument('--no-hud', action='store_true', help='Launch without the HUD (comparison run)')
    p.add_argument('--scale', default=None, help='HUD scale, e.g. 0.35')
    p.add_argument('--align', default=None, help='HUD alignment, e.g. top-right')
    p.add_argument('--no-kill', action='store_true', help='Do not close an existing app first')
    p.add_argument('--shot', metavar='PNG', help='Save a screenshot after launch')
    p.add_argument('--shot-delay', type=float, default=15.0,
                   help='Seconds to wait before taking the screenshot (default: 15)')
    p.set_defaults(func=cmd_run)

    args = ap.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())