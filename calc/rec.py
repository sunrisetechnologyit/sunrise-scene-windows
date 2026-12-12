# run 1: exploration (screenshots + accessibility names and positions)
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

h = u.GetForegroundWindow(); u.ShowWindow(h, 3)
step("01_sheet")
step("02_context_menu", "^{HOME}+{F10}")
step("03_dialog", "{ESC}^1", 5)
for k in range(8):
    step("04_tab%d" % k, "^{PGDN}", 2)
