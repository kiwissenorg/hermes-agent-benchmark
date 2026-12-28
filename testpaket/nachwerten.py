#!/usr/bin/env python3
"""Wertet gespeicherte Läufe mit dem aktuellen Prüfskript neu aus, ohne die Modelle noch einmal zu testen.

  python3 nachwerten.py ergebnisse/ORDNER ZIELORDNER

Der Quellordner bleibt unverändert. Zeiten und Antworten werden übernommen.
"""
import json, os, sys
from datetime import date

from pruefen import pruefe
from test import speichern


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    quelle, ziel = (x.rstrip("/") for x in sys.argv[1:])
    if os.path.realpath(quelle) == os.path.realpath(ziel):
        sys.exit("Quelle und Ziel müssen verschieden sein.")
    with open(quelle + "/ergebnis.json", encoding="utf-8") as f:
        e = json.load(f)
    for l in e["laeufe"]:
        ordner = f"{quelle}/{l['aufgabe']}_{l['durchlauf']}"
        if not os.path.isdir(ordner):
            sys.exit(f"Es fehlt der Ordner {ordner}")
        alt = l["punkte"]
        l.update(pruefe(l["aufgabe"], ordner, l["antwort"]))
        if l["punkte"] != alt:
            print(f"{l['aufgabe']} Durchlauf {l['durchlauf']}: {alt} -> {l['punkte']} von {l['von']}")
    e["nachgewertet"] = date.today().isoformat()
    os.makedirs(ziel, exist_ok=True)
    speichern(e, ziel)
    print(f"Gesamt: {e['auswertung']['punkte']} von {e['auswertung']['von']}")


if __name__ == "__main__":
    main()
