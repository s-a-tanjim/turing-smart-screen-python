# SPDX-License-Identifier: GPL-3.0-or-later
#
# Windows equivalent of the systemd service's "Restart=always" for turing-smart-screen-python.
#
# Keeps main.py running in the background:
# - starts it (without any console window) and restarts it whenever it stops on its own, for example when the screen
#   is unplugged: main.py gives up after ~10 s without its COM port, then this script starts it again until the
#   screen is back
# - stops for good when you choose "Exit" in the tray icon, and on Windows shutdown/logoff
# - "Configure" in the tray icon: waits while the configuration window is open; "Save and run" there is picked up,
#   and if you just close the window the monitor is started again
# - a main.py that is already running (e.g. started by "Save and run") is watched instead of starting a second one
#
# Started at logon by the scheduled task that install-autostart.ps1 creates.
# Its own short log is supervisor.log, next to the program's log.log.

import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[2]
MAIN = REPO / "main.py"
CONFIGURE = REPO / "configure.py"
PROGRAM_LOG = REPO / "log.log"
SUPERVISOR_LOG = REPO / "supervisor.log"
LOCK_FILE = REPO / "supervisor.lock"

POLL_DELAY = 2  # seconds between checks while main.py is not running
QUICK_RESTART_DELAY = 5  # seconds before restarting after main.py stopped by itself
SLOW_RESTART_DELAY = 15  # ... when it keeps stopping quickly (screen unplugged for a while)
SHORT_RUN = 60  # seconds: a run shorter than this counts as a quick failure

# Lines of log.log that tell why main.py stopped (only lines written while it was being watched are read)
# Only "Exit" in the tray icon and Windows logoff/shutdown stop the supervisor. Anything else is restarted, including a
# main.py started from a PowerShell window that is then closed or gets Ctrl+C: autostart must not depend on that window
STOP_LINES = ("Exit from tray icon",)
CONFIGURE_LINE = "Configure from tray icon"
# Window messages for logoff/shutdown: WM_QUERYENDSESSION, WM_ENDSESSION
WINDOW_EVENT_LINE = re.compile(r"Caught Windows window message event (\d+)")
STOP_WINDOW_EVENTS = {17, 22}

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(message: str):
    try:
        if SUPERVISOR_LOG.exists() and SUPERVISOR_LOG.stat().st_size > 1_000_000:
            SUPERVISOR_LOG.unlink()
        with open(SUPERVISOR_LOG, "a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")
    except OSError:
        pass


def lock_single_instance():
    # Keep the file open and locked while this script runs: a second supervisor fails to lock it and quits
    handle = open(LOCK_FILE, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    return handle


def find_process(script: Path):
    # A running python process of this repository's script (main.py or configure.py), or None
    for process in psutil.process_iter(["pid", "cmdline"]):
        try:
            if process.pid == os.getpid():
                continue
            for arg in (process.info["cmdline"] or [])[1:3]:
                if Path(arg).name.lower() == script.name and (Path(process.cwd()) / arg).resolve() == script:
                    return process
        except (psutil.Error, OSError, ValueError):
            continue
    return None


def log_size() -> int:
    try:
        return PROGRAM_LOG.stat().st_size
    except OSError:
        return 0


def read_log_from(offset: int) -> str:
    try:
        with open(PROGRAM_LOG, "rb") as file:
            if file.seek(0, os.SEEK_END) < offset:
                offset = 0  # log was emptied meanwhile
            file.seek(offset)
            return file.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def stop_reason(log_text: str) -> str:
    # "stop", "configure" or "restart", from the last line of the run that tells why it ended
    reason = "restart"
    for line in log_text.splitlines():
        if any(text in line for text in STOP_LINES):
            reason = "stop"
        elif CONFIGURE_LINE in line:
            reason = "configure"
        else:
            event = WINDOW_EVENT_LINE.search(line)
            if event and int(event.group(1)) in STOP_WINDOW_EVENTS:
                reason = "stop"
    return reason


def start_main():
    log("Starting main.py")
    # Output goes nowhere: everything is already in log.log. Without a console, pythonw has no stdout at all
    subprocess.Popen([sys.executable, str(MAIN)], cwd=REPO, creationflags=NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_for_process(script: Path, timeout: float):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        process = find_process(script)
        if process:
            return process
        time.sleep(0.5)
    return None


def main():
    lock = lock_single_instance()
    if lock is None:
        return  # another supervisor is already running
    log(f"Supervisor started for {REPO}")

    quick_failures = 0
    while True:
        process = find_process(MAIN)
        if process is None:
            start_main()
            process = wait_for_process(MAIN, 30)
            if process is None:
                log("main.py did not start")
                time.sleep(SLOW_RESTART_DELAY)
                continue
        else:
            log(f"Watching main.py (pid {process.pid})")

        offset, started = log_size(), time.monotonic()
        try:
            process.wait()
        except psutil.Error:
            pass
        ran_for = time.monotonic() - started
        time.sleep(1)  # let the last log lines be written
        reason = stop_reason(read_log_from(offset))
        log(f"main.py stopped after {ran_for:.0f} s ({reason})")

        if reason == "stop":
            log("Stopped on request: supervisor exits. Start it again from Task Scheduler or by logging on again")
            return

        if reason == "configure":
            # Wait while the configuration window is open; "Save and run" starts a main.py that is then watched
            while find_process(CONFIGURE) and not find_process(MAIN):
                time.sleep(POLL_DELAY)
            quick_failures = 0
            continue

        quick_failures = quick_failures + 1 if ran_for < SHORT_RUN else 0
        time.sleep(QUICK_RESTART_DELAY if quick_failures <= 2 else SLOW_RESTART_DELAY)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"Supervisor crashed: {e!r}")
        raise