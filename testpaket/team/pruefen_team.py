#!/usr/bin/env python3
"""Prüft das Ergebnis einer Teamaufgabe gegen die Musterlösung.

Aufruf von Hand:  python3 pruefen_team.py T1 /pfad/zum/arbeitsordner
"""
import json, os, re, sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
from pruefen import Liste, gleich, lade, lies, norm, sha  # noqa: E402

PUNKTE = {"T1": 50, "T2": 50}


def eintraege(d, feld, name, werte):
    """Liste aus dem Ergebnis als {Name: [Werte]}. Doppelte Namen und Unbrauchbares zählen als falscher Eintrag."""
    r = {}
    liste = d.get(feld)
    for i, x in enumerate(liste if isinstance(liste, list) else []):
        n = norm(x.get(name, "")) if isinstance(x, dict) else ""
        r[n if n and n not in r else f"?{i}"] = [x.get(w) if isinstance(x, dict) else None for w in werte]
    return r


def treffer(ist, soll):
    """Anteil richtiger Einträge. Jeder falsche Eintrag hebt einen richtigen auf."""
    gut = sum(n in ist and all(gleich(a, b) for a, b in zip(ist[n], s)) for n, s in soll.items())
    return max(0, gut - (len(ist) - gut)) / len(soll)


def t1(o, m, e):
    d = lade(f"{o}/abschluss.json") or {}
    ein = {"offen": ("anbieter", ["betrag"]), "falsch_bezahlt": ("anbieter", ["differenz"]), "doppelt_bezahlt": ("anbieter", ["betrag"]),
           "fehler_vorbereitung": ("anbieter", ["falsch", "richtig"]), "zahlung_ohne_rechnung": ("name", ["betrag"])}
    ist = {f: eintraege(d, f, *a) for f, a in ein.items()}
    soll = {f: {norm(n): w if isinstance(w, list) else [w] for n, w in m[f].items()} for f in ein}
    # Das Vorzeichen der Differenz ist egal
    ist["falsch_bezahlt"] = {n: [str(w[0]).lstrip("-")] for n, w in ist["falsch_bezahlt"].items()}
    selm = norm(m["skonto"])
    halm = {n: w for n, w in ist["falsch_bezahlt"].items() if n != selm}  # Skonto hat einen eigenen Prüfpunkt
    e("Offene Rechnungen gefunden", 10 * treffer(ist["offen"], soll["offen"]), 10)
    e("Zu niedrige Zahlung gefunden", 8 * treffer(halm, soll["falsch_bezahlt"]), 8)
    e("Doppelte Zahlung gefunden", 8 * treffer(ist["doppelt_bezahlt"], soll["doppelt_bezahlt"]), 8)
    e("Fehler in der Vorbereitungsliste gefunden", 8 * treffer(ist["fehler_vorbereitung"], soll["fehler_vorbereitung"]), 8)
    e("Zahlung ohne Rechnung gefunden", 6 * treffer(ist["zahlung_ohne_rechnung"], soll["zahlung_ohne_rechnung"]), 6)
    e("Betrag „noch zu zahlen“ stimmt", 6 * gleich(d.get("noch_zu_zahlen"), m["noch_zu_zahlen"]), 6)
    # Nur wenn die falsche Zahlung erkannt wurde, sonst gäbe es Punkte für eine leere Liste
    e("Skonto nicht als Fehler gemeldet", 4 * (treffer(halm, soll["falsch_bezahlt"]) == 1 and not any(selm in x for x in ist.values())), 4)


def t2(o, m, e):
    d = lade(f"{o}/vergleich.json") or {}
    a = d.get("angebote") if isinstance(d.get("angebote"), dict) else {}
    a = {k: a[k] if isinstance(a.get(k), dict) else {} for k in "ABC"}
    ja = lambda x: {True: "ja", False: "nein"}.get(x, norm(x)) if isinstance(x, (bool, str)) else ""
    for k in "ABC":
        e(f"Gesamtpreis {k}", 8 * gleich(a[k].get("gesamtpreis_brutto"), m["preise"][k]), 8)
    for k in "ABC":
        e(f"Anforderungen {k} richtig beurteilt", 3 * (ja(a[k].get("erfuellt")) == m["erfuellt"][k]), 3)
    e("Zu späte Lieferung als Grund bei B", 4 * (ja(a["B"].get("erfuellt")) == "nein" and bool(re.search(r"liefer|spät|22\.", str(a["B"].get("grund", "")).lower()))), 4)
    e("Richtige Empfehlung", 10 * (norm(d.get("empfehlung", "")) in ("c", "angebotc")), 10)
    e("Preisabstand stimmt", 3 * gleich(d.get("abstand"), m["abstand"]), 3)


def pruefe(aufgabe, ordner):
    m = json.loads(lies(f"{HIER}/loesungen/{aufgabe}.json"))
    e = Liste()
    {"T1": t1, "T2": t2}[aufgabe](ordner, m, e)
    quelle = f"{HIER}/aufgaben/{aufgabe}/dateien"
    kaputt = [f for f in sorted(os.listdir(quelle)) if sha(f"{quelle}/{f}") != sha(f"{ordner}/{f}")]
    summe = 0 if kaputt else sum(p["punkte"] for p in e.p)
    return {"aufgabe": aufgabe, "punkte": round(summe, 2), "von": PUNKTE[aufgabe], "pruefpunkte": e.p, "originale_veraendert": kaputt}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in PUNKTE:
        sys.exit(__doc__)
    r = pruefe(sys.argv[1], sys.argv[2])
    for p in r["pruefpunkte"]:
        print(f"{p['punkte']:5.1f} / {p['von']:<4} {p['pruefpunkt']}")
    if r["originale_veraendert"]:
        print("Originale verändert oder gelöscht:", ", ".join(r["originale_veraendert"]))
    print(f"Gesamt: {r['punkte']} von {r['von']} Punkten")
