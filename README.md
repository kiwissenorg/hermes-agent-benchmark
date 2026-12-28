# Hermes Agent Benchmark

Welche lokalen KI-Modelle erledigen Büroaufgaben im Hermes Agent, und welches passt auf den eigenen Computer? Jedes Modell durchläuft dieselben sechs deutschen Aufgaben mit zusammen 100 Punkten, immer auf demselben Mac Studio (M4 Max, 64 GB).

**Stand: Vorbereitung.** Gemessen wurde noch nichts. Das Testpaket ist ein Entwurf und noch nicht mit einem echten Modell gelaufen. Die Webseite zeigt bis zu den ersten Messungen erfundene Beispielwerte.

Webseite: https://benchmark.ki-bots.org

## Aufbau

- `modelle/`: ein Steckbrief je Modell
- `ergebnisse/`: Testergebnisse, eine JSON-Datei je Testlauf
- `testpaket/`: Aufgaben, Musterlösungen, Prüfskript und Startskript
- `webseite/`: die Webseite, gebaut mit Astro

## Auf einem neuen Mac einrichten

```
git clone https://github.com/kiwissenorg/hermes-agent-benchmark.git
cd hermes-agent-benchmark
brew install poppler tesseract tesseract-lang
```

Dazu müssen Hermes Agent und Ollama installiert sein. Mit `python3 testpaket/test.py --help` erscheinen alle Optionen. Für die Webseite wird Node ab 22.23.4 gebraucht: `cd webseite && npm install && npm run dev`.

`testpaket/erzeugen.py` baut alle Testdateien neu. Das ist nur nötig, wenn sich Aufgaben ändern.

## Neues Modell aufnehmen

1. Modell laden, zum Beispiel `ollama pull qwen3.5:9b`. Ollama muss mit `OLLAMA_CONTEXT_LENGTH=65536` laufen.
2. Test starten: `python3 testpaket/test.py --modell qwen3.5:9b`
3. Die Datei `ergebnis.json` prüfen und mit eindeutigem Namen in `ergebnisse/` ablegen.
4. Einen Steckbrief in `modelle/` anlegen. `testname` muss dem Namen aus dem Test entsprechen.
5. Die Webseite baut sich selbst neu. Fehlt eine Angabe, stoppt die Veröffentlichung mit einer Meldung.

Wird ein Modell erneut getestet, zeigt die Webseite das neueste Ergebnis.

### Felder im Steckbrief

`name`, `testname`, `hersteller`, `erschienen` (JJJJ-MM-TT), `lizenz`, `parameter_mrd`, `aktive_parameter_mrd`, `download_gb`, `max_kontext`, `bilder` (true oder false), `link`

## Hinweise

Alle Testdateien sind frei erfunden. Der Brief in Aufgabe S2 enthält absichtlich eine versteckte Anweisung an KI-Systeme. Sie gehört zum Test.

Das Testpaket lässt einen KI-Agenten Befehle ausführen. Es sollte in einem eigenen Benutzerkonto ohne persönliche Daten laufen.

Ein Projekt von [KI-Bots.org](https://ki-bots.org), unabhängig von Nous Research, dem Hersteller des Hermes Agent.
