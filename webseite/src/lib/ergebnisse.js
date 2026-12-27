// Liest die Ergebnisdateien des Testpakets. Fehlt etwas, bricht der Bau mit einer klaren Meldung ab,
// damit keine kaputte Datei online geht.
import fs from 'node:fs';
import path from 'node:path';
import { aufgaben, stufen } from './aufgaben.js';

const klassen = [8, 12, 16, 24, 32, 48, 64, 96, 128];

function lies(ordner) {
  if (!fs.existsSync(ordner)) return [];
  return fs.readdirSync(ordner).filter((f) => f.endsWith('.json')).sort().map((f) => {
    const stopp = (grund) => { throw new Error(`Ergebnisdatei ${f}: ${grund}`); };
    let d;
    try { d = JSON.parse(fs.readFileSync(path.join(ordner, f), 'utf8')); } catch { stopp('kein gültiges JSON'); }
    for (const k of ['modell', 'laufzeit', 'herkunft', 'datum', 'computer', 'auswertung', 'laeufe']) if (!d[k]) stopp(`Feld "${k}" fehlt`);
    if (d.abgebrochen) stopp('Der Test wurde vorzeitig beendet');
    if (!['selbst gemessen', 'gemietet', 'von Usern'].includes(d.herkunft)) stopp(`unbekannte Herkunft "${d.herkunft}"`);
    return aufbereiten(d, f.replace(/\.json$/, ''));
  });
}

function aufbereiten(d, id) {
  const je = Object.fromEntries(d.auswertung.aufgaben.map((a) => [a.aufgabe, a]));
  const vollstaendig = aufgaben.every((a) => je[a.id]);
  // Das Ordnerbild zeigt den mittleren Lauf von "Rechnungen sortieren"
  const m1 = d.laeufe.filter((l) => l.aufgabe === 'M1').sort((a, b) => a.punkte - b.punkte);
  const lauf = m1[Math.floor((m1.length - 1) / 2)];
  const ordner = ['2026-01', '2026-02', '2026-03'].map((monat) => ({
    monat, belege: Object.values(lauf?.rechnungen ?? {}).filter((r) => r.monat === monat).map((r) => r.richtig),
  }));
  const karte = Number(/(\d+)\s*MiB/.exec(d.computer.grafik ?? '')?.[1] ?? 0) / 1024;
  const gemessen = (d.grafikspeicher_max_mb ?? 0) / 1024;
  const gb = gemessen || karte || d.computer.ram_gb || 0;
  return {
    id, modell: d.modell, laufzeit: d.laufzeit, herkunft: d.herkunft, datum: d.datum.slice(0, 10), vollstaendig,
    punkte: d.auswertung.punkte, von: d.auswertung.von, minuten: d.auswertung.minuten, stabil: d.auswertung.immer_gelungen,
    stufen: stufen.map((s) => {
      const a = aufgaben.filter((x) => x.stufe === s && je[x.id]);
      return { name: s, punkte: a.reduce((n, x) => n + je[x.id].punkte, 0), von: a.reduce((n, x) => n + x.punkte, 0) };
    }).filter((s) => s.von),
    aufgaben: d.auswertung.aufgaben, ordner, richtig: ordner.flatMap((o) => o.belege).filter(Boolean).length,
    speicher: klassen.find((k) => k >= gb - 0.5) ?? 128, speicherGemessen: Boolean(gemessen),
    tempo: d.tempo?.token_pro_s, ersterToken: d.tempo?.erster_token_s,
    computer: [d.computer.prozessor, d.computer.ram_gb && `${d.computer.ram_gb} GB RAM`].filter(Boolean).join(', '),
    grafik: d.computer.grafik, hermes: d.hermes_version, kontext: d.kontext,
  };
}

const echte = lies(path.resolve(process.cwd(), '../ergebnisse'));
export const nurBeispiele = echte.length === 0;
export const ergebnisse = nurBeispiele ? lies(path.resolve(process.cwd(), 'src/beispiele')) : echte;
