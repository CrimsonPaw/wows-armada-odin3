#!/usr/bin/env python3
"""Stamp STEAM_GAME appid on Steam game windows that gamescope didn't tag.

Why: on Armada (Odin 3), gamescope's virtual-connector strategy is
SteamControlled: a window is only focusable when it carries the
STEAM_GAME X property (or is a Steam window). If a launcher window (e.g.
World of Warships region picker) has no STEAM_GAME, gamescope keeps
focus on Steam big-picture -> screen stays on Steam's launch spinner even
though the launcher window is mapped and waiting for clicks.

Usage:  stamp-steam-game.py [--list] [--display :1]
  default: tag every mapped window on :1 whose WM_CLASS is steam_app_<id>
           and lacks STEAM_GAME, then print what it did.
"""
import ctypes, re, sys

X = ctypes.CDLL("libX11.so.6")
D = ctypes.c_void_p
W = ctypes.c_ulong
X.XOpenDisplay.restype = D
X.XOpenDisplay.argtypes = [ctypes.c_char_p]
X.XDefaultRootWindow.restype = W
X.XDefaultRootWindow.argtypes = [D]
X.XInternAtom.restype = W
X.XInternAtom.argtypes = [D, ctypes.c_char_p, ctypes.c_int]
X.XQueryTree.restype = ctypes.c_int
X.XQueryTree.argtypes = [D, W, ctypes.POINTER(W), ctypes.POINTER(W),
                         ctypes.POINTER(ctypes.POINTER(W)), ctypes.POINTER(ctypes.c_uint)]
X.XGetWindowProperty.restype = ctypes.c_int
X.XGetWindowProperty.argtypes = [D, W, W, ctypes.c_long, ctypes.c_long, ctypes.c_int, W,
                                 ctypes.POINTER(W), ctypes.POINTER(ctypes.c_int),
                                 ctypes.POINTER(W), ctypes.POINTER(W), ctypes.POINTER(ctypes.c_void_p)]
X.XChangeProperty.argtypes = [D, W, W, W, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
X.XFree.argtypes = [ctypes.c_void_p]
X.XSync.argtypes = [D, ctypes.c_int]


class XWindowAttributes(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int),
                ("height", ctypes.c_int), ("border_width", ctypes.c_int), ("depth", ctypes.c_int),
                ("visual", ctypes.c_void_p), ("root", W), ("c_class", ctypes.c_uint),
                ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int),
                ("colormap", W), ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int),
                ("all_event_masks", ctypes.c_long), ("your_event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long), ("override_redirect", ctypes.c_int),
                ("screen", ctypes.c_void_p)]


X.XGetWindowAttributes.argtypes = [D, W, ctypes.POINTER(XWindowAttributes)]


def atom(d, name):
    return X.XInternAtom(d, name.encode(), 0)


def prop(d, w, name):
    a = atom(d, name)
    at = W(); af = ctypes.c_int(); n = W(); rem = W(); data = ctypes.c_void_p()
    if X.XGetWindowProperty(d, w, a, 0, 64, 0, 0, ctypes.byref(at), ctypes.byref(af),
                            ctypes.byref(n), ctypes.byref(rem), ctypes.byref(data)) != 0:
        return None
    if not data.value or n.value == 0:
        if data.value:
            X.XFree(data)
        return None
    raw = ctypes.string_at(data.value, min(n.value * 4, 256))
    X.XFree(data)
    return raw


def string_prop(d, w, name):
    raw = prop(d, w, name)
    if not raw:
        return ""
    return raw.split(b"\0")[0].decode("utf-8", "replace")


def windows(d, w):
    r = W(); p = W(); ch = ctypes.POINTER(W)(); n = ctypes.c_uint()
    if not X.XQueryTree(d, w, ctypes.byref(r), ctypes.byref(p), ctypes.byref(ch), ctypes.byref(n)):
        return
    for i in range(n.value):
        yield ch[i]
        yield from windows(d, ch[i])


def main():
    args = sys.argv[1:]
    listing = "--list" in args
    disp = ":1"
    if "--display" in args:
        disp = args[args.index("--display") + 1]
    d = X.XOpenDisplay(disp.encode())
    if not d:
        sys.exit(f"cannot open display {disp}")
    root = X.XDefaultRootWindow(d)
    game_atom = atom(d, "STEAM_GAME")
    tagged = []
    for w in windows(d, root):
        a = XWindowAttributes()
        if not X.XGetWindowAttributes(d, w, ctypes.byref(a)):
            continue
        if a.map_state != 2:  # IsViewable
            continue
        cls = string_prop(d, w, "WM_CLASS")
        title = string_prop(d, w, "_NET_WM_NAME") or string_prop(d, w, "WM_NAME")
        m = re.match(r"steam_app_(\d+)$", cls)
        cur = prop(d, w, "STEAM_GAME")
        cur_val = int.from_bytes(cur[:4], "little") if cur else 0
        if listing:
            print(f"0x{w:x} {a.width}x{a.height} class={cls!r} title={title!r} STEAM_GAME={cur_val}")
        if not listing and m and not cur_val:
            appid = int(m.group(1))
            buf = (ctypes.c_ulong * 1)(appid)
            X.XChangeProperty(d, w, game_atom, 6, 32, 0, ctypes.cast(buf, ctypes.c_void_p), 1)
            X.XSync(d, 0)
            tagged.append((w, appid, title))
    for w, appid, title in tagged:
        print(f"stamped 0x{w:x} STEAM_GAME={appid} ({title})")
    if not tagged and not listing:
        print("no untagged steam_app_* windows on", disp)


if __name__ == "__main__":
    main()
