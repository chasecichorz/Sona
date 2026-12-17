#!/usr/bin/env python3
"""Tests for sona-tools/sona-headless-display (headless Intel and AMD displays)."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
SCRIPT = REPO / "sona-tools" / "sona-headless-display"


def make_connector(drm: Path, card: str, name: str, status: str, driver: str | None = None):
    cdir = drm / f"{card}-{name}"
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "status").write_text(status + "\n", encoding="utf-8")
    if driver:
        drv_target = drm.parent / "drivers" / driver
        drv_target.mkdir(parents=True, exist_ok=True)
        card_dev = drm / card / "device"
        card_dev.mkdir(parents=True, exist_ok=True)
        link = card_dev / "driver"
        if not link.exists():
            link.symlink_to(drv_target)
    return cdir / "status"


def run_script(drm: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["SONA_DRM_DIR"] = str(drm)
    return subprocess.run([sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True, check=False)


def main():
    failures = 0

    def check(cond, msg):
        nonlocal failures
        if cond:
            print(f"ok   {msg}")
        else:
            print(f"FAIL {msg}")
            failures += 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Real monitor plugged in: must leave everything untouched.
        drm1 = root / "real" / "drm"
        s_hdmi = make_connector(drm1, "card1", "HDMI-A-1", "connected", "i915")
        s_vga = make_connector(drm1, "card1", "VGA-1", "disconnected", "i915")
        r = run_script(drm1)
        check(r.returncode == 0 and s_hdmi.read_text().strip() == "connected"
              and s_vga.read_text().strip() == "disconnected",
              "real monitor connected: leaves all connectors untouched")

        # 2. Headless Intel (i915): prefers HDMI-A-1 over VGA-1.
        drm2 = root / "intel" / "drm"
        s_vga = make_connector(drm2, "card1", "VGA-1", "disconnected", "i915")
        s_hdmi = make_connector(drm2, "card1", "HDMI-A-1", "disconnected", "i915")
        s_wb = make_connector(drm2, "card1", "Writeback-1", "disconnected", "i915")
        r = run_script(drm2)
        check(r.returncode == 0 and s_hdmi.read_text().strip() == "on"
              and s_vga.read_text().strip() == "disconnected"
              and s_wb.read_text().strip() == "disconnected",
              "headless Intel (i915): forces HDMI-A-1 on, leaves VGA-1 and Writeback-1 alone")

        # 3. Headless AMD (amdgpu): prefers DP-1 when only DP and Writeback exist.
        drm3 = root / "amd" / "drm"
        s_wb = make_connector(drm3, "card0", "Writeback-1", "disconnected", "amdgpu")
        s_dp = make_connector(drm3, "card0", "DP-1", "disconnected", "amdgpu")
        s_dp2 = make_connector(drm3, "card0", "DP-2", "disconnected", "amdgpu")
        r = run_script(drm3)
        check(r.returncode == 0 and s_dp.read_text().strip() == "on"
              and s_dp2.read_text().strip() == "disconnected"
              and s_wb.read_text().strip() == "disconnected",
              "headless AMD (amdgpu): forces DP-1 on, skips Writeback-1")

        # 4. NVIDIA proprietary card skipped (handled by AllowEmptyInitialConfiguration).
        drm4 = root / "nvidia" / "drm"
        s_nv = make_connector(drm4, "card0", "HDMI-A-1", "disconnected", "nvidia")
        r = run_script(drm4)
        check(r.returncode == 0 and s_nv.read_text().strip() == "disconnected",
              "NVIDIA proprietary connector skipped cleanly")

        # 5. Missing DRM directory does not fail.
        r = run_script(root / "nonexistent")
        check(r.returncode == 0, "missing /sys/class/drm exits 0")

    if failures:
        sys.exit(1)
    print("All headless display checks passed.")


if __name__ == "__main__":
    main()
