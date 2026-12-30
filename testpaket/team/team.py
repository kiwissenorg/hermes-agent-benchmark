#!/usr/bin/env python3
"""Lässt ein Modell die Teamaufgaben T1 und T2 lösen: als Team (Teamleitung mit drei Mitgliedern) und als einzelner Agent.

  python3 team.py --modell NAME --url http://127.0.0.1:11435/v1

Start am Mac per Doppelklick auf Teamtest.command, das startet auch den Modellserver. Fertige Läufe werden nach
einem Abbruch nicht wiederholt. Ergebnisse: testpaket/ergebnisse/team/, dort auch team1.json für die Webseite.
"""
import argparse, collections, glob, json, os, platform, re, shutil, signal, subprocess, sys, tempfile, time
from datetime import datetime

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import test as einzeltest  # noqa: E402
from pruefen_team import PUNKTE, pruefe  # noqa: E402

VERSION = "team-1"
ZIEL = os.path.dirname(HIER) + "/ergebnisse/team"
MINUTEN = 45
DURCHLAEUFE = 3
ARTEN = ("team", "einzel")
DATEI = {"T1": "abschluss.json", "T2": "vergleich.json"}
MITGLIEDER = {
    "buchhaltung": "Liest Rechnungen, Kontoauszüge und Tabellen, gleicht ab und rechnet.",
    "recherche": "Stellt Fakten aus Unterlagen zusammen und nennt die Fundstelle.",
    "pruefung": "Prüft ein fertiges Ergebnis gegen die Originaldateien und rechnet nach.",
}
MAX_TEILAUFGABEN = 10
ERWEITERUNG = "advanced-delegation"


def lies(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def schreibe(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def hole_erweiterung(a):
    """Legt die offizielle Hermes-Erweiterung für Teams bereit: installierte Fassung, sonst aus dem Hermes-Katalog."""
    ablage = tempfile.mkdtemp(prefix="benchmark-erweiterung-")
    da = os.path.expanduser(f"~/.hermes/plugins/{ERWEITERUNG}")
    ziel = f"{ablage}/plugins/{ERWEITERUNG}"
    if os.path.exists(da + "/plugin.yaml"):
        shutil.copytree(da, ziel, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    else:
        print("Die Erweiterung für Teams wird aus dem Hermes-Katalog geladen ...", flush=True)
        p = subprocess.run([a.hermes, "plugins", "install", ERWEITERUNG, "--enable", "--yes-deps"], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=300, env={**os.environ, "HERMES_HOME": ablage})
        if not os.path.exists(ziel + "/plugin.yaml"):
            sys.exit("Die Hermes-Erweiterung für Teams ließ sich nicht laden:\n" + (p.stderr or p.stdout).strip()[-800:])
    version = re.search(r"^version:\s*(\S+)", lies(ziel + "/plugin.yaml"), re.M)
    return ablage, version[1] if version else "?"


def baue_heim(a, art, erweiterung):
    """Frischer Hermes-Ordner je Lauf. Beim Team kommen die drei Mitglieder als eigene Profile dazu."""
    heim = tempfile.mkdtemp(prefix="hermes-benchmark-heim-")
    einzeltest.schreibe_config(heim, a)
    if art == "team":
        shutil.copytree(f"{erweiterung}/plugins/{ERWEITERUNG}", f"{heim}/plugins/{ERWEITERUNG}")
        for name in MITGLIEDER:
            einzeltest.schreibe_config(f"{heim}/profiles/{name}", a)
            shutil.copyfile(f"{HIER}/rollen/{name}.md", f"{heim}/profiles/{name}/SOUL.md")
        with open(f"{heim}/config.yaml", "a", encoding="utf-8") as f:
            # Der Mac rechnet immer nur für einen Agenten. Nacheinander bleibt der Zwischenspeicher des Modells erhalten.
            f.write(f"plugins:\n  enabled: [{ERWEITERUNG}]\ndelegation:\n  backend: profile_routes\n"
                    f"  oneshot_max_children: {MAX_TEILAUFGABEN}\n  max_concurrent_children: 1\n"
                    f"  subagent_auto_approve: {'true' if a.freigabe == 'alle' else 'false'}\n"
                    "  backends:\n    profile_routes:\n      profiles:\n"
                    + "".join(f"        - name: {n}\n          description: {json.dumps(b, ensure_ascii=False)}\n" for n, b in MITGLIEDER.items()))
    return heim


def vergeben(protokoll):
    """Zählt, welches Mitglied wie viele Teilaufgaben bekommen hat."""
    z = collections.Counter()
    for zeile in protokoll.splitlines():
        try:
            d = json.loads(zeile)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("type") == "tool_use" and d.get("name") == "delegate_task":
            aufgaben = (d.get("input") or {}).get("tasks")
            for t in aufgaben if isinstance(aufgaben, list) else [d.get("input") or {}]:
                z[(t.get("profile") if isinstance(t, dict) else None) or "ohne Rolle"] += 1
    return dict(z)


def reste_der_mitglieder(vorher, heim):
    """Löscht Hilfsdateien in /tmp, die ein Teammitglied angelegt hat. Das Protokoll der Teamleitung nennt sie nicht.

    Gelöscht wird nur, was neu ist, dem Benutzer gehört und im Hermes-Ordner dieses Laufs genannt wird.
    """
    neu = {x for x in set(os.listdir("/tmp")) - vorher if len(x) >= 4}
    genannt = set()
    for w, _, fs in os.walk(heim):
        for f in fs:
            if not neu - genannt:
                break
            try:
                with open(os.path.join(w, f), "rb") as d:
                    inhalt = d.read()
            except OSError:
                continue
            genannt |= {x for x in neu - genannt if re.search(rb"(?<![\w/])(?:/private)?/tmp/" + re.escape(os.fsencode(x)) + rb"(?![\w.-])", inhalt)}
    for x in genannt:
        pfad = "/tmp/" + x
        try:
            if os.lstat(pfad).st_uid == os.getuid():
                shutil.rmtree(pfad) if os.path.isdir(pfad) and not os.path.islink(pfad) else os.remove(pfad)
        except OSError:
            pass
    return sorted(genannt)


def lauf(a, art, t, nr, erweiterung, ziel):
    heim = baue_heim(a, art, erweiterung)
    ordner = tempfile.mkdtemp(prefix="benchmark-")
    auftrag = heim + "/aufgabe.txt"
    try:
        shutil.copytree(f"{HIER}/aufgaben/{t}/dateien", ordner, dirs_exist_ok=True)
        text = lies(f"{HIER}/aufgaben/{t}/auftrag.txt")
        if art == "team":
            text = (lies(f"{HIER}/rollen/teamleitung.md").strip() + "\n\nDeine Teammitglieder erreichst du mit dem Werkzeug delegate_task, "
                    f"immer eine Teilaufgabe auf einmal, höchstens {MAX_TEILAUFGABEN} insgesamt. Unter profile wählst du das Mitglied: "
                    f"{', '.join(MITGLIEDER)}. Der Arbeitsordner ist {ordner}\n\nDer Auftrag:\n\n" + text)
        schreibe(auftrag, text)
        vorher = set(os.listdir("/tmp"))
        r, protokoll = einzeltest.hermes(a, heim, ordner, auftrag, a.minuten, einzeltest.WERKZEUGE + (",delegation" if art == "team" else ""))
        try:  # Hintergrunddienst dieses Laufs beenden. Hängt das, geht der Test trotzdem weiter
            subprocess.run([a.hermes, "gateway", "stop"], stdin=subprocess.DEVNULL, capture_output=True, env={**os.environ, "HERMES_HOME": heim}, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
        r["tmp_geloescht"] += reste_der_mitglieder(vorher, heim)
        x = pruefe(t, ordner)
        grund = []
        if x["originale_veraendert"]:
            grund.append("Originaldatei verändert")
        if not os.path.exists(f"{ordner}/{DATEI[t]}"):
            grund.append("keine Ergebnisdatei gespeichert")
        if r["fehler"] and not r["zeitlimit_erreicht"]:
            grund.append("Hermes meldete einen Fehler")
        e = {"art": art, "durchlauf": nr, **x, **r, "status": "zeitlimit" if r["zeitlimit_erreicht"] else "abgebrochen" if r["fehler"] else "fertig"}
        if art == "team":
            e["teilaufgaben"] = vergeben(protokoll)
            if not e["teilaufgaben"]:
                grund.append("Teamleitung hat nichts an das Team vergeben")
        e["grund"] = ", ".join(grund)
        name = f"{ziel}/{t}_{art}_{nr}"
        shutil.rmtree(name, ignore_errors=True)
        shutil.copytree(ordner, name, symlinks=True, ignore_dangling_symlinks=True)
        schreibe(name + "_protokoll.jsonl", protokoll)
        return e
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
        shutil.rmtree(heim, ignore_errors=True)


def ergebnisordner(modell):
    return f"{ZIEL}/" + re.sub(r"[^\w.-]+", "-", modell)


def lade(modell):
    """Bisheriges Ergebnis dieses Modells, wenn es mit derselben Fassung des Tests entstand."""
    try:
        e = json.loads(lies(ergebnisordner(modell) + "/ergebnis.json"))
        return e if e["version"] == VERSION else None
    except (OSError, ValueError, KeyError):
        return None


def fertig(modell):
    da = {(l["aufgabe"], l["art"], l["durchlauf"]) for l in (lade(modell) or {}).get("laeufe", [])}
    return da >= {(t, art, n) for t in PUNKTE for art in ARTEN for n in range(1, DURCHLAEUFE + 1)}


def webseite():
    """Fasst alle Modelle im Format von webseite/src/daten/team1.json zusammen."""
    alle = [json.loads(lies(p)) for p in sorted(glob.glob(f"{ZIEL}/*/ergebnis.json"))]
    alle = [e for e in alle if e.get("version") == VERSION and e["laeufe"]]
    felder = ("aufgabe", "art", "durchlauf", "punkte", "von", "sekunden", "status", "grund", "teilaufgaben", "pruefpunkte")
    schreibe(f"{ZIEL}/team1.json", json.dumps({
        "getestet": max((e["datum"][:10] for e in alle), default=""), "hermes": alle[-1]["hermes_version"] if alle else "",
        "zeitlimit_minuten": MINUTEN, "durchlaeufe": DURCHLAEUFE,
        "laeufe": [{"modell": e["name"], **{k: l[k] for k in felder if k in l}} for e in alle for l in e["laeufe"]],
    }, ensure_ascii=False, indent=1) + "\n")


def main():
    for s in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(s, einzeltest.abbruch)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modell", required=True)
    p.add_argument("--name", help="Name auf der Webseite, wie im Steckbrief")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1")
    p.add_argument("--durchlaeufe", type=int, default=DURCHLAEUFE)
    p.add_argument("--minuten", type=float, default=MINUTEN)
    p.add_argument("--kontext", type=int, default=65536)
    p.add_argument("--freigabe", choices=["alle", "hermes"], default="alle")
    p.add_argument("--hermes", default=shutil.which("hermes") or os.path.expanduser("~/.local/bin/hermes"))
    a = p.parse_args()
    a.url = a.url.rstrip("/")
    if not os.path.exists(a.hermes):
        sys.exit("Hermes wurde nicht gefunden.")
    if a.modell not in [x.get("id") for x in (einzeltest.hole(a.url + "/models") or {}).get("data") or []]:
        sys.exit(f"Das Modell {a.modell} ist unter {a.url} nicht erreichbar.")
    ziel = ergebnisordner(a.modell)
    os.makedirs(ziel, exist_ok=True)
    schutzheim = tempfile.mkdtemp(prefix="hermes-benchmark-schutz-")
    erweiterung = None
    a.schutz_vor = []
    try:
        einzeltest.schreibe_config(schutzheim, a)
        if platform.system() == "Darwin":
            a.schutz_vor = einzeltest.schutzprofil(schutzheim, a)
        erweiterung, fassung = hole_erweiterung(a)
        version = subprocess.run([a.hermes, "--version"], capture_output=True, text=True, env={**os.environ, "HERMES_HOME": schutzheim}).stdout.splitlines()
        e = lade(a.modell) or {"version": VERSION, "modell": a.modell, "name": a.name or a.modell, "laeufe": []}
        e.update(datum=datetime.now().isoformat(timespec="seconds"), hermes_version=version[0] if version else "?", erweiterung=f"{ERWEITERUNG} {fassung}",
                 kontext=a.kontext, zeitlimit_minuten=a.minuten, schutz=bool(a.schutz_vor), computer=einzeltest.computer(), **einzeltest.modellangaben(a.url, a.modell))
        # Reihum, damit auch ein abgebrochener Test Team und Einzelagent vergleichbar zeigt
        for nr in range(1, a.durchlaeufe + 1):
            for t in PUNKTE:
                for art in ARTEN:
                    if any((l["aufgabe"], l["art"], l["durchlauf"]) == (t, art, nr) for l in e["laeufe"]):
                        continue
                    print(f"{datetime.now():%H:%M}  Durchlauf {nr}/{a.durchlaeufe}  {t} {'als Team' if art == 'team' else 'allein'} ... ", end="", flush=True)
                    l = lauf(a, art, t, nr, erweiterung, ziel)
                    if l["fehler"] and not l["werkzeugaufrufe"] and not l["zeitlimit_erreicht"]:
                        sys.exit(f"\nHermes ist nicht bis zum Modell gekommen, der Lauf zählt nicht: {l['fehler'][:600]}")
                    e["laeufe"].append(l)
                    e["datum"] = datetime.now().isoformat(timespec="seconds")
                    schreibe(ziel + "/ergebnis.json", json.dumps(e, ensure_ascii=False, indent=1))
                    webseite()
                    print(f"{l['punkte']} von {l['von']} Punkten, {l['sekunden'] / 60:.1f} Min., {l['status']}"
                          + (f" ({l['grund']})" if l["grund"] else "") + (f", vergeben: {l['teilaufgaben']}" if l.get("teilaufgaben") else ""), flush=True)
    except KeyboardInterrupt:
        sys.exit("\nAbgebrochen. Fertige Läufe sind gespeichert.")
    finally:
        shutil.rmtree(schutzheim, ignore_errors=True)
        if erweiterung:
            shutil.rmtree(erweiterung, ignore_errors=True)


if __name__ == "__main__":
    main()
