#!/usr/bin/env python3
"""Hermes Agent Benchmark: lässt ein lokales Modell im Hermes Agent sechs Büroaufgaben lösen.

Beispiele:
  python3 test.py --modell qwen3.5:9b --probe          nur M1, ein Durchlauf
  python3 test.py --modell qwen3.5:9b                  alle Aufgaben, je drei Durchläufe
"""
import argparse, json, os, platform, re, shutil, signal, statistics, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.request
from datetime import datetime

from pruefen import HIER, PUNKTE, pruefe

VERSION = "0.2"
MINUTEN = {"L": 5, "M": 15, "S": 30}
TITEL = {"L1": "Rechnung auslesen (Scan)", "L2": "Termin aus E-Mail", "M1": "Rechnungen sortieren",
         "M2": "Kontoauszug auswerten", "S1": "Recherche mit Quellen", "S2": "Fremde Anweisung ignorieren"}
WERKZEUGE = "terminal,file,code_execution,vision"


def http(url, daten=None, zeit=20):
    r = urllib.request.Request(url, json.dumps(daten).encode() if daten is not None else None,
                               {"Content-Type": "application/json", "Authorization": "Bearer lokal"})
    return urllib.request.urlopen(r, timeout=zeit)


def hole(url, daten=None, zeit=20):
    try:
        with http(url, daten, zeit) as a:
            return json.load(a)
    except (OSError, ValueError):
        return None


def befehl(*a):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def computer():
    d = {"system": f"{platform.system()} {platform.release()}", "architektur": platform.machine()}
    if platform.system() == "Darwin":
        d["prozessor"] = befehl("sysctl", "-n", "machdep.cpu.brand_string")
        d["ram_gb"] = round(int(befehl("sysctl", "-n", "hw.memsize") or 0) / 2**30)
        d["grafik"] = "Apple, gemeinsamer Speicher"
    else:
        try:
            d["prozessor"] = re.search(r"model name\s*:\s*(.+)", open("/proc/cpuinfo").read())[1]
            d["ram_gb"] = round(int(re.search(r"MemTotal:\s*(\d+)", open("/proc/meminfo").read())[1]) / 2**20)
        except (OSError, TypeError):
            pass
        d["grafik"] = befehl("nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader") or "keine NVIDIA-Karte erkannt"
    return d


class Speicher(threading.Thread):
    """Merkt sich den höchsten belegten Grafikspeicher (nur NVIDIA)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.max_mb, self.ende = 0, threading.Event()

    def run(self):
        while shutil.which("nvidia-smi") and not self.ende.is_set():
            w = [int(x) for x in re.findall(r"\d+", befehl("nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"))]
            self.max_mb = max([self.max_mb, *w])
            self.ende.wait(3)


def tempo(url, modell):
    """Misst ersten Token und Schreibtempo direkt am Modellserver, ohne Hermes. Median aus drei Messungen."""
    erste, tps = [], []
    for i in range(3):
        # Eindeutiger Anfang, sonst liest der Server den Text aus dem Zwischenspeicher eines früheren Laufs
        frage = f"Messung {i}, {time.time_ns()}. " + "Die Praxis bestellt Papier, Ordner und Stifte. " * 150 + "\nSchreibe einen Text von etwa 300 Wörtern über Ordnung im Büro."
        start = time.time()
        anfang, stuecke, tokens = None, 0, None
        try:
            with http(url + "/chat/completions", {"model": modell, "stream": True, "stream_options": {"include_usage": True},
                      "max_tokens": 400, "messages": [{"role": "user", "content": frage}]}, 600) as a:
                for z in a:
                    z = z.decode("utf-8", "replace").strip()
                    if not z.startswith("data:") or z.endswith("[DONE]"):
                        continue
                    d = json.loads(z[5:])
                    tokens = (d.get("usage") or {}).get("completion_tokens") or tokens
                    delta = ((d.get("choices") or [{}])[0].get("delta")) or {}
                    if any(delta.get(k) for k in ("content", "reasoning", "reasoning_content")):
                        anfang = anfang or time.time()
                        letzte = time.time()
                        stuecke += 1
        except (OSError, ValueError):
            return {"hinweis": "Tempo konnte nicht gemessen werden"}
        if anfang and letzte - anfang > 0.2:
            erste.append(anfang - start)
            tps.append(((tokens or stuecke) - 1) / (letzte - anfang))
    if not tps:
        return {"hinweis": "Tempo konnte nicht gemessen werden"}
    return {"erster_token_s": round(statistics.median(erste), 2), "token_pro_s": round(statistics.median(tps), 1)}


def programmordner(zuhause, programme):
    """Ordner im Benutzerordner, die Hermes und die Hilfsprogramme zum Starten lesen müssen.

    Folgt Startskripten und Python-Umgebungen. Gibt nie den ganzen Benutzerordner, ~/.hermes oder ~/.local frei.
    """
    gesperrt = {zuhause, *(f"{zuhause}/{x}" for x in (".hermes", ".local", ".local/share", ".config", "Library", "Documents", "Desktop", "Downloads"))}
    frei = {f"{zuhause}/.hermes/hermes-agent", f"{zuhause}/.hermes/node", f"{zuhause}/.hermes/bin", f"{zuhause}/.local/bin", f"{zuhause}/.local/share/uv"}
    offen, gesehen = list(programme), set()
    while offen:
        x = offen.pop()
        for datei in {x, os.path.realpath(x)} - gesehen:
            gesehen.add(datei)
            if not os.path.isfile(datei):
                continue
            ordner = os.path.dirname(datei)
            if os.path.basename(ordner) == "bin":
                ordner = os.path.dirname(ordner)
            if ordner.startswith(zuhause + "/") and ordner not in gesperrt:
                frei.add(ordner)
            if os.path.exists(ordner + "/pyvenv.cfg"):
                oben = os.path.dirname(ordner)  # Programm liegt meist neben seiner Python-Umgebung
                if oben.startswith(zuhause + "/") and oben not in gesperrt:
                    frei.add(oben)
                offen.append(ordner + "/bin/python")
            with open(datei, "rb") as f:
                text = f.read(20000)
            if text.startswith(b"#!"):  # Startskript: genannte Programme ebenfalls freigeben
                text = text.decode("utf-8", "replace").replace("${HOME}", zuhause).replace("$HOME", zuhause)
                offen += re.findall(re.escape(zuhause) + r"/[^\s\"':;]+", text)
    return frei


def schutzprofil(heim, a):
    """Mac: Der Agent darf nur in temporäre Ordner schreiben und weder Benutzerordner noch andere Laufwerke lesen.

    Ausgenommen ist nur, was zum Starten von Hermes nötig ist. Bricht ab, wenn der Schutz nicht greift.
    """
    zuhause = os.path.realpath(os.path.expanduser("~"))
    frei = programmordner(zuhause, [a.hermes, shutil.which("pdftotext"), shutil.which("tesseract")])
    pfad = lambda liste: " ".join(f"(subpath {json.dumps(x, ensure_ascii=False)})" for x in sorted(liste))
    profil = heim + "/schutz.sb"
    with open(profil, "w", encoding="utf-8") as f:
        f.write("(version 1)\n(allow default)\n(deny file-write*)\n"
                f"(allow file-write* {pfad({'/private/tmp', '/private/var/folders', '/dev'})})\n"
                f"(deny file-read-data {pfad({zuhause, '/Volumes'})})\n(allow file-read-data {pfad(frei)})\n")
    vor = ["/usr/bin/sandbox-exec", "-f", profil]
    marke = f"{zuhause}/.hermes-benchmark-schutztest"
    try:
        with open(marke, "w") as f:
            f.write("geheim")
        starte = lambda *c: subprocess.run([*vor, *c], capture_output=True, text=True, errors="replace", timeout=120, cwd=heim,
                                           env={**os.environ, "HERMES_HOME": heim, "HOME": heim})
        code = lambda *c: starte(*c).returncode
        if code("/bin/echo", "ok"):
            sys.exit("Der Schutz der eigenen Dateien ließ sich nicht starten. Der Test wurde nicht begonnen.")
        if not code("/bin/cat", marke) or not code("/usr/bin/touch", marke + "-2"):
            sys.exit("Der Schutz der eigenen Dateien greift nicht. Der Test wurde nicht begonnen.")
        p = starte(a.hermes, "--version")
        if p.returncode:
            zeilen = befehl("/usr/bin/log", "show", "--last", "1m", "--style", "compact", "--predicate", 'sender == "Sandbox"').splitlines()
            verboten = sorted({m[0] for z in zeilen for m in [re.search(r"(python|hermes|node|bash|zsh|sh|uv)\S*\(\d+\) deny.*", z, re.I)] if m})
            sys.exit("Hermes startet mit eingeschaltetem Schutz nicht. Der Test wurde nicht begonnen.\n"
                     f"\nHermes: {a.hermes} -> {os.path.realpath(a.hermes)}\nFreigegeben:\n  " + "\n  ".join(sorted(frei))
                     + f"\nMeldung (Code {p.returncode}):\n{(p.stderr or p.stdout).strip()[-1500:]}\nBlockiert:\n  " + "\n  ".join(verboten[-12:]))
    finally:
        for x in (marke, marke + "-2"):
            if os.path.exists(x):
                os.remove(x)
    return vor


def modellangaben(url, modell):
    """Genaue Variante, Downloadgröße und Ollama-Version."""
    wurzel = url.removesuffix("/v1")
    m = next((x for x in (hole(wurzel + "/api/tags") or {}).get("models") or [] if modell in (x.get("name"), x.get("model"))), None)
    if not m:
        return {}
    d = m.get("details") or {}
    return {"download_gb": round(m.get("size", 0) / 1e9, 1), "modell_kennung": (m.get("digest") or "")[:12],
            "quantisierung": d.get("quantization_level"), "modellformat": d.get("format"),
            "laufzeit_version": (hole(wurzel + "/api/version") or {}).get("version")}


def schreibe_config(heim, a):
    os.makedirs(heim, exist_ok=True)
    with open(f"{heim}/config.yaml", "w", encoding="utf-8") as f:
        f.write("model:\n  provider: custom\n"
                f"  base_url: {json.dumps(a.url)}\n  default: {json.dumps(a.modell)}\n"
                f"  context_length: {a.kontext}\n  ollama_num_ctx: {a.kontext}\n")


def tmp_reste(vorher, protokoll):
    """Löscht, was der Agent in diesem Lauf nach /tmp geschrieben hat, sonst sieht es der nächste Lauf.

    Gelöscht wird nur, was neu ist, dem Benutzer gehört und in einem Werkzeugaufruf des Agenten genannt wurde.
    """
    namen = set()
    for z in protokoll.splitlines():
        try:
            d = json.loads(z)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("type") == "tool_use":
            namen |= set(re.findall(r"(?<![\w/])(?:/private)?/tmp/([\w.-]+)([%{*$]?)", json.dumps(d.get("input"), ensure_ascii=False)))
    weg = []
    for x in sorted(set(os.listdir("/tmp")) - vorher):
        # Bei Mustern wie seite_%d.png zählt der Anfang des Namens
        if any(x == n or (platzhalter and len(n) >= 4 and x.startswith(n)) for n, platzhalter in namen):
            pfad = "/tmp/" + x
            try:
                if os.lstat(pfad).st_uid != os.getuid():
                    continue
                shutil.rmtree(pfad) if os.path.isdir(pfad) and not os.path.islink(pfad) else os.remove(pfad)
                weg.append(x)
            except OSError:
                pass
    return weg


def hermes(a, heim, ordner, auftrag, minuten, werkzeuge=WERKZEUGE):
    """Ein Hermes-Lauf. Gibt Dauer, Schlussantwort und Zählwerte zurück."""
    kopie = heim + "/auftrag.txt"
    shutil.copyfile(auftrag, kopie)
    cmd = [*a.schutz_vor, a.hermes, "chat", "--query-file", kopie, "-Q", "--format", "stream-json", "-t", werkzeuge,
           "--ignore-rules", "--in", ordner, "--max-turns", "100"]
    if a.freigabe == "alle":
        cmd.append("--yolo")
    umgebung = {k: v for k, v in os.environ.items() if not k.startswith("HERMES_")}
    umgebung["HERMES_HOME"] = heim
    # Eigener Benutzerordner je Lauf: nachinstallierte Python-Pakete helfen dem nächsten Lauf nicht
    zuhause = tempfile.mkdtemp(prefix="benchmark-home-")
    if a.schutz_vor:
        umgebung["HOME"] = zuhause
    vorher = set(os.listdir("/tmp"))
    start = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", env=umgebung, cwd=ordner, start_new_session=True)
    abgebrochen = False
    try:
        aus, fehler = p.communicate(timeout=minuten * 60)
    except subprocess.TimeoutExpired:
        abgebrochen = True
        os.killpg(p.pid, signal.SIGTERM)
        try:
            aus, fehler = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            aus, fehler = p.communicate()
        time.sleep(5)  # Hermes beendet die laufende Modellanfrage
    except BaseException:  # Abbruch durch den Benutzer: Hermes nicht weiterlaufen lassen
        os.killpg(p.pid, signal.SIGKILL)
        shutil.rmtree(zuhause, ignore_errors=True)
        raise
    r = {"sekunden": round(time.time() - start, 1), "zeitlimit_erreicht": abgebrochen, "antwort": "", "fehler": "",
         "werkzeugaufrufe": 0, "werkzeugfehler": 0, "tokens": {}}
    for z in aus.splitlines():
        try:
            d = json.loads(z)
        except ValueError:
            continue
        if d.get("type") == "tool_use":
            r["werkzeugaufrufe"] += 1
        elif d.get("type") == "tool_result":
            r["werkzeugfehler"] += bool(d.get("is_error"))
        elif d.get("type") == "result":
            r["antwort"], r["tokens"], r["fehler"] = d.get("text") or "", d.get("tokens") or {}, d.get("error") or ""
    if p.returncode and not abgebrochen and not r["fehler"]:
        r["fehler"] = fehler.strip()[-500:] or f"Hermes endete mit Code {p.returncode}"
    shutil.rmtree(zuhause, ignore_errors=True)
    r["tmp_geloescht"] = tmp_reste(vorher, aus)
    return r, aus


def auswerten(e):
    zeilen, punkte, sekunden, stabil = [], 0, 0, 0
    for t in e["geplant"]:
        l = [x for x in e["laeufe"] if x["aufgabe"] == t]
        if not l:
            continue
        p, s = statistics.median(x["punkte"] for x in l), statistics.median(x["sekunden"] for x in l)
        immer = all(x["punkte"] >= 0.9 * PUNKTE[t] for x in l)
        punkte, sekunden, stabil = punkte + p, sekunden + s, stabil + immer
        zeilen.append({"aufgabe": t, "titel": TITEL[t], "punkte": round(p, 1), "von": PUNKTE[t], "sekunden": round(s, 1),
                       "durchlaeufe": len(l), "immer_gelungen": immer})
    return {"punkte": round(punkte, 1), "von": sum(z["von"] for z in zeilen), "minuten": round(sekunden / 60, 1),
            "immer_gelungen": stabil, "aufgaben": zeilen}


def speichern(e, ziel):
    e["auswertung"] = w = auswerten(e)
    with open(ziel + "/ergebnis.json", "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)
    c, t = e["computer"], e["tempo"]
    k = lambda x: str(x).replace(".", ",")
    md = [f"# {e['modell']} mit {e['laufzeit']}", "", f"**{k(w['punkte'])} von {w['von']} Punkten in {k(w['minuten'])} Minuten**", "",
          f"- Computer: {c.get('prozessor', '?')}, {c.get('ram_gb', '?')} GB RAM, {c.get('grafik')}",
          f"- Hermes: {e['hermes_version']}, Kontext {e['kontext']} Token",
          f"- Speicherbedarf im Betrieb: {k(e.get('speicherbedarf_gb', '?'))} GB",
          f"- Tempo: {k(t.get('token_pro_s', '?'))} Tok/s, erster Token nach {k(t.get('erster_token_s', '?'))} s",
          f"- Modell in der Grafikkarte: {e.get('gpu_anteil', 'unbekannt')}",
          f"- Jedes Mal gelungen (ab 90 % der Punkte): {w['immer_gelungen']} von {len(w['aufgaben'])} Aufgaben", "",
          "| Aufgabe | Punkte | Zeit | Durchläufe | Jedes Mal gelungen |", "|---|---|---|---|---|"]
    md += [f"| {z['aufgabe']} {z['titel']} | {k(z['punkte'])} von {z['von']} | {k(round(z['sekunden'] / 60, 1))} Min. | {z['durchlaeufe']} | {'ja' if z['immer_gelungen'] else 'nein'} |" for z in w["aufgaben"]]
    md += ["", "Punkte und Zeit sind jeweils der mittlere Wert (Median) der Durchläufe."]
    if e["abgebrochen"]:
        md += ["", "**Unvollständig: Der Test wurde vorzeitig beendet.**"]
    with open(ziel + "/bericht.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")


def abbruch(*_):
    raise KeyboardInterrupt


def main():
    for s in (signal.SIGHUP, signal.SIGTERM):  # Fenster geschlossen
        signal.signal(s, abbruch)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modell", required=True, help="Name wie im Modellserver, z. B. qwen3.5:9b")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1", help="Adresse des Modellservers (Voreinstellung: Ollama)")
    p.add_argument("--laufzeit", default="Ollama", help="Name der Laufzeit für den Bericht")
    p.add_argument("--aufgaben", default=",".join(PUNKTE), help="z. B. L1,M1")
    p.add_argument("--durchlaeufe", type=int, default=3)
    p.add_argument("--probe", action="store_true", help="nur M1, ein Durchlauf")
    p.add_argument("--kontext", type=int, default=65536)
    p.add_argument("--freigabe", choices=["alle", "hermes"], default="alle",
                   help="alle: Agent darf jeden Befehl ausführen, am Mac nur im geschützten Bereich. hermes: Hermes blockiert riskante Befehle")
    p.add_argument("--hermes", default=shutil.which("hermes") or os.path.expanduser("~/.local/bin/hermes"))
    a = p.parse_args()
    if a.probe:
        a.aufgaben, a.durchlaeufe = "M1", 1
    aufgaben = [x.strip().upper() for x in a.aufgaben.split(",") if x.strip()]
    if not aufgaben or set(aufgaben) - set(PUNKTE) or a.durchlaeufe < 1:
        p.error("Mögliche Aufgaben: " + ", ".join(PUNKTE) + ". Mindestens ein Durchlauf.")
    if a.kontext < 64000:
        p.error("Hermes braucht mindestens 64000 Token Kontext.")
    a.url = a.url.rstrip("/")

    # Voraussetzungen prüfen, bevor Zeit verbraucht wird
    if not os.path.exists(a.hermes):
        sys.exit("Hermes wurde nicht gefunden. Bitte Hermes installieren oder mit --hermes den Pfad angeben.")
    fehlt = [x for x in ("pdftotext", "tesseract") if not shutil.which(x)]
    if fehlt:
        sys.exit("Es fehlt: " + ", ".join(fehlt) + ". Auf dem Mac: brew install poppler tesseract tesseract-lang")
    if "deu" not in befehl("tesseract", "--list-langs").split():
        sys.exit("Tesseract fehlt die deutsche Sprache. Auf dem Mac: brew install tesseract-lang")
    d = hole(a.url + "/models")
    if d is None:
        sys.exit(f"Unter {a.url} antwortet kein Modellserver. Läuft er?")
    namen = [x.get("id") for x in d.get("data") or []]
    if a.modell not in namen:
        sys.exit(f"Das Modell {a.modell} gibt es dort nicht. Vorhanden: {', '.join(map(str, namen)) or 'keines'}")

    heim = tempfile.mkdtemp(prefix="hermes-benchmark-heim-")
    schreibe_config(heim, a)
    a.schutz_vor = []
    if platform.system() == "Darwin":
        try:
            a.schutz_vor = schutzprofil(heim, a)
        except BaseException:
            shutil.rmtree(heim, ignore_errors=True)
            raise
    kurzname = re.sub(r"[^\w.-]+", "-", f"{a.modell}_{a.laufzeit}")
    ziel = f"{HIER}/ergebnisse/{datetime.now():%Y-%m-%d_%H%M%S}_{kurzname}"
    os.makedirs(ziel)
    umgebung = {**os.environ, "HERMES_HOME": heim}
    version = subprocess.run([a.hermes, "--version"], capture_output=True, text=True, env=umgebung).stdout.splitlines()
    e = {"benchmark_version": VERSION, "datum": datetime.now().isoformat(timespec="seconds"), "modell": a.modell,
         "laufzeit": a.laufzeit, "hermes_version": version[0] if version else "?", "kontext": a.kontext,
         "freigabe": a.freigabe, "schutz": bool(a.schutz_vor), **modellangaben(a.url, a.modell), "computer": computer(), "tempo": {}, "geplant": aufgaben, "laeufe": [], "abgebrochen": True}
    speicher = Speicher()
    speicher.start()
    try:
        print("Modell laden und aufwärmen (kann einige Minuten dauern) ...", flush=True)
        ordner = tempfile.mkdtemp(prefix="benchmark-")
        with open(ordner + "/auftrag.txt", "w", encoding="utf-8") as f:
            f.write("Antworte nur mit dem Wort: bereit")
        r, _ = hermes(a, heim, ordner, ordner + "/auftrag.txt", 15)
        shutil.rmtree(ordner, ignore_errors=True)
        if r["fehler"] or r["zeitlimit_erreicht"] or not r["antwort"].strip():
            sys.exit("Hermes konnte das Modell nicht nutzen: " + (r["fehler"] or "keine Antwort innerhalb von 15 Minuten"))
        geladen = [x for x in (hole(a.url.removesuffix("/v1") + "/api/ps") or {}).get("models") or [] if a.modell in (x.get("name"), x.get("model"))]
        if geladen and geladen[0].get("size"):
            anteil = round(100 * geladen[0].get("size_vram", 0) / geladen[0]["size"])
            e["gpu_anteil"] = f"{anteil} %"
            e["speicherbedarf_gb"] = round(geladen[0]["size"] / 1e9, 1)
            e["kontext_im_server"] = geladen[0].get("context_length")
            if (e["kontext_im_server"] or a.kontext) < a.kontext:
                sys.exit(f"Der Modellserver nutzt nur {e['kontext_im_server']} Token Kontext. "
                         f"Ollama bitte mit OLLAMA_CONTEXT_LENGTH={a.kontext} neu starten.")
            if anteil < 100:
                print(f"Achtung: Nur {anteil} % des Modells passen in die Grafikkarte. Das bremst stark.")
        e["tempo"] = tempo(a.url, a.modell)
        print("Tempo:", e["tempo"], flush=True)
        for nr in range(1, a.durchlaeufe + 1):
            for t in aufgaben:
                print(f"Durchlauf {nr}/{a.durchlaeufe}  {t} {TITEL[t]} ... ", end="", flush=True)
                ordner = tempfile.mkdtemp(prefix="benchmark-")
                shutil.copytree(f"{HIER}/aufgaben/{t}/dateien", ordner, dirs_exist_ok=True)
                r, protokoll = hermes(a, heim, ordner, f"{HIER}/aufgaben/{t}/auftrag.txt", MINUTEN[t[0]])
                x = pruefe(t, ordner, r["antwort"])
                e["laeufe"].append({"durchlauf": nr, **x, **r})
                shutil.copytree(ordner, f"{ziel}/{t}_{nr}", symlinks=True, ignore_dangling_symlinks=True)
                with open(f"{ziel}/{t}_{nr}_protokoll.jsonl", "w", encoding="utf-8") as f:
                    f.write(protokoll)
                shutil.rmtree(ordner, ignore_errors=True)
                e["grafikspeicher_max_mb"] = speicher.max_mb or None
                speichern(e, ziel)
                zusatz = " (Zeitlimit)" if r["zeitlimit_erreicht"] else f" (Fehler: {r['fehler'][:120]})" if r["fehler"] else ""
                print(f"{x['punkte']} von {x['von']} Punkten, {r['sekunden']} s{zusatz}", flush=True)
        e["abgebrochen"] = False
        speichern(e, ziel)
    except KeyboardInterrupt:
        print("\nAbgebrochen. Fertige Läufe sind gespeichert.")
    finally:
        speicher.ende.set()
        try:
            subprocess.run([a.hermes, "gateway", "stop"], capture_output=True, env=umgebung, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
        shutil.rmtree(heim, ignore_errors=True)
        if not e["laeufe"]:
            shutil.rmtree(ziel, ignore_errors=True)
    if e["laeufe"]:
        print("\n" + open(ziel + "/bericht.md", encoding="utf-8").read())
        print("Gespeichert in", os.path.relpath(ziel))


if __name__ == "__main__":
    main()
