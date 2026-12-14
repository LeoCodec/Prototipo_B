from desktop.release_guard import release_guard
from desktop.managed_server import main

if __name__ == '__main__':
    with release_guard('IPPLIAPDesktopServerV1') as fresh:
        if not fresh:
            print('ERROR ServerAlreadyRunning', flush=True)
            raise SystemExit(1)
        raise SystemExit(main())
