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
import shutil; shutil.copytree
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

def pick(label, combo, index):
    """open a drop-down and click the entry number <index>"""
    click(combo[2] , combo[3], dur=0.4)
    items = sorted([e for e in elements() if e[0] in ("ListItem", "MenuItem") and e[4] >= combo[4] - 30 and e[4] <= combo[6] and abs(e[3] - combo[3]) > 10 and e[1] and e[6] - e[4] < 320], key=lambda e: e[3])
    print(label, [e[1] for e in items], flush=True)
    it = items[index]
    click(it[2], it[3], dur=0.35); time.sleep(0.5); mark(label); shot(label); time.sleep(0.4)


import numpy as np

def green_point():
    a = np.asarray(ImageGrab.grab().convert("RGB")).astype(int)
    m = (np.abs(a[..., 0] - 0) < 14) & (np.abs(a[..., 1] - 169) < 14) & (np.abs(a[..., 2] - 51) < 14)
    m[:180] = False; m[:, :380] = False
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        raise RuntimeError("green swatch not found")
    y0, x0 = ys[0], xs[0]
    near = (np.abs(ys - y0) < 14) & (np.abs(xs - x0) < 14)
    return int(xs[near].mean()), int(ys[near].mean())

def step_(name, fn):
    try:
        fn(); mark(name); shot(name)
    except Exception as ex:
        print("ERROR", name, ex, flush=True); shot("error_" + name); dump("error_" + name)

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

def choose(pos, downs):
    """open the drop-down with the mouse, then walk the list so every style is visible"""
    click(*pos, dur=0.4); time.sleep(0.5)
    keyboard.send_keys("{UP 20}"); time.sleep(0.2)
    for _ in range(downs):
        keyboard.send_keys("{DOWN}"); time.sleep(0.28)
    time.sleep(0.4); keyboard.send_keys("{ENTER}"); time.sleep(0.7)

close_popups()
w = u.GetForegroundWindow()
elements(); time.sleep(2); elements()                       # wake up LibreOffice accessibility before anything opens
keyboard.send_keys("{F10}{ESC}"); time.sleep(1); close_popups()
keyboard.send_keys("^{HOME}"); time.sleep(0.5); shot("before")

rec = threading.Thread(target=recorder); u.SetCursorPos(700, 450); rec.start(); time.sleep(1.2)
mark("start")

def menu():
    click(120, 192, right=True, dur=0.9); time.sleep(0.9); mark("menu"); shot("menu")
    p = xy(("MenuItem",), r"(Formatta celle|Format Cells)", (201, 517))
    click(*p, dur=0.8); time.sleep(1.8)
    if not any(e[0] == "ListItem" and re.match(r"(Effetti|Font Eff)", e[1]) for e in elements()):
        keyboard.send_keys("{ESC}"); time.sleep(0.5); keyboard.send_keys("^1"); time.sleep(2.5); print("fallback ctrl+1")

step_("dialog", menu); dump("dialog")

def tab():
    click(*xy(("ListItem",), r"(Effetti carattere|Font Effects)", (385, 201))); time.sleep(1.0)

step_("effects", tab); dump("effects")
pos = {}
def measure():
    for i, (k, fb) in enumerate((("over", (633, 218)), ("strike", (633, 250)), ("under", (633, 283)))):
        pos[k] = xy(("ComboBox",), r".*", fb, lambda e: e[4] > 450 and e[1] != "A1", i)
    pos["color"] = xy(("MenuItem", "Button", "SplitButton"), r"(Automatic)", (789, pos["under"][1]), lambda e: e[4] > 650 and abs(e[3] - pos["under"][1]) < 20)
    print(pos, flush=True)

step_("measure", measure)
for name, key, n in (("strike1", "strike", 1), ("strike2", "strike", 2), ("strikeX", "strike", 6), ("strike0", "strike", 0),
                     ("over1", "over", 1), ("over2", "over", 2), ("over0", "over", 0),
                     ("under1", "under", 1), ("under3", "under", 4), ("underDouble", "under", 2)):
    step_(name, lambda: choose(pos[key], n))

def green():
    click(*pos["color"], dur=0.6); time.sleep(1.2); shot("palette"); dump("palette")
    click(*green_point(), dur=0.7); time.sleep(1.2)

step_("green", green)
time.sleep(2.0); mark("preview_end")

def ok():
    click(*xy(("Button",), r"OK$", (912, 606))); time.sleep(1.8)

step_("result", ok)
time.sleep(1.0); stop.set(); rec.join()
json.dump({"steps": steps, "clicks": [[round(t - T0, 2), x, y, r] for t, x, y, r in clicks]}, open("out/steps.json", "w"))
