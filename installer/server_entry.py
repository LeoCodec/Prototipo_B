from desktop.release_guard import release_guard
import sys
from desktop.managed_server import main
from desktop.lan_managed import main as lan_main

if __name__ == '__main__':
    with release_guard('IPPLIAPDesktopServerV1') as fresh:
        if not fresh:
            print('ERROR ServerAlreadyRunning', flush=True)
            raise SystemExit(1)
        if "--lan" in sys.argv:
            sys.argv.remove("--lan")
            raise SystemExit(lan_main())
        raise SystemExit(main())
