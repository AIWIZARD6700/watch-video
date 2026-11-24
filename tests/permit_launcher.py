"""Test only: run watch_video.main() with exactly 127.0.0.1 let through, over plain http and on any port (127.0.0.2
and every other local address stay refused). The tests start it as a subprocess to see a whole run succeed against a
local server, and use the two wrappers below in process. watch_video.py has no test switch: the wrappers replace two
of its functions here, in Python, and nothing on the command line or in the environment does.

Usage: <venv python> tests\\permit_launcher.py <args for watch_video.py>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import watch_video  # noqa: E402

PERMITTED = "127.0.0.1"
STAND_IN = "8.8.8.8"  # never connected to: only what the real check is shown, so its address and https rules pass
real_check_source_url = watch_video.check_source_url
real_check_connect = watch_video.Guard.check_connect


def check_source_url(url, *args, **kwargs):
    try:
        if watch_video.urlparse(url).hostname == PERMITTED:
            return url
    except ValueError:
        pass
    return real_check_source_url(url, *args, **kwargs)


def check_connect(guard, sock, address):
    """The real check, with 127.0.0.1 shown to it as a public https connection; the deadline, and the socket kept
    for the deadline's timer, stay the real code's."""
    if not (isinstance(address, tuple) and address[0] == PERMITTED):
        return real_check_connect(guard, sock, address)
    conn = watch_video._conn
    https = getattr(conn, "https", False)
    conn.https = True
    try:
        return real_check_connect(guard, sock, (STAND_IN, *address[1:]))
    finally:
        conn.https = https


if __name__ == "__main__":
    watch_video.check_source_url = check_source_url
    watch_video.Guard.check_connect = check_connect
    sys.exit(watch_video.main())
