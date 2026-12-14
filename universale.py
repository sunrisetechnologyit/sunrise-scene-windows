# -*- coding: utf-8 -*-
"""universale.py - registratore UNIVERSALE delle finestre (tipo 'programma', scene_clip.py): LibreOffice, programmi installati, pagine web in Edge.
Utente 2026-12-13: dirige l'agente con pochi comandi generici, mai un comando nuovo per ogni operazione. Gira su GitHub (universale.yml), deposito pubblico: ci arrivano SOLO le azioni.
Ingresso: AZIONI = base64 di [{"scena": n, "apri": "calc|writer|impress|https://...", "passi": [[{"a": azione, "v": argomento}]]}].
Azioni: dati (contenuto all'apertura: 'A1=Rent, E2=250'), clicca, doppio, destro, indica (bersaglio = cella 'E2', punto 'x,y' o nome di pulsante/menu/campo), trascina 'A1>C3',
scrivi (testo o formula), tasti (invio, canc, esc, tab, ctrl+c ...), zoom ('A1>D6', un nome, oppure 'tutto'), attendi (secondi).
Uscita in finale/: scena_NN.mp4 (16:9), scena_NN.passi.json, scena_NN.fine.png (ultimo schermo), log.txt (se un nome non si trova: elenco dei nomi visibili, l'agente corregge).
DOCUMENTO VERO (2026-12-14): la scena puo' portare "documento" (base64 di un .ods) e "zoom"; "apri": "documento" lo apre (le scene dopo lo ritrovano com'e' stato
lasciato). La griglia delle celle si legge dal file stesso (larghezze e altezze vere). Azioni: salva (Ctrl+S senza riprenderlo, poi rilegge la griglia), foglio: Nome
(dopo aver cliccato la scheda), scritta: testo (etichetta grande in basso a destra). Il documento finito esce in finale/documento.ods."""
import base64, ctypes, json, os, pathlib, re, shutil, subprocess, sys, threading, time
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

from PIL import Image, ImageDraw, ImageFont, ImageGrab
import imageio_ffmpeg
from pywinauto import Desktop, keyboard, mouse
os.makedirs("finale", exist_ok=True)

SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FPS = 30
PIANO = 1.25                 # utente 2026-12-13: 'i passaggi un pochino piu' lenti'
_dormi = time.sleep
time.sleep = lambda s: _dormi(s * PIANO)      # PIANO si legge a ogni pausa: la dimostrazione finale usa 1.0
ARROW = [(0, 0), (0, 25), (6, 19), (11, 29), (15, 27), (10, 17), (18, 17)]
INTERO = (43, 0, 1323, 720)          # mai la barra delle applicazioni nel video
clicks, stop, pausa, vista, griglia = [], threading.Event(), threading.Event(), [INTERO], []
base_vista = [INTERO]
T0 = 0.0
DOC = pathlib.Path("documento.ods").resolve()
FOGLI, FOGLIO, SCRITTE = {}, [None], []      # griglia vera per foglio: (larghezze cm, altezze cm)


FONT_SCRITTA = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 46)


def scrivi_log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); open("finale/log.txt", "a", encoding="utf-8").write(s + "\n")


# ------------------------------------------------------------------ documenti di partenza
NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"')


def xml(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def rif(testo):
    """'E2' -> (colonna 4, riga 1); None se non e' una cella."""
    m = re.fullmatch(r"\s*([A-Za-z]{1,2})([0-9]{1,4})\s*", str(testo))
    if not m:
        return None
    c = 0
    for x in m.group(1).upper():
        c = c * 26 + ord(x) - 64
    return c - 1, int(m.group(2)) - 1


def foglio(path, celle, zoom, colori=None):
    righe = max([r for _, r in celle] + [r for _, r in (colori or {})] + [13]) + 1
    colonne = max([c for c, _ in celle] + [5]) + 1
    stili = "".join('<style:style style:name="k%d" style:family="table-cell"><style:table-cell-properties fo:background-color="%s"/></style:style>' % (i, v)
                    for i, v in enumerate((colori or {}).values()))
    nomi = {k: "k%d" % i for i, k in enumerate(colori or {})}

    def cella(c, r):
        v, st = celle.get((c, r)), nomi.get((c, r), "c")
        if v is None:
            return '<table:table-cell table:style-name="%s"/>' % st
        if re.fullmatch(r"\d+(\.\d+)?%", str(v)):
            return '<table:table-cell table:style-name="pc" office:value-type="percentage" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (float(v[:-1]) / 100, xml(v))
        try:
            return '<table:table-cell table:style-name="%s" office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (st, float(v), xml(v))
        except ValueError:
            return '<table:table-cell table:style-name="%s" office:value-type="string"><text:p>%s</text:p></table:table-cell>' % (st, xml(v))

    tab = "".join('<table:table-row table:style-name="ro">%s</table:table-row>' % "".join(cella(c, r) for c in range(colonne)) for r in range(righe))
    x = ('<?xml version="1.0" encoding="UTF-8"?><office:document %s office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">'
         '<office:settings><config:config-item-set config:name="ooo:view-settings"><config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>'
         '<config:config-item config:name="ViewId" config:type="string">view1</config:config-item><config:config-item config:name="ZoomType" config:type="short">0</config:config-item>'
         '<config:config-item config:name="ZoomValue" config:type="int">%d</config:config-item></config:config-item-map-entry></config:config-item-map-indexed></config:config-item-set></office:settings>'
         '<office:automatic-styles><number:percentage-style style:name="N11"><number:number number:decimal-places="0" number:min-integer-digits="1"/><number:text>%%</number:text></number:percentage-style>'
         '<style:style style:name="pc" style:family="table-cell" style:data-style-name="N11"><style:text-properties fo:font-size="18pt"/></style:style>'
         '<style:style style:name="co" style:family="table-column"><style:table-column-properties style:column-width="3.2cm"/></style:style>'
         '<style:style style:name="ro" style:family="table-row"><style:table-row-properties style:row-height="0.85cm" style:use-optimal-row-height="false"/></style:style>'
         '<style:style style:name="c" style:family="table-cell"><style:text-properties fo:font-size="18pt" fo:language="en" fo:country="US"/></style:style>%s</office:automatic-styles>'
         '<office:body><office:spreadsheet><table:table table:name="Sheet1"><table:table-column table:style-name="co" table:number-columns-repeated="%d" table:default-cell-style-name="c"/>'
         '%s</table:table></office:spreadsheet></office:body></office:document>') % (NS, zoom, stili, colonne, tab)
    open(path, "w", encoding="utf-8").write(x)


def profilo(dirp):
    os.makedirs(os.path.join(dirp, "user"), exist_ok=True)
    item = lambda p, n, v: '<item oor:path="%s"><prop oor:name="%s" oor:op="fuse"><value>%s</value></prop></item>' % (p, n, v)
    x = ('<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
         + item("/org.openoffice.Office.Linguistic/General", "UILocale", "it") + item("/org.openoffice.Setup/L10N", "ooLocale", "it")
         + item("/org.openoffice.Office.Linguistic/General", "IsSpellAuto", "false") + item("/org.openoffice.Setup/L10N", "ooSetupSystemLocale", "it-IT")
         + item("/org.openoffice.Setup/Office", "ooSetupInstCompleted", "true") + item("/org.openoffice.Office.Common/Misc", "FirstRun", "false")
         + item("/org.openoffice.Office.Common/Misc", "ShowTipOfTheDay", "false") + item("/org.openoffice.Office.Common/Misc", "ShowDonation", "false")
         + "</oor:items>")
    open(os.path.join(dirp, "user", "registrymodifications.xcu"), "w", encoding="utf-8").write(x)


def leggi_fogli(f):
    """{foglio: (larghezze delle colonne in cm, altezze delle righe in cm)} dal .ods."""
    import zipfile
    import xml.etree.ElementTree as ET
    T, S = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}", "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
    with zipfile.ZipFile(f) as z:
        radice = ET.fromstring(z.read("content.xml"))
    cm = lambda t: float(re.match(r"[\d.]+", t).group()) * (2.54 if t.endswith("in") else 0.1 if t.endswith("mm") else 1)
    stili = {}
    for st in radice.iter(S + "style"):
        for p in st:
            for k, v in p.attrib.items():
                if k.endswith("}column-width") or k.endswith("}row-height"):
                    stili[st.get(S + "name")] = cm(v)
    out = {}
    for tab in radice.iter(T + "table"):
        col, rig = [], []
        for e in tab.iter(T + "table-column"):
            col += [stili.get(e.get(T + "style-name"), 2.258)] * min(int(e.get(T + "number-columns-repeated", "1")), 60 - len(col))
        for e in tab.iter(T + "table-row"):
            rig += [stili.get(e.get(T + "style-name"), 0.452)] * max(0, min(int(e.get(T + "number-rows-repeated", "1")), 120 - len(rig)))
        out[tab.get(T + "name")] = (col + [2.258] * (60 - len(col)), rig + [0.452] * (120 - len(rig)))
    return out


# ------------------------------------------------------------------ registrazione e mouse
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
        quadro = im.crop(tuple(int(v) for v in box)).resize((1280, 720), Image.LANCZOS)
        for t0s, testo in SCRITTE:                                      # etichetta in basso a destra: entra e sfuma
            a = now - t0s
            if 0 <= a < 3.6:
                k = min(1.0, a / 0.25, (3.6 - a) / 0.5)
                livello = Image.new("RGBA", quadro.size)
                dd = ImageDraw.Draw(livello)
                larg = dd.textlength(testo, font=FONT_SCRITTA)
                x1, y1 = 1252, 648
                dd.rounded_rectangle((x1 - larg - 56, y1 - 92, x1, y1), 22, fill=(18, 24, 44, int(232 * k)), outline=(255, 190, 40, int(255 * k)), width=4)
                dd.text((x1 - 28 - larg / 2, y1 - 46), testo, font=FONT_SCRITTA, fill=(255, 255, 255, int(255 * k)), anchor="mm")
                quadro = Image.alpha_composite(quadro.convert("RGBA"), livello).convert("RGB")
        fr = quadro.tobytes()
        while n <= (now - T0) * FPS:
            enc.stdin.write(fr); n += 1
    enc.stdin.close(); enc.wait()


def move(x, y, dur=0.6):
    x0, y0 = cur(); n = max(8, int(dur * 40))
    for i in range(1, n + 1):
        t = i / n; e = t * t * (3 - 2 * t)
        u.SetCursorPos(int(x0 + (x - x0) * e), int(y0 + (y - y0) * e)); time.sleep(dur / n)
    time.sleep(0.15)


def elementi():
    """(tipo, nome, x, y, sinistra, alto, destra, basso) della finestra davanti e dei suoi menu; il tempo di ricerca non entra nel video."""
    global T0
    t = time.time(); pausa.set(); out = []
    try:
        davanti = u.GetForegroundWindow()
        for w in Desktop(backend="uia").windows():
            try:
                if w.handle != davanti and "SAL" not in w.class_name():
                    continue
                for e in w.descendants()[:1500]:
                    i = e.element_info; r = i.rectangle
                    if r.right > r.left and r.bottom > r.top:
                        out.append((i.control_type, i.name or "", (r.left + r.right) // 2, (r.top + r.bottom) // 2, r.left, r.top, r.right, r.bottom))
            except Exception as ex:
                print("uia", ex)
    finally:
        T0 += time.time() - t; pausa.clear()
    return out


def cerca(nome):
    """Il pulsante / menu / campo con quel nome: prima identico, poi che inizia cosi', poi che lo contiene. 'A|B' = nomi alternativi (italiano|inglese)."""
    els = elementi()
    if re.match(r"(ComboBox|ListItem|Button|CheckBox|Edit):", nome):          # 'ComboBox:Barrato' = solo quel tipo di comando
        tipo, nome = nome.split(":", 1)
        els = [e for e in els if e[0] == tipo]
    for prova in (lambda n, v: n == v, lambda n, v: n.startswith(v), lambda n, v: v in n):
        for alt in nome.split("|"):
            v = alt.strip().lower()
            for e in els:
                if e[1] and e[0] != "Window" and e[2] > 0 and 30 < e[3] < 730 and prova(e[1].strip().lower(), v):
                    scrivi_log("trovato", alt.strip(), e[:4])
                    return e
    visti = sorted({"%s:%s" % (e[0], e[1][:40]) for e in els if e[1]})
    raise RuntimeError("nome non trovato '%s'. Visibili: %s" % (nome, "; ".join(visti)[:9000]))


def rett_cella(c, r):
    if not griglia:
        raise RuntimeError("le celle si usano solo nei fogli di calcolo")
    x0, y0, w, h = griglia[0]
    if FOGLIO[0] in FOGLI:                                # documento vero: w e h sono pixel per cm
        col, rig = FOGLI[FOGLIO[0]]
        xa, ya = x0 + sum(round(v * w) for v in col[:c]), y0 + sum(round(v * h) for v in rig[:r])      # Calc arrotonda ogni colonna e riga ai pixel
        return (xa, ya, xa + round(col[c] * w), ya + round(rig[r] * h))
    return (x0 + c * w, y0 + r * h, x0 + (c + 1) * w, y0 + (r + 1) * h)


def punto(bersaglio):
    riga = re.fullmatch(r"\s*bordo riga (\d+)(?: a ([\d.]+))?\s*", bersaglio)          # il bordo sotto l'intestazione di riga; 'a 2' = dove arriva se e' alta 2 cm
    if riga:
        a = rett_cella(0, int(riga.group(1)) - 1)
        return int(a[0]) - 14, int(a[1] + float(riga.group(2)) * griglia[0][3]) if riga.group(2) else int(a[3]) - 1
    accanto = re.fullmatch(r"\s*(.+?)\s*>>\s*(\d+)\s*", bersaglio)          # 'Gradi >> 40' = 40 pixel a destra di quel nome (il suo campo)
    if accanto:
        e = cerca(accanto.group(1))
        return e[6] + int(accanto.group(2)), e[3]
    if bersaglio.strip().lower().startswith("maniglia "):          # quadratino in basso a destra della cella: si trascina per copiare la formula
        a = rett_cella(*rif(bersaglio.split()[1]))
        return int(a[2]) - 1, int(a[3]) - 1
    cella = rif(bersaglio)
    if cella and griglia:
        a = rett_cella(*cella)
        return int((a[0] + a[2]) / 2), int((a[1] + a[3]) / 2)
    m = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", bersaglio)
    if m:
        return int(m.group(1)), int(m.group(2))
    e = cerca(bersaglio)
    return e[2], e[3]


def inquadra(box, margine=1.25):
    """Allarga il riquadro a 16:9 (con un margine) restando nello schermo."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = max((x1 - x0) * margine, (y1 - y0) * margine * 16 / 9, 520)
    w = min(w, 1280); h = w * 9 / 16
    x = min(max(cx - w / 2, 0), 1366 - w); y = min(max(cy - h / 2, 0), 720 - h)
    return (x, y, x + w, y + h)


TASTI = {"invio": "{ENTER}", "canc": "{DELETE}", "esc": "{ESC}", "tab": "{TAB}", "backspace": "{BACKSPACE}", "su": "{UP}", "giu": "{DOWN}",
         "sinistra": "{LEFT}", "destra": "{RIGHT}", "inizio": "{HOME}", "fine": "{END}", "f2": "{F2}", "f4": "{F4}", "f11": "{F11}"}


def letterale(s):
    return re.sub(r"([+^%~(){}\[\]])", r"{\1}", s)


def tasto(v):
    v, _, volte = v.partition(" x")                     # 'maiusc+sinistra x13' = ripetuto
    *mod, k = [x.strip().lower() for x in v.split("+")]
    return ("".join({"ctrl": "^", "alt": "%", "maiusc": "+", "shift": "+"}[m] for m in mod) + TASTI.get(k, letterale(k)), int(volte or 1))


def esegui(a, v):
    if a == "dati":
        return
    if a in ("clicca", "doppio", "destro", "indica"):
        x, y = punto(v); move(x, y, 0.8)
        if a == "indica":
            clicks.append((time.time(), x, y)); time.sleep(0.9)
            return
        clicks.append((time.time(), x, y))
        {"clicca": mouse.click, "doppio": mouse.double_click, "destro": mouse.right_click}[a](coords=(x, y)); time.sleep(0.8)
    elif a == "trascina":
        da, _, al = v.partition(">")
        x0, y0 = punto(da); x1, y1 = punto(al)
        if da.strip().lower().startswith("maniglia ") and rif(al):
            y1 = int(rett_cella(*rif(al))[3]) - 4
        move(x0, y0); mouse.press(coords=(x0, y0)); move(x1, y1, 1.0); mouse.release(coords=(x1, y1)); time.sleep(0.6)
    elif a == "scrivi":
        for c in v:
            keyboard.send_keys(letterale(c), with_spaces=True); time.sleep(0.09 if len(v) <= 40 else 0.035)
        time.sleep(0.6)
    elif a == "tasti":
        sequenza, volte = tasto(v)
        for _ in range(volte):
            keyboard.send_keys(sequenza); time.sleep(0.1 if volte > 1 else 0.8)
        time.sleep(0.6)
    elif a == "apri":
        passa(v)
    elif a == "scritta":
        SCRITTE.append((time.time(), v))
    elif a == "foglio":
        FOGLIO[0] = v.strip(); time.sleep(0.3)
    elif a == "salva":
        global T0
        t = time.time(); pausa.set()
        try:
            keyboard.send_keys("^s"); _dormi(3.0)
            FOGLI.update(leggi_fogli(DOC))
        finally:
            T0 += time.time() - t; pausa.clear()
    elif a == "zoom":
        if v.strip().lower() == "tutto":
            vista[0] = base_vista[0]
        elif ">" in v:
            da, _, al = v.partition(">")
            if rif(da):
                a0, a1 = rett_cella(*rif(da)), rett_cella(*rif(al))
                vista[0] = inquadra((a0[0], a0[1], a1[2], a1[3]))
            else:                                       # due punti 'x,y>x,y'
                vista[0] = inquadra(punto(da) + punto(al), 1.0)
        else:
            e = cerca(v); vista[0] = inquadra(e[4:8])
        time.sleep(1.0)
    elif a == "attendi":
        time.sleep(float(v.replace(",", ".")))
    else:
        raise RuntimeError("azione sconosciuta: " + a)


# ------------------------------------------------------------------ apertura
def chiudi_avvisi():
    for titolo in ("System Properties", "Performance Options"):
        h = u.FindWindowW(None, titolo)
        if h:
            u.PostMessageW(h, 0x10, 0, 0); scrivi_log("chiuso", titolo); time.sleep(0.8)


def chiudi_tutto():
    subprocess.run("taskkill /F /IM soffice.bin /IM soffice.exe /IM msedge.exe", shell=True, capture_output=True); time.sleep(5)


def lancia_office(work, argomenti, attesa=25):
    profilo(str(work / "profile"))
    subprocess.Popen([SOFFICE, "-env:UserInstallation=" + (work / "profile").as_uri(), "--nologo", "--norestore"] + argomenti)
    time.sleep(attesa)
    u.ShowWindow(u.GetForegroundWindow(), 3); time.sleep(2); chiudi_avvisi()


def calibra(work, zoom):
    """Dove stanno le celle sullo schermo: un foglio di prova uguale con A1 e B2 colorate (non registrato)."""
    f = work / "calibra.fods"
    foglio(str(f), {}, zoom, {(0, 0): "#ff00ff", (1, 1): "#00ffff"})
    lancia_office(work, ["--calc", str(f)])
    keyboard.send_keys("{RIGHT 4}{DOWN 3}"); time.sleep(1.5)
    im = ImageGrab.grab().convert("RGB")
    import numpy as np
    px = np.asarray(im).astype(int)

    def box(col):
        ys, xs = np.nonzero((np.abs(px - col).sum(2) < 40))
        if len(xs) < 200:
            raise RuntimeError("calibrazione delle celle non riuscita")
        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    a, b = box((255, 0, 255)), box((0, 255, 255))
    griglia[:] = [(float(a[0]), float(a[1]), float(b[0] - a[0]), float(b[1] - a[1]))]
    scrivi_log("griglia", griglia[0])
    subprocess.run("taskkill /F /IM soffice.bin /IM soffice.exe", shell=True, capture_output=True); time.sleep(5)


APERTE = {}          # nome -> (finestra, griglia, inquadratura): i programmi di una scena si aprono TUTTI prima di registrare


def passa(cosa):
    h, g, b = APERTE[cosa.strip().lower()]
    for altro, _, _ in APERTE.values():
        if altro != h:
            u.ShowWindow(altro, 6)
    u.ShowWindow(h, 6); u.ShowWindow(h, 3); u.SetForegroundWindow(h); time.sleep(1.2)
    griglia[:] = g; base_vista[0] = b; vista[0] = b


def prepara_calc(s, work, dati):
    celle, formule = {}, {}
    for pezzo in re.split(r"[;,]\s*(?=[A-Za-z]{1,2}[0-9]{1,4}\s*=)", dati):
        k, _, v = pezzo.partition("=")
        if rif(k):
            (formule if v.strip().startswith("=") else celle)[rif(k)] = v.strip()
    usate = [rif(x) for p in s["passi"] for a in p if a["a"] not in ("scrivi", "dati") for x in re.findall(r"\b[A-Z]{1,2}[0-9]{1,2}\b", a["v"])]
    tutte = list(celle) + list(formule) + [x for x in usate if x]
    righe = max([r for _, r in tutte] + [0]) + 1
    colonne = max([c for c, _ in tutte] + [4]) + 1
    zoom = min(170 if righe <= 7 else 130 if righe <= 11 else 100, max(80, int(1250 / (colonne * 1.21))))
    calibra(work, zoom)
    f = work / "scena.fods"
    foglio(str(f), celle, zoom)
    lancia_office(work, ["--calc", str(f)])
    keyboard.send_keys("{F10}{ESC}"); time.sleep(1); keyboard.send_keys("^{HOME}"); time.sleep(0.5)
    for k, v in formule.items():                  # le formule gia' presenti si digitano PRIMA di registrare
        a = rett_cella(*k)
        mouse.click(coords=(int((a[0] + a[2]) / 2), int((a[1] + a[3]) / 2))); time.sleep(0.3)
        keyboard.send_keys(letterale(v) + "{ENTER}", with_spaces=True); time.sleep(0.4)
    keyboard.send_keys("^{HOME}"); time.sleep(0.4)
    x0, y0, w, h = griglia[0]
    return inquadra((0, max(0, y0 - 110), x0 + colonne * w, y0 + min(12, max(righe + 1, 8)) * h), 1.04)


def prepara_documento(s, work):
    zoom = int(s.get("zoom") or 130)
    if s.get("documento"):
        DOC.write_bytes(base64.b64decode(s["documento"]))
    (DOC.parent / (".~lock." + DOC.name + "#")).unlink(missing_ok=True)      # la scena prima e' stata chiusa di forza: il blocco resta
    calibra(work, zoom)
    x0, y0, w, h = griglia[0]
    griglia[:] = [(x0, y0, w / 3.2, h / 0.85)]
    FOGLI.clear(); FOGLI.update(leggi_fogli(DOC))
    FOGLIO[0] = s.get("foglio") or next(iter(FOGLI))
    lancia_office(work, ["--calc", str(DOC)])
    global PIANO
    PIANO = 0.75
    return (0, 0, 1280, 720)                              # il foglio parte dal bordo sinistro: non si taglia la colonna A


def apri_uno(cosa, s, work, dati):
    griglia[:] = []
    FOGLIO[0] = None
    if cosa == "documento":
        b = prepara_documento(s, work)
    elif cosa.startswith("http"):
        subprocess.Popen([EDGE, "--app=" + cosa, "--no-first-run", "--disable-notifications", "--force-renderer-accessibility", "--user-data-dir=" + str(work / "edge"), "--start-maximized"])
        time.sleep(20); b = INTERO
    elif cosa == "calc":
        b = prepara_calc(s, work, dati)
    else:
        f = work / "scena.txt"
        f.write_text(dati, encoding="utf-8-sig")
        lancia_office(work, (["--writer", str(f)] if dati else ["--writer"]) if cosa == "writer" else ["--" + cosa])
        b = INTERO
    u.ShowWindow(u.GetForegroundWindow(), 3); time.sleep(1)
    elementi(); time.sleep(2); elementi()                       # sveglia l'accessibilita': senza, i menu non si trovano
    APERTE[cosa] = (u.GetForegroundWindow(), list(griglia), b)


def apri(s, work):
    """Apre cio' che serve alla scena (anche piu' programmi: comando 'apri') e lascia davanti il primo."""
    APERTE.clear()
    primo = (s.get("apri") or "calc").strip().lower()
    altri = [x["v"].strip().lower() for p in s["passi"] for x in p if x["a"] == "apri"]
    dati = " ; ".join(x["v"] for p in s["passi"] for x in p if x["a"] == "dati")
    subprocess.run('powershell -c "(New-Object -ComObject Shell.Application).MinimizeAll()"', shell=True)
    for cosa in [primo] + [c for c in dict.fromkeys(altri) if c != primo]:
        apri_uno(cosa, s, work, dati)
    passa(primo)


def scena(s):
    global T0
    n = s["scena"]; passi = s["passi"]
    work = pathlib.Path("work%02d" % n).resolve(); work.mkdir(exist_ok=True)
    tempi = {}
    try:
        apri(s, work)
    except Exception as ex:
        scrivi_log("AZIONE NON RIUSCITA scena %d (apertura): %s" % (n, ex)); chiudi_tutto()
        return
    if (s.get("apri") or "") == "documento":
        keyboard.send_keys("^{HOME}"); time.sleep(0.6)          # tutte le scene partono uguali: cella A1 e freccia nello stesso punto
    u.SetCursorPos(600, 500); clicks.clear(); stop.clear(); SCRITTE.clear()
    if passi:                                   # zoom scritti prima della prima azione: la finestra PARTE gia' ingrandita
        for x in [x for x in passi[0] if x["a"] != "dati"]:
            if x["a"] != "zoom":
                break
            try:
                esegui("zoom", x["v"]); passi[0].remove(x)
            except Exception as ex:
                scrivi_log("zoom iniziale non riuscito:", ex)
                break
    T0 = time.time(); th = threading.Thread(target=registratore, args=("finale/scena_%02d.mp4" % n,)); th.start()
    try:
        time.sleep(0.8)
        for i, passo in enumerate(passi, 1):
            tempi[str(i)] = round(time.time() - T0, 2); scrivi_log("scena", n, "passo", i, [x["a"] + ":" + x["v"] for x in passo])
            for x in passo:
                esegui(x["a"], x["v"])
        if (s.get("apri") or "") == "documento":
            keyboard.send_keys("^{HOME}"); move(600, 500)      # e finiscono nello stesso punto
        time.sleep(1.2)
    except Exception as ex:
        scrivi_log("AZIONE NON RIUSCITA scena %d: %s" % (n, ex))
    finally:
        durata = round(time.time() - T0, 2); stop.set(); th.join()
        ImageGrab.grab().save("finale/scena_%02d.fine.png" % n)
        chiudi_tutto()
        if DOC.exists():
            shutil.copy(DOC, "finale/documento.ods")
            shutil.copy(DOC, "finale/scena_%02d.ods" % n)      # per rifare solo da una scena in poi
    json.dump({"durata": durata, "passi": tempi, "dubbi": []}, open("finale/scena_%02d.passi.json" % n, "w"))


for s in json.loads(base64.b64decode(os.environ["AZIONI"])):
    scena(s)
