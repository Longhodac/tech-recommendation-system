"""Set up and run the feed in one step. Run: python start.py (add --no-browser to skip opening it)

Your history and any downloaded packages go in ~/.did-you-know, so updating the app never erases them.
"""
import importlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.setdefault("FEED_DATA", str(Path.home() / ".did-you-know")))
URL = f"http://127.0.0.1:{os.environ.get('FEED_PORT', 8330)}"


def install_packages():
    """Use numpy if this Python has it. Otherwise download a copy just for this app."""
    # Compiled packages only work with the Python version they were downloaded for.
    folder = HOME / "packages-{}.{}".format(*sys.version_info)
    sys.path.append(str(folder))
    try:
        import numpy  # noqa: F401
        return
    except ImportError:
        print("Downloading numpy (first run only)...", flush=True)
    done = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                           "--upgrade", "--target", str(folder), "-r", str(HERE / "requirements.txt")])
    if done.returncode:
        sys.exit("Couldn't download numpy. Check your internet connection and that pip works: python -m pip --version")
    importlib.invalidate_caches()


def check_claude():
    """Claude writes new cards. Without it the starter cards still work, so only warn."""
    program = shutil.which("claude")
    if not program:
        return "Claude Code isn't on your PATH, so you'll only see the starter cards."
    # Check your own login, as writer.py does, not one inherited from a running Claude session.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC_"))}
    try:
        found = subprocess.run([program, "auth", "status"], capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
        if json.loads(found.stdout)["loggedIn"]:
            return None
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return "Couldn't check your Claude login. If new cards don't arrive, run: claude auth login"
    return "Claude isn't signed in, so you'll only see the starter cards. Run: claude auth login"


def running():
    """True if the feed answers, False if nothing does. Stops if another program has the port."""
    try:
        with urllib.request.urlopen(URL + "/brain", timeout=5) as reply:
            if "learned_from" in json.load(reply):
                return True
    except urllib.error.HTTPError:
        pass
    except OSError:
        return False
    except ValueError:
        pass
    sys.exit(f"Another program is using {URL}. Set FEED_PORT to a free port, such as 8331, and try again.")


def ready():
    print(f"Ready: {URL}", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(URL)


def announce():
    for _ in range(60):
        if running():
            return ready()
        time.sleep(0.5)


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        sys.exit("This needs Python 3.9 or newer: https://www.python.org/downloads/")
    if running():
        print("The feed is already running.")
        ready()
        sys.exit()
    install_packages()
    warning = check_claude()
    if warning:
        print(warning, flush=True)
    threading.Thread(target=announce, daemon=True).start()
    try:
        runpy.run_path(str(HERE / "server.py"), run_name="__main__")
    except KeyboardInterrupt:
        print("Feed stopped.")
