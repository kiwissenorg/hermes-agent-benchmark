#!/usr/bin/env python3
"""Testet mehrere Modelle nacheinander. Start am Mac per Doppelklick auf Probelauf.command oder Alle-Modelle.command.

  python3 runde.py probelauf     Qwen3.5 9B: erst eine Aufgabe, dann der ganze Test
  python3 runde.py alle          alle Modelle aus modelle/, vom kleinsten zum größten
  python3 runde.py team          Teamaufgaben mit Muse Glimmer 1.5 30B
  python3 runde.py team-alle     Teamaufgaben mit allen Modellen, die schon geladen sind

Fertige Modelle werden übersprungen. Nach einem Abbruch einfach neu starten.
"""
import glob, json, os, platform, shutil, signal, subprocess, sys, time

from pruefen import HIER, PUNKTE
from test import VERSION, abbruch, computer, hole

sys.path.insert(0, HIER + "/team")
import team  # noqa: E402

PROBE = "qwen3.5:9b"
TEAM = "Muse Glimmer 1.5 30B"
PORT = 11435  # eigener Ollama-Server, die Einstellungen der Ollama-App bleiben unberührt
WURZEL = f"http://127.0.0.1:{PORT}"
APP = "http://127.0.0.1:11434"
KONTEXT = 65536
RESERVE_GB = 20


def lade(muster):
    r = []
    for p in sorted(glob.glob(muster)):
        with open(p, encoding="utf-8") as f:
            r.append(json.load(f))
    return r


def fertig(modell):
    """Vollständiges Ergebnis mit dieser Version des Testpakets vorhanden?"""
    return any(e["modell"] == modell and e["benchmark_version"] == VERSION and not e["abgebrochen"]
               and set(e["geplant"]) == set(PUNKTE) and len(e["laeufe"]) >= 3 * len(PUNKTE)
               for e in lade(f"{HIER}/ergebnisse/*/ergebnis.json"))


def namen(url):
    return {x["name"] for x in (hole(url + "/api/tags") or {}).get("models") or []}


def programme():
    fehlt = [x for x in ("pdftotext", "tesseract") if not shutil.which(x)]
    sprachen = "" if fehlt else subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
    if fehlt or "deu" not in sprachen.split():
        if not shutil.which("brew"):
            sys.exit("Es fehlen Hilfsprogramme und Homebrew ist nicht installiert: https://brew.sh")
        print("Hilfsprogramme werden installiert ...", flush=True)
        subprocess.run(["brew", "install", "poppler", "tesseract", "tesseract-lang"], check=True)
    if not (shutil.which("hermes") or os.path.exists(os.path.expanduser("~/.local/bin/hermes"))):
        sys.exit("Hermes Agent wurde nicht gefunden. Bitte zuerst installieren.")
    ollama = shutil.which("ollama") or "/Applications/Ollama.app/Contents/Resources/ollama"
    if not os.path.exists(ollama):
        sys.exit("Ollama wurde nicht gefunden. Bitte zuerst installieren: https://ollama.com/download")
    return ollama


def teste(befehl):
    """Startet test.py. Bei einem Abbruch bekommt es Zeit, fertige Läufe zu speichern und aufzuräumen."""
    p = subprocess.Popen(befehl)
    try:
        return p.wait() == 0
    except KeyboardInterrupt:
        try:
            p.wait(90)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            p.kill()
        raise


def main():
    for s in (signal.SIGHUP, signal.SIGTERM):  # Fenster geschlossen
        signal.signal(s, abbruch)
    if len(sys.argv) != 2 or sys.argv[1] not in ("probelauf", "alle", "team", "team-alle"):
        sys.exit(__doc__)
    teamtest = sys.argv[1].startswith("team")
    erledigt = team.fertig if teamtest else fertig
    c = computer()
    if platform.system() == "Darwin" and not ("M4 Max" in c.get("prozessor", "") and c.get("ram_gb") == 64):
        sys.exit(f"Dieser Computer ist nicht das Mac Studio (M4 Max, 64 GB), sondern: {c.get('prozessor')}, {c.get('ram_gb')} GB.")
    modelle = sorted(lade(f"{HIER}/../modelle/*.json"), key=lambda m: m["download_gb"])
    if sys.argv[1] == "probelauf":
        modelle = [m for m in modelle if m["testname"] == PROBE]
    elif teamtest:
        # Das Modell mit dem ersten Teamtest zuerst
        modelle = sorted((m for m in modelle if m["name"] == TEAM or sys.argv[1] == "team-alle"), key=lambda m: m["name"] != TEAM)
    elif not fertig(PROBE):
        sys.exit("Zuerst muss der Probelauf vollständig durchlaufen.")
    offen = [m for m in modelle if not erledigt(m["testname"])]
    if not offen:
        sys.exit("Alles schon getestet.")
    ollama = programme()
    if (hole(APP + "/api/ps") or {}).get("models"):
        sys.exit("In der Ollama-App ist gerade ein Modell geladen und belegt Speicher. Bitte die App beenden und neu starten.")
    if hole(WURZEL + "/api/version"):
        sys.exit(f"Auf Port {PORT} läuft schon ein Server. Läuft der Benchmark bereits in einem anderen Fenster?")

    if platform.system() == "Darwin":
        subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())])
    umgebung = {**os.environ, "OLLAMA_HOST": f"127.0.0.1:{PORT}", "OLLAMA_CONTEXT_LENGTH": str(KONTEXT),
                "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_KEEP_ALIVE": "60m"}
    os.makedirs(f"{HIER}/ergebnisse", exist_ok=True)
    probleme = []
    with open(f"{HIER}/ergebnisse/ollama.log", "a") as log:
        server = subprocess.Popen([ollama, "serve"], env=umgebung, stdout=log, stderr=log, start_new_session=True)
        try:
            for _ in range(60):
                if hole(WURZEL + "/api/version") or server.poll() is not None:
                    break
                time.sleep(1)
            if not hole(WURZEL + "/api/version"):
                sys.exit("Ollama ließ sich nicht starten. Einzelheiten stehen in testpaket/ergebnisse/ollama.log")
            da = namen(WURZEL)
            woanders = [m["testname"] for m in offen if m["testname"] in namen(APP) - da]
            if woanders:
                sys.exit("Die Ollama-App speichert Modelle in einem anderen Ordner. Bitte OLLAMA_MODELS auf diesen Ordner setzen.")
            if sys.argv[1] == "team-alle":
                offen = [m for m in offen if m["testname"] in da]
            laden = [m for m in offen if m["testname"] not in da]
            braucht = sum(m["download_gb"] for m in laden) * 1.1 + RESERVE_GB
            frei = shutil.disk_usage(os.environ.get("OLLAMA_MODELS") or os.path.expanduser("~")).free / 1e9
            if laden and frei < braucht:
                sys.exit(f"Zu wenig Speicherplatz: frei sind {frei:.0f} GB, gebraucht werden etwa {braucht:.0f} GB.")
            for m in laden:
                print(f"\n{m['name']} wird geladen (etwa {m['download_gb']} GB) ...", flush=True)
                if subprocess.run([ollama, "pull", m["testname"]], env=umgebung).returncode:
                    probleme.append(f"{m['name']}: Download fehlgeschlagen")
            da = namen(WURZEL)
            for nr, m in enumerate(offen, 1):
                t = m["testname"]
                if t not in da:
                    continue
                print(f"\n=== {nr} von {len(offen)}: {m['name']} ===", flush=True)
                test = [sys.executable, f"{HIER}/test.py", "--modell", t, "--url", WURZEL + "/v1", "--kontext", str(KONTEXT)]
                if teamtest:
                    test = [sys.executable, f"{HIER}/team/team.py", "--modell", t, "--name", m["name"], "--url", WURZEL + "/v1", "--kontext", str(KONTEXT)]
                ok = True
                if sys.argv[1] == "probelauf":
                    ok = teste([*test, "--probe"])
                    time.sleep(2)  # sonst gleicher Ordnername bei sofortigem Fehler
                ok = ok and teste(test)
                if not ok or not erledigt(t):
                    probleme.append(f"{m['name']}: Test nicht vollständig")
                subprocess.run([ollama, "stop", t], env=umgebung, capture_output=True)
        except KeyboardInterrupt:
            print("\nAbgebrochen. Beim nächsten Start geht es mit dem ersten unfertigen Modell weiter.")
        finally:
            server.terminate()
            try:
                server.wait(30)
            except subprocess.TimeoutExpired:
                server.kill()
    print("\nFertig:", ", ".join(m["name"] for m in modelle if erledigt(m["testname"])) or "noch nichts")
    if probleme:
        sys.exit("Probleme:\n- " + "\n- ".join(probleme))


if __name__ == "__main__":
    main()
