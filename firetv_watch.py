#!/usr/bin/env python3
"""Poll Fire TV 192.168.0.169:5555, adb connect when ADB debugging turns on."""
import socket
import subprocess
import time
from pathlib import Path

HOST = "192.168.0.169"
PORT = 5555
STATUS = Path("/data/user/0/ai.antigem/files/home/Keystone_Health/firetv_adb_status.txt")
DEADLINE_SECONDS = 20 * 60


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        with STATUS.open("a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def port_open() -> bool:
    s = socket.socket()
    s.settimeout(1.5)
    try:
        return s.connect_ex((HOST, PORT)) == 0
    finally:
        s.close()


def run(cmd, timeout=20):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception as e:
        log(f"run {cmd} failed: {e}")
        return None


STATUS.write_text(f"watcher started {time.strftime('%Y-%m-%d %H:%M:%S')} polling {HOST}:{PORT}\n")
log(f"polling {HOST}:{PORT} for up to {DEADLINE_SECONDS // 60} minutes...")

start = time.time()
found = False
while time.time() - start < DEADLINE_SECONDS:
    if port_open():
        log("port 5555 is OPEN - connecting with adb")
        found = True
        break
    time.sleep(3)

if not found:
    log("timed out: port 5555 never opened (ADB debugging still off?)")
    raise SystemExit(2)

out = run(["adb", "connect", f"{HOST}:{PORT}"])
if out:
    log(f"adb connect stdout: {out.stdout.strip()} stderr: {out.stderr.strip()}")

# Wait for the user to tap Allow on the TV authorization dialog.
for _ in range(60):
    out = run(["adb", "devices", "-l"])
    text = (out.stdout + out.stderr) if out else ""
    log(f"adb devices: {text.strip()!r}")
    if f"{HOST}:{PORT}" in text and "\tdevice" in text:
        log("AUTHORIZED - connection established")
        break
    if "unauthorized" in text:
        log("waiting for Allow tap on TV...")
    time.sleep(3)
else:
    log("timed out waiting for authorization on TV")

out = run(["adb", "devices", "-l"])
if out:
    log(f"final devices: {out.stdout.strip()}")
    print(out.stdout, flush=True)

for prop in ("ro.product.manufacturer", "ro.product.model", "ro.build.version.release", "ro.build.id"):
    out = run(["adb", "-s", f"{HOST}:{PORT}", "shell", "getprop", prop])
    if out:
        log(f"getprop {prop} = {out.stdout.strip()!r} {out.stderr.strip()!r}")
        print(f"{prop}={out.stdout.strip()}", flush=True)

log("watcher done")
