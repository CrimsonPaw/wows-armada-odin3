#!/usr/bin/env python3
"""Measure trigger ranges of the virtual Steam Deck controller (hidraw report 0x09).

Why: if a Steam Input layout binds a trigger with the "Full Press" (click)
activator, the trigger value has to reach the click threshold (Steam /
InputPlumber use > 0.8).  If the physical trigger tops out below that (a
mis-scaled raw range, e.g. Odin 3's right trigger at 68%), the binding
never fires - no matter which layout you choose.

The report layout (64 bytes, report id 0x01, type 0x09) is the one produced
by InputPlumber's steam_deck target and by real Steam Deck / Steam
Controller hardware:  l_trigg = u16 LE @44, r_trigg = u16 LE @46,
full scale 32767; button bits start at byte 8 (msb0: a b x y l1 r1 l2 r2).

Usage:
    sudo python3 check_deck_triggers.py            # auto-detect hidraw, 20 s
    python3 check_deck_triggers.py --device /dev/hidraw0 --seconds 15
Press each trigger fully while it runs; the script prints the peak
percentage and whether Full Press (> 80%) can ever be reached.
"""
import argparse
import glob
import os
import select
import struct
import sys
import time

FULL = 32767.0
CLICK_THRESHOLD = 0.80


def find_device():
    # hidraw -> /sys/class/hidraw/hidrawN/device/uevent contains HID_NAME=...
    for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            uevent = open(os.path.join(path, "device", "uevent"), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        name = ""
        for line in uevent.splitlines():
            if line.startswith("HID_NAME="):
                name = line.split("=", 1)[1]
        if any(k in name for k in ("Steam Controller", "Steam Deck", "SteamController")):
            dev = "/dev/" + os.path.basename(path)
            return dev, name
    return None, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", help="hidraw device (default: auto-detect the Steam Controller one)")
    ap.add_argument("--seconds", type=float, default=20.0)
    args = ap.parse_args()

    dev = args.device
    if not dev:
        dev, name = find_device()
        if not dev:
            sys.exit("No Steam Controller hidraw device found. Try --device /dev/hidraw0 "
                     "(or run as root to enumerate hidraw).")
        print(f"using {dev} ({name})")

    try:
        fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
    except OSError as e:
        sys.exit(f"cannot open {dev}: {e} (inputplumber owns it; try sudo, or add your user to the input group)")

    t0 = time.time()
    peak_l = peak_r = 0
    l2_seen = r2_seen = False
    reports = 0
    last_print = -1
    try:
        while time.time() - t0 < args.seconds:
            r, _, _ = select.select([fd], [], [], 0.2)
            if not r:
                continue
            try:
                d = os.read(fd, 64)
            except BlockingIOError:
                continue
            except OSError:
                break
            if len(d) < 64 or d[0] != 0x01 or d[2] != 0x09:
                continue  # not an input report (e.g. some other report type)
            reports += 1
            l, rr = struct.unpack_from("<HH", d, 44)
            if l > peak_l:
                peak_l = l
            if rr > peak_r:
                peak_r = rr
            b8 = d[8]
            if b8 & 0x02:  # L2 binary click sensor bit
                l2_seen = True
            if b8 & 0x01:  # R2 binary click sensor bit
                r2_seen = True
            sec = int(time.time() - t0)
            if sec != last_print:
                last_print = sec
                print(f"t={sec:2d}s  L2={l/32767*100:5.1f}%  R2={rr/32767*100:5.1f}%  "
                      f"(peak L2 {peak_l/32767*100:.1f}% / R2 {peak_r/32767*100:.1f}%)")
    finally:
        os.close(fd)

    print(f"\n{reports} input reports in {args.seconds:.0f}s")
    print(f"peak L2: {peak_l} ({peak_l/FULL*100:.1f}%)  click bit seen: {l2_seen}")
    print(f"peak R2: {peak_r} ({peak_r/FULL*100:.1f}%)  click bit seen: {r2_seen}")
    for label, peak in (("L2", peak_l), ("R2", peak_r)):
        pct = peak / FULL * 100
        if pct < CLICK_THRESHOLD * 100:
            print(f"!! {label} never reaches the Steam Input Full Press threshold "
                  f"({CLICK_THRESHOLD*100:.0f}%) -> 'Full Press' bindings will NOT fire. "
                  f"Calibrate the controller (Armada Control -> Controller -> Calibrate) or "
                  f"use a Soft Press activator in the layout.")
        else:
            print(f"OK {label} reaches {pct:.1f}% -> Full Press works")


if __name__ == "__main__":
    main()
