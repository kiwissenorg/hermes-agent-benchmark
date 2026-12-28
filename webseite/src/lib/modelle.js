// Verbindet die Steckbriefe (modelle/) mit dem jeweils neuesten Testergebnis (ergebnisse/).
// Fehlt etwas, bricht der Bau mit einer klaren Meldung ab, damit keine kaputte Karte online geht.
import fs from 'node:fs';
import path from 'node:path';
import { aufgaben } from './aufgaben.js';

const lies = (ordner) => !fs.existsSync(ordner) ? [] : fs.readdirSync(ordner).filter((f) => f.endsWith('.json')).sort().map((f) => {
  try { return [f, JSON.parse(fs.readFileSync(path.join(ordner, f), 'utf8'))]; }
  catch { throw new Error(`${f}: kein gültiges JSON`); }
});
const stopp = (datei, grund) => { throw new Error(`${datei}: ${grund}`); };

// Bestanden: in allen Durchläufen mindestens 90 % der Punkte. Teilweise: im Mittel mindestens die Hälfte.
export const stand = (a) => (a.immer_gelungen ? 'ja' : a.punkte >= a.von / 2 ? 'teils' : 'nein');

function karte(datei, m, e) {
  for (const k of ['name', 'testname', 'hersteller', 'erschienen', 'lizenz', 'parameter_mrd', 'aktive_parameter_mrd', 'download_gb', 'max_kontext', 'link'])
    if (!m[k]) stopp(datei, `Feld "${k}" fehlt`);
  if (typeof m.bilder !== 'boolean') stopp(datei, 'Feld "bilder" muss true oder false sein');
  if (!e.speicherbedarf_gb) stopp(datei, 'Im Ergebnis fehlt der Speicherbedarf');
  const je = Object.fromEntries(e.auswertung.aufgaben.map((a) => [a.aufgabe, a]));
  if (e.abgebrochen || aufgaben.some((a) => !je[a.id])) stopp(datei, 'Der Test ist nicht vollständig');
  // Das Ordnerbild zeigt den mittleren Lauf von "Rechnungen sortieren"
  const m1 = e.laeufe.filter((l) => l.aufgabe === 'M1').sort((a, b) => a.punkte - b.punkte);
  const rechnungen = Object.values(m1[Math.floor((m1.length - 1) / 2)].rechnungen);
  const ordner = ['2026-01', '2026-02', '2026-03'].map((monat) => ({ monat, belege: rechnungen.filter((r) => r.monat === monat).map((r) => r.richtig) }));
  return {
    ...m, download_gb: e.download_gb || m.download_gb, id: datei.replace(/\.json$/, ''), ordner, richtig: rechnungen.filter((r) => r.richtig).length,
    aufgaben: aufgaben.map((a) => ({ id: a.id, titel: a.titel, ...je[a.id], stand: stand(je[a.id]) })),
    punkte: e.auswertung.punkte, minuten: e.auswertung.minuten, ram: e.speicherbedarf_gb,
    aufwand: m.aktive_parameter_mrd <= 5 ? 'niedrig' : m.aktive_parameter_mrd <= 15 ? 'mittel' : 'hoch',
    tempo: e.tempo?.token_pro_s, ersterToken: e.tempo?.erster_token_s, laufzeit: e.laufzeit, hermes: e.hermes_version,
    kontext: e.kontext, getestet: e.datum.slice(0, 10), computer: `${e.computer.prozessor}, ${e.computer.ram_gb} GB`,
  };
}

const wurzel = path.resolve(process.cwd(), '..');
const ergebnisse = lies(path.join(wurzel, 'ergebnisse')).map(([, d]) => d).sort((a, b) => a.datum.localeCompare(b.datum));
const echte = lies(path.join(wurzel, 'modelle')).flatMap(([f, m]) => {
  const e = ergebnisse.findLast((x) => x.modell === m.testname);
  if (!e) console.warn(`${f}: noch kein Ergebnis, Modell erscheint nicht auf der Seite`);
  return e ? [karte(f, m, e)] : [];
});
export const nurBeispiele = echte.length === 0;
export const modelle = (nurBeispiele ? lies(path.resolve(process.cwd(), 'src/beispiele')).map(([f, d]) => karte(f, d.modell, d.ergebnis)) : echte)
  .sort((a, b) => b.punkte - a.punkte || a.minuten - b.minuten);
