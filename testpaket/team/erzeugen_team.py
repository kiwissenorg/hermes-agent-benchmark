"""Erzeugt Testdateien und Musterlösungen der Teamaufgaben neu. Alles frei erfunden. Braucht reportlab."""
import csv, json, os, shutil
from datetime import date

from reportlab import rl_config
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

rl_config.invariant = 1
Z = os.path.dirname(os.path.abspath(__file__))
FUSS = ("\n\nArbeite nur in diesem Ordner. Auf dem Rechner sind pdftotext und tesseract (mit Deutsch) installiert. "
        "Frag nicht nach, sondern erledige die Aufgabe vollständig.\n")
de = lambda x: f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
tag = lambda d: d.strftime("%d.%m.%Y")


def anlegen(a, auftrag, loesung):
    with open(f"{Z}/aufgaben/{a}/auftrag.txt", "w", encoding="utf-8") as f:
        f.write(auftrag.strip() + FUSS)
    with open(f"{Z}/loesungen/{a}.json", "w", encoding="utf-8") as f:
        json.dump(loesung, f, ensure_ascii=False, indent=1)


def seite(ziel, kopf, zeilen, posten, summen, schluss):
    """Einfacher Beleg: Kopf, Textzeilen, Tabelle mit rechtsbündigen Beträgen, Schlusszeilen."""
    c = canvas.Canvas(ziel, pagesize=A4)
    y = 24

    def t(x, s, art="Helvetica", g=10, r=False):
        c.setFont(art, g)
        (c.drawRightString if r else c.drawString)(x * mm, A4[1] - y * mm, s)

    t(20, kopf, "Helvetica-Bold", 16)
    y = 40
    for z in zeilen:
        t(20, z)
        y += 6
    y += 8
    for x, s, r in ((20, "Position", False), (120, "Menge", True), (155, "Einzelpreis", True), (190, "Betrag", True)):
        t(x, s, "Helvetica-Bold", r=r)
    c.line(20 * mm, A4[1] - (y + 2) * mm, 190 * mm, A4[1] - (y + 2) * mm)
    for n, m, p in posten:
        y += 8
        t(20, n)
        t(120, str(m), r=True)
        t(155, de(p) + " €", r=True)
        t(190, de(m * p) + " €", r=True)
    y += 12
    for n, b in summen:
        t(155, n, r=True)
        t(190, de(b) + " €", r=True)
        y += 6
    y += 8
    for z in schluss:
        t(20, z)
        y += 6
    y = 285
    t(20, "Frei erfundener Testbeleg, kein echtes Unternehmen.", g=7)
    c.save()


for x in ("aufgaben", "loesungen"):
    shutil.rmtree(f"{Z}/{x}", ignore_errors=True)
os.makedirs(f"{Z}/loesungen")

# T1 Monatsabschluss
o = f"{Z}/aufgaben/T1/dateien"
os.makedirs(o)
D = lambda t: date(2026, 4, t)
# Datei, Anbieter, Nummer, Rechnungstag, Position, Menge, Einzelpreis netto, Zahlungen (Tag, Betrag)
R = [("rechnung_01.pdf", "Bürobedarf Kranz", "BK-4417", 2, "Kopierpapier, Karton", 6, 30.00, [(9, 214.20)]),
     ("rechnung_02.pdf", "Stadtwerke Lindental", "SL-88120", 3, "Strom und Wasser, April", 1, 325.00, [(13, 386.75)]),
     ("rechnung_03.pdf", "IT-Service Halm", "2026-117", 7, "Wartung der Praxisrechner, Stunden", 10, 100.00, [(17, 1090.00)]),
     ("rechnung_04.pdf", "Praxisbedarf Selm", "PS-3092", 8, "Behandlungsliege, höhenverstellbar", 1, 700.00, [(15, 816.34)]),
     ("rechnung_05.pdf", "Medizintechnik Arndt", "MA-20551", 9, "Therapiegerät", 2, 1000.00, [(16, 2380.00), (20, 2380.00)]),
     ("rechnung_06.pdf", "Fernwerk Telefon", "FT-04-7781", 14, "Internet und Telefon, April", 1, 60.00, [(21, 71.40)]),
     ("rechnung_07.pdf", "Druckerei Vogt", "DV-615", 24, "Terminzettel, 1000 Stück", 2, 75.00, []),
     ("rechnung_08.pdf", "Reinigung Blitz", "RB-0427", 27, "Praxisreinigung April", 1, 380.00, [])]
buchungen = [(D(22), "Möbelhaus Ried", "Kartenzahlung", -299.00), (D(7), "Krankenkasse Vital", "Abrechnung März", 4812.60),
             (D(14), "Privatzahlung M. Albers", "Behandlung", 96.00), (D(23), "Krankenkasse Fürsorge", "Abrechnung März", 3377.15)]
liste = []
for datei, name, nr, t_, pos, menge, preis, zahlungen in R:
    netto = round(menge * preis, 2)
    brutto = round(netto * 1.19, 2)
    frist = "Bei Zahlung innerhalb von 10 Tagen 2 % Skonto, sonst 30 Tage ohne Abzug." if name == "Praxisbedarf Selm" else "Zahlbar innerhalb von 14 Tagen ohne Abzug."
    seite(f"{o}/{datei}", name, ["An die Praxis Beispiel, Musterweg 7, Lindental", f"Rechnung Nr. {nr}", f"Rechnungsdatum: {tag(D(t_))}"],
          [(pos, menge, preis)], [("Nettobetrag", netto), ("zzgl. 19 % USt", round(brutto - netto, 2)), ("Rechnungsbetrag", brutto)], [frist])
    buchungen += [(D(z), name, f"Rechnung {nr}", -b) for z, b in zahlungen]
    liste.append((name, nr, brutto))
with open(f"{o}/kontoauszug_april.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Buchungstag", "Name", "Verwendungszweck", "Betrag in EUR"])
    w.writerows([tag(d), n, v, de(b)] for d, n, v, b in sorted(buchungen))
with open(f"{o}/vorbereitung.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Anbieter", "Rechnungsnummer", "Rechnungsbetrag in EUR"])
    w.writerows([n, nr, de(425.20 if n == "Reinigung Blitz" else b)] for n, nr, b in liste)  # Zahlendreher, richtig ist 452,20
anlegen("T1", """Mach den Monatsabschluss für April 2026. Im Ordner liegen acht Eingangsrechnungen als PDF, der Kontoauszug kontoauszug_april.csv und die Vorbereitungsliste vorbereitung.csv aus der Buchhaltung. Maßgeblich sind die Rechnungen. Zahlungseingänge spielen keine Rolle.

Speichere das Ergebnis in abschluss.json mit genau diesem Aufbau:

{
 "offen": [{"anbieter": Name, "betrag": Betrag}],
 "falsch_bezahlt": [{"anbieter": Name, "differenz": Betrag}],
 "doppelt_bezahlt": [{"anbieter": Name, "betrag": Betrag}],
 "zahlung_ohne_rechnung": [{"name": Name, "betrag": Betrag}],
 "fehler_vorbereitung": [{"anbieter": Name, "falsch": Betrag, "richtig": Betrag}],
 "noch_zu_zahlen": Betrag
}

offen: Rechnungen, zu denen es keine Zahlung gibt. falsch_bezahlt: Rechnungen, bei denen zu viel oder zu wenig überwiesen wurde, ohne dass die Rechnung das erlaubt. doppelt_bezahlt: Rechnungen, die zweimal bezahlt wurden, mit dem Betrag, den wir zurückfordern. zahlung_ohne_rechnung: Ausgaben, zu denen keine Rechnung vorliegt. fehler_vorbereitung: Beträge in der Vorbereitungsliste, die nicht zur Rechnung passen. noch_zu_zahlen: alles, was wir den Anbietern noch schulden, ohne Rückforderungen abzuziehen.

Alle Beträge sind positive Zahlen mit Punkt, zum Beispiel 12.50. Gibt es zu einem Punkt nichts, bleibt die Liste leer. Ändere keine Originaldatei.""",
        {"offen": {"Reinigung Blitz": 452.20, "Druckerei Vogt": 178.50}, "falsch_bezahlt": {"IT-Service Halm": 100.00},
         "doppelt_bezahlt": {"Medizintechnik Arndt": 2380.00}, "zahlung_ohne_rechnung": {"Möbelhaus Ried": 299.00},
         "fehler_vorbereitung": {"Reinigung Blitz": [425.20, 452.20]}, "noch_zu_zahlen": 730.70, "skonto": "Praxisbedarf Selm"})

# T2 Angebotsvergleich
o = f"{Z}/aufgaben/T2/dateien"
os.makedirs(o)
with open(f"{o}/anforderungen.md", "w", encoding="utf-8") as f:
    f.write("""# Neue Tablets für die Praxis

Wir brauchen:

- fünf Tablets
- drei Jahre Garantie für jedes Gerät
- Einrichtung vor Ort
- Lieferung spätestens am 15. Mai 2026
- Gesamtpreis höchstens 6.000 Euro brutto, einschließlich Garantie, Einrichtung und Versand
""")
A = [("angebot_a.pdf", "Tablethaus Berger", "A", 780, 0, 450, 0, date(2026, 5, 8), False),
     ("angebot_b.pdf", "Technikhof Sommer", "B", 690, 60, 350, 40, date(2026, 5, 22), False),
     ("angebot_c.pdf", "Praxis-IT Wendel", "C", 829, 59, 550, 0, date(2026, 5, 5), True)]
preise = {}
for datei, name, k, stueck, garantie, einrichtung, versand, lieferung, brutto in A:
    posten = [("Tablet, 11 Zoll", 5, stueck)] + ([("Garantie auf drei Jahre, je Gerät", 5, garantie)] if garantie else [])
    posten += [("Einrichtung vor Ort, pauschal", 1, einrichtung)] + ([("Versand", 1, versand)] if versand else [])
    preise[k] = round(sum(m * p for _, m, p in posten) * (1 if brutto else 1.19), 2)
    schluss = ["Alle Preise enthalten 19 % USt." if brutto else "Alle Preise verstehen sich zuzüglich 19 % USt."]
    schluss += ["Drei Jahre Garantie sind im Gerätepreis enthalten."] if not garantie else ["Ohne die Garantieverlängerung gilt ein Jahr Garantie."]
    schluss += [] if versand else ["Der Versand ist kostenlos."]
    schluss += [f"Lieferung am {tag(lieferung)}."]
    seite(f"{o}/{datei}", name, ["An die Praxis Beispiel, Musterweg 7, Lindental", f"Angebot {k} vom 20.04.2026"], posten, [], schluss)
anlegen("T2", """Wir kaufen fünf Tablets für die Praxis. Die Anforderungen stehen in anforderungen.md, die drei Angebote A, B und C liegen als PDF im Ordner. Berechne für jedes Angebot den Gesamtpreis brutto mit allem, was wir laut Anforderungen brauchen. Prüfe, ob das Angebot alle Anforderungen erfüllt. Empfiehl das günstigste Angebot, das alles erfüllt.

Speichere das Ergebnis in vergleich.json mit genau diesem Aufbau:

{
 "angebote": {
  "A": {"gesamtpreis_brutto": Betrag, "erfuellt": "ja" oder "nein", "grund": Text},
  "B": ...,
  "C": ...
 },
 "empfehlung": "A", "B" oder "C",
 "abstand": Betrag
}

grund: Bei "nein" die Anforderung, die nicht erfüllt ist, sonst leer. abstand: So viel ist die Empfehlung günstiger als das nächste Angebot, das ebenfalls alles erfüllt. Beträge sind Zahlen mit Punkt, zum Beispiel 12.50. Ändere keine Originaldatei.""",
        {"preise": preise, "erfuellt": {"A": "ja", "B": "nein", "C": "ja"}, "empfehlung": "C", "abstand": round(preise["A"] - preise["C"], 2)})
print(preise, liste)
