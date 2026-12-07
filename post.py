# -*- coding: utf-8 -*-
"""
post.py - dalla registrazione grezza di Windows (demo.mp4) + il registro degli eventi (eventi.csv) produce il video finale:
  - allinea tutto col lampo bianco ("ciak") del primo secondo;
  - disegna la freccia del mouse (che la registrazione di Windows su GitHub non riprende) e un cerchio animato sui clic
    (sinistro = giallo, destro = arancio);
  - zoom morbido sulla parte di cui si parla (eventi "zoom"), con ritorno a tutto schermo.
Uso:  py -3.14 post.py <cartella con demo.mp4 e eventi.csv> [uscita.mp4]
"""
import os, sys, subprocess, bisect, json
import numpy as np
import cv2

OUT_W, OUT_H, FPS = 1920, 1080, 30
DUR_ZOOM_MS = 700
LATENZA_MS = 150                  # Windows reagge a mouse e clic circa 0,15-0,2 s dopo: la freccia si disegna con lo stesso ritardo
FRECCIA = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]
_QUI = os.path.dirname(os.path.abspath(__file__))
FF = None
for p in (os.path.join(_QUI, "..", "..", "bin", "ffmpeg.exe"), r"C:\SunriseTools\MontaggioVideo\bin\ffmpeg.exe"):
    if os.path.exists(p):
        FF = os.path.abspath(p)
        break
FF = FF or "ffmpeg"
_NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def leggi_eventi(percorso):
    ev = {"p": [], "clic": [], "zoom": [], "scene": [], "stop": [], "passi": [], "ciak": None, "fine": None, "schermo": None}
    for riga in open(percorso, encoding="ascii"):
        v = riga.strip().split(",")
        if len(v) < 5:
            continue
        ms, tipo, a, b, c = int(v[0]), v[1], int(v[2]), int(v[3]), int(v[4])
        if tipo == "p":
            ev["p"].append((ms, a, b))
        elif tipo == "clic":
            ev["clic"].append((ms, a, b, c))
        elif tipo == "zoom":
            ev["zoom"].append((ms, a, b, c))
        elif tipo == "passo":
            ev["passi"].append((ms, a))
        elif tipo == "stop":                    # fine di una scena: la pulizia dello schermo che segue non ne fa parte
            ev["stop"].append(ms)
        elif tipo == "scena":
            ev["scene"].append((ms, a))
        elif tipo in ("ciak", "fine"):
            ev[tipo] = ms
        elif tipo == "schermo":
            ev["schermo"] = (a, b)
    return ev


def _liscia(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def camera(ev_zoom, te, W, H):
    """(cx, cy, w) della telecamera all'istante te (ms): transizione morbida verso ogni nuovo obiettivo, partendo da dove la camera si trova."""
    inizio = bersaglio = (W / 2.0, H / 2.0, float(W))
    t0 = -1e18
    for ms, cx, cy, w in ev_zoom:
        if ms > te:
            break
        e = _liscia((ms - t0) / DUR_ZOOM_MS)
        inizio = tuple(inizio[i] + (bersaglio[i] - inizio[i]) * e for i in range(3))
        bersaglio, t0 = (float(cx), float(cy), float(w)), ms
    e = _liscia((te - t0) / DUR_ZOOM_MS)
    return tuple(inizio[i] + (bersaglio[i] - inizio[i]) * e for i in range(3))


def inquadratura(ev_zoom, te, W, H, pos, margine=70):
    """(x0, y0, w, h, seguito): rettangolo ripreso all'istante te. Se la freccia uscirebbe dall'inquadratura, la telecamera si sposta il minimo per tenerla dentro.
    'seguito' = True quando e' stato necessario (utile al controllo: troppi inseguimenti = zoom da sistemare nello script)."""
    cx, cy, w = camera(ev_zoom, te, W, H)
    w = min(max(w, W * 0.3), float(W)); h = w * H / W
    x0 = min(max(cx - w / 2, 0), W - w); y0 = min(max(cy - h / 2, 0), H - h)
    seguito = False
    if pos is not None and w < W - 1:
        m = min(margine, w * 0.1); px, py = pos; nx, ny = x0, y0
        if px < x0 + m: nx = px - m
        elif px > x0 + w - m: nx = px - w + m
        if py < y0 + m: ny = py - m
        elif py > y0 + h - m: ny = py - h + m
        nx = min(max(nx, 0), W - w); ny = min(max(ny, 0), H - h)
        seguito = (abs(nx - x0) > 1 or abs(ny - y0) > 1)
        x0, y0 = nx, ny
    return x0, y0, w, h, seguito


def posizione(ps, xs, te):
    if not ps:
        return None
    i = bisect.bisect_right(xs, te)
    if i == 0:
        return ps[0][1], ps[0][2]
    if i >= len(ps):
        return ps[-1][1], ps[-1][2]
    (m0, x0, y0), (m1, x1, y1) = ps[i - 1], ps[i]
    f = (te - m0) / float(max(1, m1 - m0))
    return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f


def disegna_freccia(fr, x, y, s):
    pts = np.array([[x + px * s, y + py * s] for px, py in FRECCIA], np.float32)
    p = (pts * 16).astype(np.int32)
    cv2.fillPoly(fr, [p], (255, 255, 255), cv2.LINE_AA, 4)
    cv2.polylines(fr, [p], True, (0, 0, 0), max(2, int(s * 0.9)), cv2.LINE_AA, 4)


def disegna_cerchi(fr, clic, te, s):
    for ms, x, y, tasto in clic:
        eta = te - ms
        if 0 <= eta <= 550:
            f = eta / 550.0
            sovra = fr.copy()
            colore = (0, 140, 255) if tasto else (0, 215, 255)           # BGR: arancio / giallo
            cv2.circle(sovra, (int(x), int(y)), int((10 + 52 * _liscia(f)) * s), colore, max(3, int(5 * s)), cv2.LINE_AA)
            alfa = 0.85 * (1 - f)
            cv2.addWeighted(sovra, alfa, fr, 1 - alfa, 0, fr)


def elabora(cartella, uscita=None, log=print):
    video = os.path.join(cartella, "demo.mp4")
    ev = leggi_eventi(os.path.join(cartella, "eventi.csv"))
    uscita = uscita or os.path.join(cartella, "demo_finale.mp4")
    cap = cv2.VideoCapture(video)
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    s = (ev["schermo"] or (W, H))[0] / 1920.0 * 1.5
    ps = sorted(ev["p"]); xs = [p[0] for p in ps]
    log("video %dx%d, eventi: %d posizioni, %d clic, %d zoom" % (W, H, len(ps), len(ev["clic"]), len(ev["zoom"])))
    leggi = subprocess.Popen([FF, "-v", "error", "-i", video, "-vf", "fps=%d" % FPS, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             stdout=subprocess.PIPE, **_NOWIN)
    scrivi = subprocess.Popen([FF, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (OUT_W, OUT_H), "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", uscita],
                              stdin=subprocess.PIPE, **_NOWIN)
    n_byte = W * H * 3
    i, t_flash, scritti = 0, None, 0
    while True:
        buf = leggi.stdout.read(n_byte)
        if len(buf) < n_byte:
            break
        fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
        tv = i / float(FPS); i += 1
        if t_flash is None:
            if fr[::8, ::8].mean() > 235:
                t_flash = tv
                log("lampo (ciak) al secondo %.2f del video" % t_flash)
            elif tv > 20:
                raise RuntimeError("lampo di sincronizzazione non trovato nei primi 20 secondi")
            continue
        te = ev["ciak"] + (tv - t_flash) * 1000.0
        tm = te - LATENZA_MS                          # istante del mouse (con il ritardo di Windows)
        if tv < t_flash + 1.3:
            continue                                   # il lampo e la pausa dopo non servono
        if ev["fine"] and te > ev["fine"]:
            break
        pos = posizione(ps, xs, tm)
        disegna_cerchi(fr, ev["clic"], tm, s)
        if pos:
            disegna_freccia(fr, pos[0], pos[1], s)
        x0, y0, w, h, _ = inquadratura(ev["zoom"], te, W, H, pos)
        k = OUT_W / w
        M = np.float32([[k, 0, -x0 * k], [0, k, -y0 * k]])
        out = cv2.warpAffine(fr, M, (OUT_W, OUT_H), flags=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
        scrivi.stdin.write(out.tobytes()); scritti += 1
    scrivi.stdin.close(); scrivi.wait(); leggi.stdout.close(); leggi.kill()
    log("scritto %s (%d fotogrammi, %.1f s)" % (uscita, scritti, scritti / float(FPS)))
    return uscita


def dividi(cartella, finale, log=print):
    """Taglia il video finale in una clip per scena (marcatori "scena" del registro): scena_06.mp4, scena_09.mp4, ... accanto al finale."""
    ev = leggi_eventi(os.path.join(cartella, "eventi.csv"))
    sc = sorted(ev["scene"])
    if not sc or ev["ciak"] is None:
        return []
    t0 = ev["ciak"] + 1300                                  # il finale parte 1,3 s dopo il lampo
    out = []
    for i, (ms, n) in enumerate(sc):
        fine_ms = sc[i + 1][0] if i + 1 < len(sc) else (ev["fine"] or ms + 20000)
        fine_ms = min([x for x in ev["stop"] if ms < x < fine_ms] or [fine_ms])
        ini, dur = max(0.0, (ms - t0) / 1000.0 - 0.3), (fine_ms - ms) / 1000.0 + 0.3
        f = os.path.join(os.path.dirname(os.path.abspath(finale)), "scena_%02d.mp4" % n)
        subprocess.run([FF, "-y", "-v", "error", "-ss", "%.2f" % ini, "-t", "%.2f" % dur, "-i", finale, "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", f], **_NOWIN)
        passi = {str(k): round((m_ - t0) / 1000.0 - ini, 2) for m_, k in sorted(ev["passi"]) if ms <= m_ < fine_ms}
        json.dump({"durata": round(dur, 2), "passi": passi}, open(f[:-4] + ".passi.json", "w"))
        log("scena %d: %.1f s -> %s, passi %s" % (n, dur, f, passi)); out.append(f)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    fin = elabora(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    dividi(sys.argv[1], fin)
