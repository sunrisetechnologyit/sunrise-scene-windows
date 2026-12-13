# -*- coding: utf-8 -*-
"""calc.py - registra le finestre di LibreOffice Calc scritte nella storyboard (tipo 'calc', scene_clip.py). Gira su GitHub (workflow calc.yml), deposito pubblico: ci arrivano SOLO le azioni.
Ingresso: variabile AZIONI = base64 di [{"scena": n, "passi": [[{"a": azione, "v": argomento}]]}]. Uscita in finale/: scena_NN.mp4 (16:9, inquadratura gia' stretta), scena_NN.passi.json, log.txt."""
import base64, ctypes, json, os, pathlib, re, subprocess, sys, threading, time
from ctypes import wintypes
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


from PIL import Image, ImageDraw, ImageGrab
import imageio_ffmpeg
from pywinauto import Desktop, keyboard, mouse
os.makedirs("finale", exist_ok=True)

NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"')

def sheet(path, a1="Anna Smith"):
    cell = lambda v, n=None: ('<table:table-cell table:style-name="c" office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (n, v)
                              if n is not None else '<table:table-cell table:style-name="c" office:value-type="string"><text:p>%s</text:p></table:table-cell>' % v)
    x = ('<?xml version="1.0" encoding="UTF-8"?><office:document %s office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">'
         '<office:settings><config:config-item-set config:name="ooo:view-settings"><config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>'
         '<config:config-item config:name="ViewId" config:type="string">view1</config:config-item><config:config-item config:name="ZoomType" config:type="short">0</config:config-item>'
         '<config:config-item config:name="ZoomValue" config:type="int">200</config:config-item></config:config-item-map-entry></config:config-item-map-indexed></config:config-item-set></office:settings>'
         '<office:automatic-styles><style:style style:name="co" style:family="table-column"><style:table-column-properties style:column-width="5cm"/></style:style>'
         '<style:style style:name="c" style:family="table-cell"><style:text-properties fo:font-size="22pt" fo:language="en" fo:country="US"/></style:style></office:automatic-styles>'
         '<office:body><office:spreadsheet><table:table table:name="Sheet1"><table:table-column table:style-name="co" table:number-columns-repeated="6"/>'
         '<table:table-row>%s%s</table:table-row></table:table></office:spreadsheet></office:body></office:document>') % (NS, cell(a1), cell("1250", 1250))
    open(path, "w", encoding="utf-8").write(x)

def profile(dirp):
    os.makedirs(os.path.join(dirp, "user"), exist_ok=True)
    item = lambda p, n, v: '<item oor:path="%s"><prop oor:name="%s" oor:op="fuse"><value>%s</value></prop></item>' % (p, n, v)
    x = ('<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
         + item("/org.openoffice.Office.Linguistic/General", "UILocale", "it")
         + item("/org.openoffice.Setup/L10N", "ooLocale", "it")
         + item("/org.openoffice.Office.Linguistic/General", "IsSpellAuto", "false")
         + item("/org.openoffice.Setup/L10N", "ooSetupSystemLocale", "it-IT")
         + item("/org.openoffice.Setup/Office", "ooSetupInstCompleted", "true")
         + item("/org.openoffice.Office.Common/Misc", "FirstRun", "false")
         + item("/org.openoffice.Office.Common/Misc", "ShowTipOfTheDay", "false")
         + item("/org.openoffice.Office.Common/Misc", "ShowDonation", "false")
         + '</oor:items>')
    open(os.path.join(dirp, "user", "registrymodifications.xcu"), "w", encoding="utf-8").write(x)


def scrivi_log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); open("finale/log.txt", "a", encoding="utf-8").write(s + "\n")

FPS = 30
PIANO = 1.25                 # utente 2026-12-13: 'i passaggi un pochino piu' lenti': tutte le pause e i movimenti del mouse
_dormi = time.sleep
time.sleep = lambda s: _dormi(s * PIANO)
ARROW = [(0, 0), (0, 25), (6, 19), (11, 29), (15, 27), (10, 17), (18, 17)]
FOGLIO, DIALOGO = (0, 110, 832, 578), (181, 78, 1184, 642)          # inquadrature 16:9: foglio con menu / finestra di dialogo
clicks, stop, vista = [], threading.Event(), [FOGLIO]
T0 = 0.0
pausa = threading.Event()             # alzata mentre si cercano le voci: li' non succede nulla e non si registra

def cur():
    p = wintypes.POINT(); u.GetCursorPos(ctypes.byref(p)); return p.x, p.y

def registratore(uscita):
    enc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1280x720", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", uscita], stdin=subprocess.PIPE)
    n, box = 0, list(vista[0])
    while not stop.is_set():
        if pausa.is_set():
            _dormi(0.02); continue
        im = ImageGrab.grab().convert("RGB"); now = time.time(); x, y = cur()
        d = ImageDraw.Draw(im, "RGBA")
        for tc, cx, cy in clicks:
            a = now - tc
            if 0 <= a < 0.55:
                r = 8 + 55 * a
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 140, 0, int(255 * (1 - a / 0.55))), width=5)
        d.polygon([(x + a, y + b) for a, b in ARROW], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
        box = [b + (v - b) * 0.12 for b, v in zip(box, vista[0])]          # l'inquadratura scivola, mai a scatti
        fr = im.crop(tuple(int(v) for v in box)).resize((1280, 720), Image.LANCZOS).tobytes()
        while n <= (now - T0) * FPS:
            enc.stdin.write(fr); n += 1
    enc.stdin.close(); enc.wait()

def move(x, y, dur=0.6):
    x0, y0 = cur(); n = max(8, int(dur * 40))
    for i in range(1, n + 1):
        t = i / n; e = t * t * (3 - 2 * t)
        u.SetCursorPos(int(x0 + (x - x0) * e), int(y0 + (y - y0) * e)); time.sleep(dur / n)
    time.sleep(0.15)

def click(x, y, right=False, dur=0.6):
    move(x, y, dur)
    clicks.append((time.time(), x, y))
    (mouse.right_click if right else mouse.click)(coords=(x, y)); time.sleep(0.5)

def elements():
    global T0
    t = time.time(); pausa.set()
    try:
        return _elementi()
    finally:
        T0 += time.time() - t; pausa.clear()          # l'attesa sparisce dalla registrazione e dai tempi dei passi

def _elementi():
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



def voce(pat, fb, tipi=("MenuItem", "CheckBox", "ListItem", "Button")):
    try:
        e = find(tipi, pat)
        click(e[4] + 9 if e[0] == "CheckBox" else e[2], e[3])     # casella: si clicca il quadratino, il centro puo' cadere oltre la scritta
    except RuntimeError as ex:
        scrivi_log("uso la posizione nota:", ex); click(*fb)

def dialogo_aperto():
    return any(e[0] == "ListItem" and e[1] == "Bordo" for e in elements())

def elenco(x, y, n):
    click(x, y, dur=0.5); time.sleep(0.6); keyboard.send_keys("{UP 12}"); time.sleep(0.2)
    for _ in range(n):
        keyboard.send_keys("{DOWN}"); time.sleep(0.22)
    keyboard.send_keys("{ENTER}"); time.sleep(0.9)

def numero(x, y, testo):
    click(x, y, dur=0.7); keyboard.send_keys("^a"); time.sleep(0.2); keyboard.send_keys(testo, with_spaces=True); keyboard.send_keys("{TAB}"); time.sleep(1.3)

def letterale(s):
    return re.sub(r"([+^%~(){}\[\]])", r"{\1}", s)

SCHEDE = {"numeri": 137, "tipo di carattere": 169, "carattere": 169, "effetti carattere": 201, "allineamento": 233, "tipografia asiatica": 265, "bordo": 297, "sfondo": 329, "protezione celle": 361}
ALLINEA = {"predefinito": 0, "sinistra": 1, "centro": 2, "destra": 3, "giustificato": 4}

def esegui(a, v):
    k = v.strip().lower()
    if a == "cella":
        return
    if a == "clic destro":
        vista[0] = FOGLIO; click(90, 192, right=True, dur=0.9); time.sleep(1.2)
    elif a == "formatta celle":
        voce(r"(Formatta celle|Format Cells)", (170, 516)); time.sleep(2.0)
        if not dialogo_aperto():
            keyboard.send_keys("{ESC}"); time.sleep(0.5); keyboard.send_keys("^1"); time.sleep(2.5)
        if not dialogo_aperto():
            raise RuntimeError("la finestra Formato celle non si e' aperta")
        vista[0] = DIALOGO
    elif a == "scheda":
        nome = "Tipo di carattere" if k == "carattere" else v.strip()
        voce(re.escape(nome) + "$", (330, SCHEDE[k]), ("ListItem",)); time.sleep(1.6)
    elif a == "bordi":
        voce(r"Tutti e quattro i bordi", (550, 157)); time.sleep(1.0)
    elif a == "stile bordo":
        click(676, 410, dur=0.7); time.sleep(1.2)
        nome = ".*(Doppi|Double).*" if k.startswith("dopp") else ".*" + re.escape(v.strip()) + ".*"
        try:
            e = find(("ListItem", "MenuItem"), nome)
            for _ in range(4):
                keyboard.send_keys("{DOWN}"); time.sleep(0.35)
            click(e[2], e[3])
        except RuntimeError:
            for _ in range(7):
                keyboard.send_keys("{DOWN}"); time.sleep(0.35)
            keyboard.send_keys("{ENTER}")
        time.sleep(1.2)
    elif a == "colore":
        click(676, 444, dur=0.7); time.sleep(1.3)
        e = find(("ListItem", "MenuItem", "Button"), re.escape(v.strip()) + "( 1| scuro 1)?$"); click(e[2], e[3], dur=0.8); time.sleep(1.2)
    elif a == "margine":
        numero(830, 156, letterale(v.strip().replace(".", ",")) + " mm")
    elif a == "spunta":
        noti = {"protetta": (437, 181), "ritorno a capo automatico": (426, 373), "adatta alle dimensioni della cella": (426, 417)}
        voce(re.escape(v.strip()) + "$", noti.get(k, (437, 181))); time.sleep(1.4)
    elif a == "allinea":
        elenco(619, 156, ALLINEA[k])
    elif a == "ruota":
        numero(575, 292, letterale(k))
    elif a == "lingua":
        numero(555, 398, letterale(v.strip()))
    elif a == "ok":
        if vista[0] == DIALOGO:
            click(968, 606); time.sleep(0.8); vista[0] = FOGLIO; keyboard.send_keys("{DOWN 3}{RIGHT}"); time.sleep(1.2)
        else:
            voce(r"OK$", (1032, 643)); time.sleep(1.5)
    elif a == "strumenti":
        voce(r"Strumenti$", (435, 35)); time.sleep(1.2)
        voce(re.escape(v.strip()) + ".*", (485, 394)); time.sleep(1.8)
    elif a == "attendi":
        time.sleep(float(k.replace(",", ".")))
    else:
        raise RuntimeError("azione sconosciuta: " + a)

SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"

def chiudi_avvisi():
    for titolo in ("System Properties", "Performance Options"):
        h = u.FindWindowW(None, titolo)
        if h:
            u.PostMessageW(h, 0x10, 0, 0); scrivi_log("chiuso", titolo); time.sleep(0.8)

def scena(s):
    global T0
    n = s["scena"]; passi = s["passi"]
    a1 = next((x["v"] for p in passi for x in p if x["a"] == "cella"), "Anna Smith")
    work = pathlib.Path("work%02d" % n).resolve(); work.mkdir(exist_ok=True)
    sheet(str(work / "test.fods"), a1.replace("&", "&amp;").replace("<", "&lt;")); profile(str(work / "profile"))
    subprocess.run('powershell -c "(New-Object -ComObject Shell.Application).MinimizeAll()"', shell=True)
    subprocess.Popen([SOFFICE, "-env:UserInstallation=" + (work / "profile").as_uri(), "--nologo", "--norestore", "--calc", str(work / "test.fods")])
    time.sleep(25)
    u.ShowWindow(u.GetForegroundWindow(), 3); time.sleep(2)
    chiudi_avvisi()
    elements(); time.sleep(2); elements()                       # sveglia l'accessibilita' di LibreOffice: senza, i menu non si trovano
    keyboard.send_keys("{F10}{ESC}"); time.sleep(1); chiudi_avvisi(); keyboard.send_keys("^{HOME}"); time.sleep(0.5)
    u.SetCursorPos(400, 400); clicks.clear(); stop.clear(); vista[0] = FOGLIO
    T0 = time.time(); th = threading.Thread(target=registratore, args=("finale/scena_%02d.mp4" % n,)); th.start()
    tempi = {}
    try:
        time.sleep(0.8)
        for i, passo in enumerate(passi, 1):
            tempi[str(i)] = round(time.time() - T0, 2); scrivi_log("scena", n, "passo", i, [x["a"] + ":" + x["v"] for x in passo])
            for x in passo:
                esegui(x["a"], x["v"])
        time.sleep(2.0)
    except Exception as ex:
        scrivi_log("AZIONE NON RIUSCITA scena %d: %s" % (n, ex))
    finally:
        durata = round(time.time() - T0, 2); stop.set(); th.join()
        subprocess.run("taskkill /F /IM soffice.bin /IM soffice.exe", shell=True, capture_output=True); time.sleep(5)
    json.dump({"durata": durata, "passi": tempi, "dubbi": []}, open("finale/scena_%02d.passi.json" % n, "w"))

for s in json.loads(base64.b64decode(os.environ["AZIONI"])):
    scena(s)
