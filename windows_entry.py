"""Production launcher: native Windows Python / STA COM; no WSL or PowerShell."""
import argparse
import platform
import runpy
import sys


def main(argv=None):
    p = argparse.ArgumentParser(description='Hole Table 4.3 — Windows launcher')
    p.add_argument('command', choices=('app', 'check', 'check-both', 'diagnose', 'test'))
    args = p.parse_args(argv)
    if sys.platform != 'win32':
        print('ERROR: start with native Windows Python (not WSL/Linux).')
        return 2
    if sys.version_info < (3, 10):
        print('ERROR: Python 3.10 or later is required.')
        return 2
    print(f'Windows | Python {platform.python_version()} | {platform.architecture()[0]}')
    try:
        import tkinter as tk
        # pywin32 initialises COM on import; require the main GUI thread to be STA.
        sys.coinit_flags = 2  # COINIT_APARTMENTTHREADED
        import pythoncom
        import win32com.client
        pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
    except ImportError as exc:
        print(f'ERROR: {exc}. Use Install.cmd with this Python; tkinter is part of the Windows Python installation.')
        return 2
    except Exception as exc:
        print(f'COM startup failed: {type(exc).__name__}: {exc}')
        return 2
    try:
        if args.command == 'app':
            from main import App
            root = tk.Tk()
            App(root)
            root.mainloop()
            return 0
        if args.command in ('check','check-both'):
            from check_kompas import check_live
            return check_live(all_open=args.command == 'check-both')
        if args.command == 'diagnose':
            runpy.run_module('diagnose', run_name='__main__')
            return 0
        import unittest
        suite = unittest.defaultTestLoader.discover('.', pattern='test*.py')
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() and not result.skipped else 1
    finally:
        # Release only the explicit initialization above.
        pythoncom.CoUninitialize()


if __name__ == '__main__':
    raise SystemExit(main())
