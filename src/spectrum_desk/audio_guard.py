"""Restore session audio routing if Spectrum Desk exits unexpectedly."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def pactl(*arguments, check=True):
    return subprocess.run(
        ["pactl", *map(str, arguments)],
        capture_output=True,
        text=True,
        timeout=4,
        check=check,
    ).stdout.strip()


def restore(bus, module, original, target, process_id):
    try:
        sinks = json.loads(pactl("-f", "json", "list", "sinks"))
        owned = next(
            (
                item
                for item in sinks
                if item["name"] == bus and str(item.get("owner_module")) == str(module)
            ),
            None,
        )
        names = {item["name"] for item in sinks if item["name"] != bus}
        current_default = pactl("get-default-sink")
        fallback = (
            current_default
            if current_default in names
            else original
            if original in names
            else target
            if target in names
            else next(iter(names), None)
        )
        if fallback:
            if pactl("get-default-sink") == bus:
                pactl("set-default-sink", fallback)
            if owned:
                for item in json.loads(pactl("-f", "json", "list", "sink-inputs")):
                    if item["sink"] == owned["index"]:
                        pactl("move-sink-input", item["index"], fallback, check=False)
        if process_id:
            try:
                arguments = Path(f"/proc/{process_id}/cmdline").read_bytes()
                if bus.encode() in arguments and b"ffmpeg" in arguments:
                    os.kill(int(process_id), signal.SIGTERM)
            except (OSError, ValueError):
                pass
        if owned:
            pactl("unload-module", module, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError):
        return False


if __name__ == "__main__":
    parent, dsp, marker, bus, module, original, target = sys.argv[1:]
    while Path(marker).exists():
        if not alive(parent) or not alive(dsp):
            restore(bus, module, original, target, dsp)
            break
        time.sleep(0.25)
