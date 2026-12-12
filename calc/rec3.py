# run 2: record the Calc demo (cursor and click rings drawn while capturing)
import ctypes, os, subprocess, sys, time, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make
u = ctypes.windll.user32
u.SetProcessDPIAware()

class DEVMODE(ctypes.Structure):
    _fields_ = [("a", ctypes.c_char * 32), ("b", ctypes.c_short * 4), ("dmFields", ctypes.c_int), ("c", ctypes.c_int * 4), ("d", ctypes.c_short * 5),
                ("e", ctypes.c_char * 32), ("f", ctypes.c_short), ("g", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int), ("rest", ctypes.c_int * 10)]
dm = DEVMODE(); dm.b[2] = ctypes.sizeof(dm)
u.EnumDisplaySettingsA(None, -1, ctypes.byref(dm))
dm.w, dm.h, dm.dmFields = 1366, 768, 0x80000 | 0x100000
print("resolution", u.ChangeDisplaySettingsA(ctypes.byref(dm), 0)); time.sleep(3)
print("screen", u.GetSystemMetrics(0), u.GetSystemMetrics(1))

from PIL import ImageGrab
from pywinauto import Desktop, keyboard, mouse
os.makedirs("out", exist_ok=True)
work = pathlib.Path("work").resolve(); work.mkdir(exist_ok=True)
make.sheet(str(work / "test.fods")); make.profile(str(work / "profile"))
soffice = r"C:\Program Files\LibreOffice\program\soffice.exe"
subprocess.run('powershell -c "(New-Object -ComObject Shell.Application).MinimizeAll()"', shell=True)
subprocess.Popen([soffice, "-env:UserInstallation=" + (work / "profile").as_uri(), "--nologo", "--norestore", "--calc", str(work / "test.fods")])
time.sleep(25)

def shot(n):
    ImageGrab.grab().save("out/%s.png" % n)

def dump(n):
    out = []
    for w in Desktop(backend="uia").windows():
        try:
            out.append("== %r %r %s" % (w.window_text(), w.class_name(), w.rectangle()))
            if "SAL" in w.class_name():
                for e in w.descendants()[:700]:
                    i = e.element_info
                    if i.name:
                        out.append("  %s %r %s" % (i.control_type, i.name[:60], i.rectangle))
        except Exception as ex:
            out.append("  error %s" % ex)
    open("out/%s.txt" % n, "w", encoding="utf-8").write("\n".join(out))

def step(n, keys=None, wait=3):
    try:
        if keys:
            keyboard.send_keys(keys)
        time.sleep(wait); shot(n); dump(n); print("ok", n, flush=True)
    except Exception as ex:
        print("error", n, ex, flush=True)


import json, threading, re, imageio_ffmpeg
from PIL import ImageDraw
from ctypes import wintypes
u.ShowWindow(u.GetForegroundWindow(), 3); time.sleep(2)

def cur():
    p = wintypes.POINT(); u.GetCursorPos(ctypes.byref(p)); return p.x, p.y

W, H, FPS = 1366, 768, 30
clicks, steps, stop = [], [], threading.Event()
T0 = None
ARROW = [(0, 0), (0, 25), (6, 19), (11, 29), (15, 27), (10, 17), (18, 17)]

def recorder():
    global T0
    enc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "out/demo.mp4"], stdin=subprocess.PIPE)
    T0 = time.time(); n = 0
    while not stop.is_set():
        if n % 30 == 0:
            close_popups()
        im = ImageGrab.grab().convert("RGB"); now = time.time(); x, y = cur()
        d = ImageDraw.Draw(im, "RGBA")
        for tc, cx, cy, right in clicks:
            a = now - tc
            if 0 <= a < 0.55:
                r = 8 + 55 * a
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 140, 0, int(255 * (1 - a / 0.55))), width=5)
        d.polygon([(x + a, y + b) for a, b in ARROW], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
        b = im.tobytes()
        while n <= (now - T0) * FPS:
            enc.stdin.write(b); n += 1
    enc.stdin.close(); enc.wait()

def mark(name):
    steps.append([name, round(time.time() - T0, 2)]); print("step", name, steps[-1][1], flush=True)

def move(x, y, dur=0.6):
    x0, y0 = cur(); n = max(8, int(dur * 40))
    for i in range(1, n + 1):
        t = i / n; e = t * t * (3 - 2 * t)
        u.SetCursorPos(int(x0 + (x - x0) * e), int(y0 + (y - y0) * e)); time.sleep(dur / n)
    time.sleep(0.15)

def click(x, y, right=False, dur=0.6):
    move(x, y, dur)
    clicks.append((time.time(), x, y, right))
    (mouse.right_click if right else mouse.click)(coords=(x, y)); time.sleep(0.5)

def elements():
    out = []
    for w in Desktop(backend="uia").windows():
        try:
            if "SAL" in w.class_name():
                for e in w.descendants()[:700]:
                    i = e.element_info; r = i.rectangle
                    out.append((i.control_type, i.name or "", (r.left + r.right) // 2, (r.top + r.bottom) // 2, r.left, r.top, r.right, r.bottom))
        except Exception as ex:
            print("uia", ex)
    return out

def find(types, pattern, els=None):
    for e in (els or elements()):
        if e[0] in types and re.match(pattern, e[1], re.I):
            return e
    raise RuntimeError("not found: %s %s" % (types, pattern))

import numpy as np

def grab(box=None):
    a = np.asarray(ImageGrab.grab().convert("RGB")).astype(int)
    return a if box is None else a[box[1]:box[3], box[0]:box[2]]

def changed(a, b):
    """pixels that differ between two captures"""
    return int((np.abs(a - b).max(axis=2) > 40).sum())

def green_mask():
    a = grab()
    m = (np.abs(a[..., 0] - 0) < 14) & (np.abs(a[..., 1] - 169) < 14) & (np.abs(a[..., 2] - 51) < 14)
    m[:180] = False; m[720:] = False; m[:, :380] = False
    return m

def green_point(before):
    ys, xs = np.nonzero(green_mask() & ~before)
    if len(ys) == 0:
        raise RuntimeError("green swatch not found")
    y0, x0 = ys[0], xs[0]
    near = (np.abs(ys - y0) < 14) & (np.abs(xs - x0) < 14)
    return int(xs[near].mean()), int(ys[near].mean())

errors, ref = [], {}

def check_dialog():
    """the dialog title bar must still be there: if not, stop at once"""
    if "title" in ref and changed(grab(ref["box"]), ref["title"]) > 600:
        raise SystemExit("the dialog is gone")

def step_(name, fn):
    try:
        fn(); mark(name); shot(name)
    except Exception as ex:
        print("ERROR", name, ex, flush=True); errors.append("%s: %s" % (name, ex)); shot("error_" + name); dump("error_" + name)

def xy(types, pattern, fallback, cond=lambda e: True, pick_i=0):
    """centre of a control, or the position measured on run 1"""
    try:
        c = sorted([e for e in elements() if e[0] in types and re.match(pattern, e[1], re.I) and cond(e)], key=lambda e: e[3])
        return c[pick_i][2], c[pick_i][3]
    except Exception:
        print("fallback", pattern, fallback, flush=True)
        return fallback

def close_popups():
    for title in ("System Properties", "Performance Options"):
        h = u.FindWindowW(None, title)
        if h:
            u.PostMessageW(h, 0x10, 0, 0); print("closed", title); time.sleep(0.8)

def choose(box, downs, must_change):
    """open the drop-down on its arrow and walk the list; ENTER only if the list is really open"""
    l, t, r, b = box
    below = (l, b + 4, r, min(718, b + 90))
    closed = grab(below); preview = grab(PREVIEW)
    click(r - 11, (t + b) // 2, dur=0.4); time.sleep(0.6)
    opened = changed(grab(below), closed) > 400
    keyboard.send_keys("{UP 20}"); time.sleep(0.2)
    for _ in range(downs):
        keyboard.send_keys("{DOWN}"); time.sleep(0.28)
    time.sleep(0.4)
    if opened:
        keyboard.send_keys("{ENTER}")
    time.sleep(0.8); check_dialog()
    seen = changed(grab(PREVIEW), preview)
    print("list open", opened, "preview changed", seen, flush=True)
    if not opened:
        raise RuntimeError("drop-down did not open")
    if must_change and seen < 30:
        raise RuntimeError("the preview did not change")

close_popups()
w = u.GetForegroundWindow()
elements(); time.sleep(2); elements()                       # wake up LibreOffice accessibility before anything opens
keyboard.send_keys("{F10}{ESC}"); time.sleep(1); close_popups()
keyboard.send_keys("^{HOME}"); time.sleep(0.5); shot("before")

rec = threading.Thread(target=recorder, daemon=True); u.SetCursorPos(700, 450); rec.start(); time.sleep(1.2)
import atexit
atexit.register(lambda: (stop.set(), rec.join(30)))
mark("start")


def aspetta(s): time.sleep(s)
def voce_menu(pat, fb):
    click(*xy(("MenuItem", "CheckBox", "ListItem", "Button"), pat, fb), dur=0.6)
def apri():
    click(90, 192, right=True, dur=0.9); aspetta(0.9); mark("menu"); shot("menu")
    voce_menu(r"(Formatta celle|Format Cells)", (170, 500)); aspetta(2.0)
    if not any(x[0] == "ListItem" and x[1] == "Bordo" for x in elements()):
        keyboard.send_keys("{ESC}"); aspetta(0.5); keyboard.send_keys("^1"); aspetta(2.5); print("fallback ctrl+1", flush=True)
    if not any(x[0] == "ListItem" and x[1] == "Bordo" for x in elements()):
        raise SystemExit("dialog did not open")
def scheda(nome, fb):
    click(*xy(("ListItem",), nome + "$", fb), dur=0.6); aspetta(1.6)
def fine():
    aspetta(1.0); mark("end"); stop.set(); rec.join()
    json.dump({"steps": steps, "errors": errors, "clicks": [[round(t - T0, 2), x, y, r] for t, x, y, r in clicks]}, open("out/steps.json", "w"))
    print("errors", errors, flush=True); sys.exit(1 if errors else 0)

step_("dialog", apri)
def bordi():
    scheda("Bordo", (330, 297)); voce_menu(r"Tutti e quattro i bordi", (550, 157)); aspetta(1.0)
step_("borders", bordi)
def stile():
    click(676, 410, dur=0.7); aspetta(1.2); shot("styles"); dump("styles")
    try:
        x = find(("ListItem", "MenuItem"), r".*(Doppi|Double).*")
        for _ in range(4):
            keyboard.send_keys("{DOWN}"); aspetta(0.35)
        click(x[2], x[3], dur=0.7)
    except RuntimeError:
        print("fallback style keys", flush=True)
        for _ in range(7):
            keyboard.send_keys("{DOWN}"); aspetta(0.35)
        keyboard.send_keys("{ENTER}")
    aspetta(1.2)
step_("double", stile)
def colore():
    before = grab((300, 150, 1100, 620))
    click(676, 444, dur=0.7); aspetta(1.3); shot("colors"); dump("colors")
    x = find(("ListItem", "MenuItem", "Button"), r"Blu( 1| scuro 1)?$")
    click(x[2], x[3], dur=0.8); aspetta(1.2)
step_("blue", colore)
def margine():
    click(830, 156, dur=0.7); keyboard.send_keys("^a"); aspetta(0.2); keyboard.send_keys("2{,}50{SPACE}mm{TAB}", with_spaces=True); aspetta(1.5)
step_("padding", margine)
def protezione():
    scheda("Protezione celle", (330, 361)); aspetta(0.8); voce_menu(r"Protetta$", (437, 181)); aspetta(1.6)
step_("protection", protezione)
def ok():
    click(968, 606, dur=0.6); aspetta(0.8); keyboard.send_keys("{DOWN 3}{RIGHT}"); aspetta(1.6)   # selection away: the border shows
step_("result", ok)
def strumenti():
    voce_menu(r"Strumenti$", (435, 35)); aspetta(1.2); mark("tools"); shot("tools")
    voce_menu(r"Proteggi foglio.*", (485, 394)); aspetta(1.8)
step_("protect", strumenti)
def conferma():
    voce_menu(r"OK$", (1032, 643)); aspetta(1.5)
step_("done", conferma)
fine()
