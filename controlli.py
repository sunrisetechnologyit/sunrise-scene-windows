# -*- coding: utf-8 -*-
"""
controlli.py - verifiche automatiche su una registrazione di Windows (cloud o PC), cosi' non serve guardare i fotogrammi a mano.
Legge <cartella>\\demo.mp4, eventi.csv, log.txt e <cartella>\\demo_finale.mp4 e scrive rapporto.md + tabella.jpg.
Controlli: lampo di sincronia; avvisi di Windows rimasti aperti o finestre estranee; freccia sempre dentro l'inquadratura dello zoom;
ritardo fra clic e reazione di Windows; fotogrammi neri; durata. Uso:  python controlli.py <cartella> [cartella_uscita]
"""
import os, re, sys, subprocess, statistics
import numpy as np
import post

NOTE_OK, NOTE_KO = "OK", "ATTENZIONE"
FINESTRE_NOTE = ("Shell_TrayWnd", "Program Manager", "hosted-compute-agent", "Progman")


def lampo_e_ritardi(video, ev):
    """(secondo del lampo, [ritardi clic->reazione in secondi]) con la stessa pipeline di post.py (30 fps costanti)."""
    p = subprocess.Popen([post.FF, "-v", "error", "-i", video, "-vf", "fps=30,scale=480:270", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    fr = []
    while True:
        b = p.stdout.read(480 * 270)
        if len(b) < 480 * 270:
            break
        fr.append(np.frombuffer(b, np.uint8).astype(np.float32).reshape(270, 480))
    fr = np.array(fr)
    d = np.abs(np.diff(fr, axis=0)).mean((1, 2))
    lampo = next((i / 30.0 for i, f in enumerate(fr) if f.mean() > 235), None)
    ritardi = []
    if lampo is not None:
        for ms, x, y, b in ev["clic"]:
            if ms < ev["ciak"]:
                continue                                    # riscaldamento
            t = lampo + (ms - ev["ciak"]) / 1000.0
            i0 = int(t * 30)
            seg = d[max(0, i0 - 6):i0 + 60]
            c = [(j + max(0, i0 - 6)) / 30.0 for j, v in enumerate(seg) if v > 0.5 and (j + max(0, i0 - 6)) / 30.0 >= t - 0.03]
            if c:
                ritardi.append(c[0] - t)
    return lampo, ritardi


def freccia_dentro(ev, W, H):
    """(% di tempo con la freccia dentro l'inquadratura, % di tempo in cui la telecamera ha dovuto inseguirla, secondi dell'inseguimento).
    Simulazione sugli eventi, senza decodificare il video."""
    ps = sorted(ev["p"]); xs = [p[0] for p in ps]
    dentro = seguito = tot = 0
    secondi = []
    te = ev["ciak"] + 1300
    while te < (ev["fine"] or te):
        pos = post.posizione(ps, xs, te - post.LATENZA_MS)
        x0, y0, w, h, seg = post.inquadratura(ev["zoom"], te, W, H, pos)
        ok = pos is not None and x0 + 5 <= pos[0] <= x0 + w - 5 and y0 + 5 <= pos[1] <= y0 + h - 5
        tot += 1; dentro += 1 if ok else 0; seguito += 1 if seg else 0
        if seg:
            secondi.append((te - ev["ciak"]) / 1000.0)
        te += 100
    return 100.0 * dentro / max(1, tot), 100.0 * seguito / max(1, tot), secondi


def main(cartella, uscita=None):
    uscita = uscita or cartella
    os.makedirs(uscita, exist_ok=True)
    ev = post.leggi_eventi(os.path.join(cartella, "eventi.csv"))
    W, H = ev["schermo"] or (1920, 1080)
    righe, problemi = [], 0

    def esito(ok, testo):
        nonlocal problemi
        righe.append("- **%s** %s" % (NOTE_OK if ok else NOTE_KO, testo))
        problemi += 0 if ok else 1

    log = open(os.path.join(cartella, "log.txt"), encoding="utf-8-sig").read() if os.path.exists(os.path.join(cartella, "log.txt")) else ""
    lampo, ritardi = lampo_e_ritardi(os.path.join(cartella, "demo.mp4"), ev)
    esito(lampo is not None, "lampo di sincronia trovato al secondo %s" % ("%.2f" % lampo if lampo is not None else "(NON trovato)"))
    aperti = re.findall(r"Avviso '([^']+)' ancora aperto", log)
    esito(not aperti, "avvisi di Windows: %s" % ("tutti chiusi" if not aperti else "rimasti aperti: " + ", ".join(aperti)))
    estranee = [f for f in re.findall(r"finestra: '([^']*)' classe (\S+)", log) if f[1] not in FINESTRE_NOTE and "Shell_TrayWnd" not in f[1] and f[1] != "Progman"]
    estranee = [e for e in estranee if "CASCADIA" not in e[1]]
    esito(not estranee, "finestre estranee prima della registrazione: %s" % ("nessuna" if not estranee else "; ".join("%s (%s)" % e for e in estranee)))
    perc, insegue, sec_ins = freccia_dentro(ev, W, H)
    esito(perc >= 99.0, "freccia dentro l'inquadratura nel %.1f%% del tempo" % perc)
    esito(insegue <= 8.0, "la telecamera ha dovuto inseguire la freccia nel %.1f%% del tempo%s" % (insegue, "" if insegue <= 8 else " (zoom da correggere intorno ai secondi: %s)" % ", ".join("%.0f" % x for x in sec_ins[::6][:8])))
    if ritardi:
        med, mx = statistics.median(ritardi), max(ritardi)
        esito(med <= 0.45 and mx <= 1.0, "ritardo clic->reazione di Windows: mediana %.2f s, massimo %.2f s (%d clic misurati)" % (med, mx, len(ritardi)))
    finale = os.path.join(uscita, "demo_finale.mp4")
    if not os.path.exists(finale):
        finale = os.path.join(cartella, "demo_finale.mp4")
    if os.path.exists(finale):
        r = subprocess.run([post.FF, "-i", finale, "-vf", "blackdetect=d=0.4:pic_th=0.98", "-an", "-f", "null", "-"], capture_output=True, text=True)
        neri = re.findall(r"black_start:([\d.]+)", r.stderr)
        esito(not neri, "fotogrammi neri: %s" % ("nessuno" if not neri else "da %s s" % ", ".join(neri[:5])))
        dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
        if dur:
            sec = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
            esito(20 <= sec <= 240, "durata del video finale: %.1f s" % sec)
        subprocess.run([post.FF, "-y", "-v", "error", "-i", finale, "-vf", "fps=1/6,scale=640:-1,tile=3x5", "-frames:v", "1", os.path.join(uscita, "tabella.jpg")])
    else:
        esito(False, "demo_finale.mp4 non trovato")
    testo = "# Rapporto della registrazione\n\n" + "\n".join(righe) + "\n\n**Esito: %s**\n" % ("tutto a posto" if not problemi else "%d controlli da guardare" % problemi)
    open(os.path.join(uscita, "rapporto.md"), "w", encoding="utf-8").write(testo)
    print(testo)
    return problemi


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(1 if main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None) else 0)
