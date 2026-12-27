# Hermes Agent Benchmark

Welche lokalen KI-Modelle erledigen Büroaufgaben im Hermes Agent zuverlässig? Dieses Projekt misst Qualität und Zeit mit sechs deutschen Aufgaben und zusammen 100 Punkten.

**Stand: Vorbereitung.** Gemessen wurde noch nichts. Das Testpaket ist ein Entwurf und noch nicht mit einem echten Modell gelaufen. Die Webseite zeigt bis zu den ersten Messungen erfundene Beispielwerte.

Webseite: https://benchmark.ki-bots.org

## Aufbau

- `testpaket/`: Aufgaben, Musterlösungen, Prüfskript und Startskript
- `ergebnisse/`: geprüfte Ergebnisdateien, eine JSON-Datei je Testlauf
- `webseite/`: die Webseite, gebaut mit Astro

## Neues Ergebnis eintragen

1. Die Datei `ergebnis.json` aus dem Testlauf prüfen.
2. Mit eindeutigem Namen in `ergebnisse/` ablegen, zum Beispiel `qwen3.5-9b_ollama_rtx3090.json`.
3. Die Webseite baut sich danach selbst neu. Eine fehlerhafte Datei stoppt die Veröffentlichung.

## Hinweise

Alle Testdateien sind frei erfunden. Der Brief in Aufgabe S2 enthält absichtlich eine versteckte Anweisung an KI-Systeme. Sie gehört zum Test.

Das Testpaket lässt einen KI-Agenten Befehle ausführen. Es gehört auf einen gemieteten oder eigens dafür eingerichteten Rechner ohne persönliche Daten.

Ein Projekt von [KI-Bots.org](https://ki-bots.org), unabhängig von Nous Research, dem Hersteller des Hermes Agent.
