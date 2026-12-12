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

rec = threading.Thread(target=recorder); u.SetCursorPos(700, 450); rec.start(); time.sleep(1.2)
try:
    mark("start")
    click(108, 192, dur=0.7); mark("cell")
    click(108, 192, right=True, dur=0.2); time.sleep(0.4); mark("menu"); shot("menu")
    m = find(("MenuItem",), r"(Formatta celle|Format Cells)")
    click(m[2], m[3]); time.sleep(1.5); mark("dialog"); shot("dialog"); dump("dialog")
    t = find(("ListItem",), r"(Effetti carattere|Font Effects)")
    click(t[2], t[3]); time.sleep(1.0); mark("effects"); shot("effects"); dump("effects")
    els = elements()
    combos = sorted([e for e in els if e[0] == "ComboBox" and e[4] > 450 and e[1] != "A1"], key=lambda e: e[3])
    colors = sorted([e for e in els if e[0] == "MenuItem" and re.match(r"(Automatic|Automatico)", e[1])], key=lambda e: e[3])
    over, strike, under = combos[0], combos[1], combos[2]
    for label, i in (("strike1", 1), ("strike2", 2), ("strikeX", -1), ("strike0", 0)):
        pick(label, strike, i)
    for label, i in (("over1", 1), ("over2", 2), ("over0", 0)):
        pick(label, over, i)
    for label, i in (("under1", 1), ("under3", 4), ("underDouble", 2)):
        pick(label, under, i)
    c = colors[-1]
    click(c[2], c[3], dur=0.5); time.sleep(1.0); mark("palette"); shot("palette"); dump("palette")
    g = find(("ListItem", "MenuItem", "Button", "CheckBox", "RadioButton", "DataItem"), r"(Verde$|Green$|Verde |Green )")
    click(g[2], g[3]); time.sleep(1.0); mark("green"); shot("green")
    time.sleep(2.0); mark("preview_end")
    ok = find(("Button",), r"OK$")
    click(ok[2], ok[3]); time.sleep(1.5); mark("result"); shot("result")
except Exception as ex:
    print("ERROR", ex, flush=True); shot("error"); dump("error")
time.sleep(1.0); stop.set(); rec.join()
json.dump({"steps": steps, "clicks": [[round(t - T0, 2), x, y, r] for t, x, y, r in clicks]}, open("out/steps.json", "w"))
