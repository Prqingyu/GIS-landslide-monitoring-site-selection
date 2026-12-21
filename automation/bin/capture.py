# -*- coding: utf-8 -*-
"""Capture the current ArcGIS window at full screen resolution.

The DSH overlay windows ("DeepSeek Harness", "dsh-pet", "DSH window border") are
topmost and would cover ArcMap in a desktop grab.  This helper temporarily hides
only those windows, raises the requested HWND, grabs the 3840x2160 desktop, crops
the requested window, and restores the overlays in a finally block.

Usage:
  python capture.py --hwnd 12345 --out path/to/shot.png [--full-out path.png]

The process is DPI aware so GetWindowRect/PrintWindow values are physical
pixels.  Stdout is one JSON object (the manifest record); diagnostics go to stderr.
"""
import argparse
import ctypes
import hashlib
import json
import os
import sys
import time
from ctypes import wintypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    except Exception:
        pass

from PIL import ImageGrab, ImageStat

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SW_SHOW = 5
SW_HIDE = 0
SW_RESTORE = 9
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
DWMWA_EXTENDED_FRAME_BOUNDS = 9

# Hide last-in-z-order? Order doesn't matter for hidden overlays.
OVERLAY_TITLE_PARTS = ("DeepSeek Harness", "dsh-pet", "DSH window border")


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def _windows():
    result = []
    cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        title = ctypes.create_unicode_buffer(1024)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, 1024)
        user32.GetClassNameW(hwnd, cls, 256)
        result.append({
            "hwnd": int(hwnd),
            "title": title.value,
            "class": cls.value,
            "visible": bool(user32.IsWindowVisible(hwnd)),
        })
        return True

    user32.EnumWindows(cb_type(cb), 0)
    return result


def _is_cloaked(hwnd):
    cloaked = wintypes.DWORD(0)
    try:
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        return bool(cloaked.value & 1)
    except Exception:
        return False


def _overlay_windows():
    out = []
    for w in _windows():
        if not w["visible"]:
            continue
        if (any(part.lower() in w["title"].lower() for part in OVERLAY_TITLE_PARTS)
                or w["class"] == "H-SMILE-FRAME"):
            out.append(w["hwnd"])
    return out


def _title(hwnd):
    b = ctypes.create_unicode_buffer(1024)
    user32.GetWindowTextW(hwnd, b, 1024)
    return b.value


def _bounds(hwnd):
    r = RECT()
    hr = dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS,
                                     ctypes.byref(r), ctypes.sizeof(r))
    if hr != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return [int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top)]


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hwnd", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--full-out", default=None)
    ap.add_argument("--note", default="")
    ap.add_argument("--settle-ms", type=int, default=900)
    args = ap.parse_args()
    hwnd = args.hwnd
    if not user32.IsWindow(hwnd):
        raise SystemExit("not a window: %s" % hwnd)

    hidden = []
    original_topmost = {}
    try:
        for h in _overlay_windows():
            original_topmost[h] = bool(user32.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOPMOST)
            user32.ShowWindow(h, SW_HIDE)
            hidden.append(h)
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        user32.ShowWindow(hwnd, SW_SHOW)
        user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        time.sleep(max(0.05, args.settle_ms / 1000.0))
        fg = user32.GetForegroundWindow()
        # On this Windows 11 + 150% host, all_screens=True returns a 6400x4320
        # virtual surface (wrong scaling); the plain primary grab is 3840x2160
        # physical pixels and matches DPI-aware window rectangles.
        screen = ImageGrab.grab().convert("RGB")
        sx, sy = screen.size
        bounds = _bounds(hwnd)
        x, y, w, h = bounds
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(sx, x + w), min(sy, y + h)
        if x1 <= x0 or y1 <= y0:
            raise RuntimeError("window outside desktop: %s" % (bounds,))
        crop = screen.crop((x0, y0, x1, y1))
        stat = ImageStat.Stat(crop)
        sd = [round(v, 3) for v in stat.stddev]
        if max(sd) < 1.5:
            raise RuntimeError("screenshot appears blank, stddev=%s bounds=%s" % (sd, bounds))
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        crop.save(args.out, "PNG")
        full_out = None
        if args.full_out:
            os.makedirs(os.path.dirname(os.path.abspath(args.full_out)), exist_ok=True)
            screen.save(args.full_out, "PNG")
            full_out = os.path.abspath(args.full_out)
        record = {
            "out": os.path.abspath(args.out),
            "full_out": full_out,
            "width": crop.size[0],
            "height": crop.size[1],
            "sha256": _sha256(args.out),
            "bytes": os.path.getsize(args.out),
            "screen": [sx, sy],
            "bounds": bounds,
            "crop_box": [x0, y0, x1, y1],
            "hwnd": int(hwnd),
            "title": _title(hwnd),
            "foreground_hwnd": int(fg),
            "foreground_target": int(fg) == int(hwnd),
            "mean": [round(v, 3) for v in stat.mean],
            "stddev": sd,
            "overlays_hidden": len(hidden),
            "note": args.note,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        sys.stdout.write(json.dumps(record, ensure_ascii=True) + "\n")
    finally:
        # Restore the DSH overlays and release our temporary topmost state.
        try:
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        except Exception:
            pass
        for h in reversed(hidden):
            try:
                user32.ShowWindow(h, SW_SHOW)
                if original_topmost.get(h):
                    user32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0,
                                        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            except Exception:
                pass


if __name__ == "__main__":
    main()
