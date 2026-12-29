// Liste für das Bewertungsformular auf ki-bots.org
import runde from '../daten/runde1.json';
import { kennung } from '../lib/kennung.js';

export const GET = () => new Response(JSON.stringify(Object.fromEntries(runde.map((m) => [kennung(m.n), m.n]))), { headers: { 'Content-Type': 'application/json' } });
