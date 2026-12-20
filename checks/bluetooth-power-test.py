#!/usr/bin/env python3
"""checks/bluetooth-power-test.py: Sona Manager turning Bluetooth on and off
(bt_set_power in sona-tools/sona), with stand-ins for bluetoothctl, rfkill
and the adapter, so no real Bluetooth is touched.

Someone heard only "it took too long" when turning Bluetooth on (December 19,
2026): bluetoothctl had hung, while the cause was a blocked radio or an
adapter still waking up. These cases must each end in a plain answer:
  - bluetoothctl hangs, but the adapter turns on: success
  - airplane mode (a soft block): lifted, then on
  - a hard block (a key or switch): said, nothing run
  - bluez answers Blocked: said
  - the adapter never turns on: says so, with its PowerState
  - turning off works the same way

    python3 checks/bluetooth-power-test.py [SONA]   (part of the programs check)
"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
os.environ["HOME"] = tempfile.mkdtemp(prefix="bt-power-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.argv = ["sona"]
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("sona", os.path.join(TOP, "sona-tools", "sona"))
sona = importlib.util.module_from_spec(importlib.util.spec_from_loader("sona", loader))
loader.exec_module(sona)

failures = passes = 0


def check(ok, what):
    global failures, passes
    if ok:
        passes += 1
    else:
        failures += 1
    print(("ok   " if ok else "FAIL ") + what, flush=True)


class World:
    """A pretend adapter. powered_after: how many looks at the adapter after
    a power command before it reports the new state (None: never)."""
    def __init__(self, powered=False, soft=False, hard=False, hang=False,
                 powered_after=0, answer="", state=None):
        self.powered, self.soft, self.hard, self.hang = powered, soft, hard, hang
        self.powered_after, self.answer, self.state = powered_after, answer, state
        self.calls, self.pending, self.countdown = [], None, 0

    def adapter(self):
        if self.pending is not None and self.powered_after is not None:
            if self.countdown <= 0:
                self.powered, self.pending = self.pending, None
            self.countdown -= 1
        info = {"Powered": "yes" if self.powered else "no"}
        if self.state:
            info["PowerState"] = self.state
        return info

    def bt(self, *args, timeout=20):
        self.calls.append(("bluetoothctl",) + args)
        if args[0] == "power":
            if not self.soft and not self.hard:
                self.pending, self.countdown = args[1] == "on", self.powered_after or 0
            if self.hang:
                raise subprocess.TimeoutExpired("bluetoothctl", timeout)
        return subprocess.CompletedProcess(args, 0, self.answer, "")

    def run(self, cmd, **kw):
        self.calls.append(tuple(cmd))
        if cmd[:3] == ["rfkill", "unblock", "bluetooth"]:
            self.soft = False
        return subprocess.CompletedProcess(cmd, 0, "", "")


real_run = subprocess.run


def attempt(world, on=True, wait=3):
    sona.bt_adapter = world.adapter
    sona.bt = world.bt
    sona.bt_rfkill = lambda: (world.soft, world.hard)
    subprocess.run = world.run
    import time
    real_sleep = time.sleep
    time.sleep = lambda s: None
    try:
        sona.bt_set_power(on, wait=wait)
        return None
    except RuntimeError as e:
        return str(e)
    finally:
        subprocess.run = real_run
        time.sleep = real_sleep


w = World(hang=True, powered_after=2)
err = attempt(w, wait=60)
check(err is None, f"bluetoothctl hangs but the adapter turns on: success ({err})")

w = World(soft=True)
err = attempt(w, wait=60)
check(err is None and ("rfkill", "unblock", "bluetooth") in w.calls,
      f"airplane mode lifted, then on ({err})")

w = World(hard=True)
err = attempt(w)
check(err and "key or switch" in err and not w.calls,
      f"hard block said, nothing run: {err}")

w = World(answer="Failed to set power on: org.bluez.Error.Blocked")
w.soft = False
orig = w.bt


def blocked_bt(*a, **k):
    r = orig(*a, **k)
    w.pending = None
    return r


w.bt = blocked_bt
err = attempt(w)
check(err and "airplane mode" in err, f"bluez says Blocked: {err}")

w = World(powered_after=None, state="off-enabling")
err = attempt(w, wait=0)
check(err and "didn't turn on" in err and "off-enabling" in err,
      f"never turns on, says its state: {err}")
check(sum(c[:2] == ("bluetoothctl", "power") for c in w.calls) <= 2,
      "tries the power command at most twice")

w = World(powered=True)
err = attempt(w)
check(err is None and not w.calls, "already on: nothing to do")

w = World(powered=True, hang=True, powered_after=1)
err = attempt(w, on=False, wait=60)
check(err is None, f"turning off works too ({err})")

print(f"all {passes} passed" if not failures else f"{passes} passed, {failures} failed")
sys.exit(1 if failures else 0)
