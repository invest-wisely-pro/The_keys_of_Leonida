"""Posizioni più precise con i luoghi pubblicati da gtadb.org (licenza CC BY 4.0, https://map.gtadb.org).

gtadb.org chiede di non scaricare i dati dal sito ma dal repository GitHub: il workflow notturno fa una copia
parziale di https://github.com/rolux/gtadb.org (solo map/data/6/landmarks.json) e poi esegue

    python3 tools/luoghi_gtadb.py /tmp/gtadb/map/data/6/landmarks.json

Cosa fa:
1. Luoghi con il campo "lm" = [id del luogo gtadb, dx, dy]: riallinea "p" alla posizione di quel luogo
   (più lo spostamento dx, dy), così se gtadb.org corregge un punto, si corregge anche l'app.
2. Luoghi ancora "Zona indicativa" con parole chiave "lk" (tipo di posto in inglese: motel, marina, hangar...):
   cerca nei dintorni i luoghi gtadb con quel tipo nel nome e li scrive nel rapporto come proposte.
   Le proposte non entrano mai da sole nell'app: vanno controllate a mano.
Non legge né copia testi: usa solo nomi e coordinate dei luoghi, citando la fonte nell'app.
"""
import json
import math
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATI = BASE / 'leonida' / 'data.json'
RAPPORTO = BASE / 'tools' / 'rapporto_fonti.md'
# coordinate del gioco (gtadb) -> pixel dei tasselli (livello 0) -> base del poster 1650x2270 dell'app
SX, SY, TX, TY = 1.16225579, 1.15610693, 637.894473, 635.266234
RAGGIO = 60          # in punti del poster: circa il cerchio "zona indicativa"
SINONIMI = {
    'gas station': r'gas|fuel|xero|ltd|arrow', 'store': r'store|shop|mart|market|outlet|supply|liquor',
    'shop': r'store|shop|mart|market|outlet', 'bar': r'\bbar\b|tavern|pub|saloon|lounge',
    'restaurant': r'restaurant|diner|grill|cafe|kitchen|bistro|eatery', 'dock': r'dock|pier|marina|wharf|jetty',
    'marina': r'marina|dock|pier|boat', 'boathouse': r'boat|marina|dock', 'hangar': r'hangar|airfield|airport|air station',
    'airport': r'airport|airfield|air station', 'airstrip': r'airfield|airstrip|airport', 'motel': r'motel|inn|lodge',
    'hotel': r'hotel|resort|inn|suites', 'stadium': r'stadium|arena|field', 'raceway': r'raceway|speedway|track',
    'motocross': r'motocross|\bmx\b|dirt track|track', 'rv park': r'rv park|trailer park|campground|camp',
    'trailer': r'trailer|rv park', 'ranger station': r'ranger', 'police': r'police|sheriff', 'car wash': r'car wash',
    'flea market': r'flea|market', 'junkyard': r'junk|salvage|scrap', 'dessert': r'ice cream|dessert|sweets|candy|donut',
    'pizza': r'pizza', 'studio': r'studio|records', 'farm': r'farm|ranch|orchard', 'barn': r'barn|farm|ranch',
    'ranch': r'ranch|farm', 'warehouse': r'warehouse|storage|depot', 'construction site': r'construction',
    'resort': r'resort|hotel|club', 'campus': r'campus', 'country club': r'country club|golf', 'boatyard': r'boatyard|marina',
    'church': r'church|chapel', 'school': r'school|academy', 'mall': r'mall|plaza', 'memorial': r'memorial|cross|shrine',
    'bridge': r'bridge', 'reservoir': r'reservoir|dam', 'apartment': r'apartment|condo|residences|tower',
    'condo': r'condo|apartment|residences', 'club': r'club', 'pool': r'pool', 'cabin': r'cabin|lodge',
    'shack': r'shack|hut', 'hut': r'hut|shack', 'platform': r'platform|boardwalk|overlook',
}


def poster(gx, gy):
    X = (gx + 16384) / 32
    Y = (16384 - gy) / 32
    return round((4 * X - TX) / SX), round((4 * Y - TY) / SY)


def main():
    if len(sys.argv) < 2 or not Path(sys.argv[1]).exists():
        print('File dei luoghi gtadb non trovato: salto.')
        return 0
    lm = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    punti = {k: (v[0], poster(*v[1])) for k, v in lm.items() if isinstance(v, list) and len(v) > 1 and v[1] and len(v[1]) == 2}
    dati = json.loads(DATI.read_text(encoding='utf-8'))
    spostati, persi, proposte, fermi = [], [], [], []
    for d in dati['luoghi']:
        if d.get('lm'):
            i, dx, dy = (d['lm'] + [0, 0])[:3]
            if i not in punti:
                persi.append(f'{d["n"]} ({i})')
                continue
            nuovo = [punti[i][1][0] + dx, punti[i][1][1] + dy]
            if d.get('p') != nuovo and d.get('jr'):
                # punto già controllato con i dati di gioco di GTAVIMap: non lo sposto da solo
                fermi.append(f'{d["n"]}: resta {d.get("p")}, gtadb indicherebbe {nuovo} ({punti[i][0]})')
            elif d.get('p') != nuovo:
                spostati.append(f'{d["n"]}: {d.get("p")} → {nuovo} ({punti[i][0]})')
                d['p'] = nuovo
        elif d.get('p') and 'Zona indicativa' in d.get('tags', []) and d.get('lk'):
            pat = re.compile('|'.join(SINONIMI.get(k, re.escape(k)) for k in d['lk']), re.I)
            vicini = []
            for i, (nome, (x, y)) in punti.items():
                dist = math.hypot(x - d['p'][0], y - d['p'][1])
                if dist <= RAGGIO and pat.search(nome) and not nome.startswith('?'):
                    vicini.append((dist, i, nome))
            if vicini:
                vicini.sort()
                proposte.append(f'- **{d["n"]}** ({", ".join(d["lk"])}): ' +
                                '; '.join(f'{n} [{i}]' for _, i, n in vicini[:3]))
    DATI.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    righe = ['', '## Posizioni da gtadb.org (CC BY 4.0)', '',
             f'Luoghi gtadb letti: {len(punti)}. Luoghi dell\'app agganciati a un punto gtadb: {sum(1 for d in dati["luoghi"] if d.get("lm"))}.', '',
             '### Spostati perché gtadb.org ha corretto il punto', ''] + ([f'- {s}' for s in spostati] or ['- nessuno'])
    righe += ['', '### Punti gtadb spariti (controllare a mano)', ''] + ([f'- {s}' for s in persi] or ['- nessuno'])
    righe += ['', '### Non spostati: punto controllato con i dati di GTAVIMap (decidere a mano)', ''] + ([f'- {s}' for s in fermi] or ['- nessuno'])
    righe += ['', '### Proposte per rendere precisa una "zona indicativa" (da controllare a mano)', ''] + (proposte or ['- nessuna'])
    with RAPPORTO.open('a', encoding='utf-8') as f:
        f.write('\n'.join(righe) + '\n')
    print(f'gtadb: {len(punti)} luoghi, {len(spostati)} spostati, {len(proposte)} proposte.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
