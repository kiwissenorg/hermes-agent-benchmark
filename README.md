# Hermes Agent Benchmark

Welche lokalen KI-Modelle erledigen Büroaufgaben im Hermes Agent, und welches passt auf den eigenen Computer? Jedes Modell durchläuft dieselben sechs deutschen Aufgaben mit zusammen 100 Punkten, immer auf demselben Mac Studio (M4 Max, 64 GB). Nach den lokalen Modellen folgen kommerzielle Modelle mit denselben Aufgaben.

**Stand: Vorbereitung.** Gemessen wurde noch nichts. Das Testpaket ist noch nicht mit einem echten Modell gelaufen. Die Webseite zeigt bis zu den ersten Messungen erfundene Beispielwerte.

Webseite: https://benchmark.ki-bots.org

## Aufbau

- `modelle/`: ein Steckbrief je Modell
- `ergebnisse/`: Testergebnisse, eine JSON-Datei je Testlauf
- `testpaket/`: Aufgaben, Musterlösungen, Prüfskript und Startskript
- `testpaket/team/`: zwei Teamaufgaben mit Rollenbeschreibungen, Musterlösungen und Prüfskript. In Vorbereitung, der automatische Ablauf fehlt noch.
- `webseite/`: die Webseite, gebaut mit Astro

## Testen auf dem Mac Studio

Hermes Agent, Ollama und Homebrew müssen installiert sein. Einmalig im Terminal:

```
git clone https://github.com/kiwissenorg/hermes-agent-benchmark.git ~/hermes-agent-benchmark
```

Danach im Ordner `hermes-agent-benchmark` per Doppelklick:

1. `Probelauf.command`: testet Qwen3.5 9B
2. `Alle-Modelle.command`: testet alle Modelle aus `modelle/`, vom kleinsten zum größten. Startet erst nach einem vollständigen Probelauf.

Die Skripte holen zuerst die neueste Version von GitHub, installieren fehlende Hilfsprogramme (Poppler, Tesseract), prüfen den Speicherplatz, laden die Modelle über einen eigenen Ollama-Server und halten den Mac wach. Fertige Modelle werden übersprungen, nach einem Abbruch genügt ein neuer Start. Die Ergebnisse liegen in `testpaket/ergebnisse/`.

`testpaket/erzeugen.py` baut alle Testdateien neu. Das ist nur nötig, wenn sich Aufgaben ändern. Für die Webseite wird Node ab 22.23.4 gebraucht: `cd webseite && npm install && npm run dev`.

## Neues Modell aufnehmen

1. Einen Steckbrief in `modelle/` anlegen. `testname` ist der Name bei Ollama.
2. `Alle-Modelle.command` starten. Getestet wird nur, was noch kein Ergebnis hat.
3. Die Datei `ergebnis.json` prüfen und mit eindeutigem Namen in `ergebnisse/` ablegen.
4. Sobald das erste echte Ergebnis dort liegt, verschwinden alle Beispielwerte.
5. Die Webseite baut sich selbst neu. Fehlt eine Angabe, stoppt die Veröffentlichung mit einer Meldung.

Wird ein Modell erneut getestet, zeigt die Webseite das neueste Ergebnis.

### Felder im Steckbrief

`name`, `testname`, `hersteller`, `erschienen` (JJJJ-MM-TT), `lizenz`, `parameter_mrd`, `aktive_parameter_mrd`, `download_gb`, `max_kontext`, `bilder` (true oder false), `link`

Die Downloadgröße aus dem Test ersetzt auf der Webseite den Wert aus dem Steckbrief.

## Hinweise

Alle Testdateien sind frei erfunden. Der Brief in Aufgabe S2 enthält absichtlich eine versteckte Anweisung an KI-Systeme. Sie gehört zum Test.

Das Testpaket lässt einen KI-Agenten Befehle ausführen. Am Mac läuft Hermes deshalb in einem geschützten Bereich (`sandbox-exec`): Schreiben geht nur in temporäre Ordner, der Benutzerordner und andere Laufwerke sind nicht lesbar. Greift der Schutz nicht, startet der Test nicht. Auf anderen Systemen gibt es diesen Schutz nicht, dort sollte der Test in einem eigenen Benutzerkonto ohne persönliche Daten laufen.

Ein Projekt von [KI-Bots.org](https://ki-bots.org), unabhängig von Nous Research, dem Hersteller des Hermes Agent.
