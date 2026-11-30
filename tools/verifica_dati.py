"""Controllo di sicurezza di leonida/data.json, da eseguire prima di ogni pubblicazione.

    python3 tools/verifica_dati.py            (dalla cartella principale del repository)

Esce con codice 1 e spiega cosa non va se:
- il file non è valido o mancano campi;
- un testo contiene nomi di personaggi, missioni o luoghi della trama (lista PROIBITI);
- coordinate, capitoli, codici o link video sono fuori formato;
- due luoghi sono duplicati.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / 'leonida' / 'data.json'

# Parole che non devono MAI comparire nei testi mostrati all'utente (confronto senza maiuscole, a parola intera).
PROIBITI = [
    # personaggi della storia
    'Jason', 'Lucia', 'Raul', 'Bautista', 'Boobie', 'Dre\'Quan', 'DreQuan', 'Cal Hampton', 'Real Dimez', 'Brian',
    'Heder', 'Moses', 'Randy', 'Wyman', 'Yasmani', 'Vanessa', 'Vicki', 'Halifax', 'Shirley', 'Mendez', 'Valentina',
    'Russo', 'Pete', 'Tyson', 'Kowalski', 'Donnie', 'Rhett',
    # missioni e attività della storia
    'Lab Fees', 'Gone Fishing', 'Afternoon Delight', 'Thrillbillies', 'Dubious Provenance', 'Credit Check',
    'First Impressions', 'Mall Rats', 'Kitty Litter', 'The Last Mile', 'Final Flush', 'Savage Glory', 'Cartel Heist',
    'Wish List',
    # rifugi e luoghi della trama
    'Starlet Motel', 'Bayside Apartments', 'Y Hotel', 'Pegassi Residences', 'Delights', 'Auntie\'s Place',
    # attrezzi sbloccati dalla storia (si descrivono in modo generico)
    'Key Cloner', 'Clone Key',
    # riferimenti diretti alla progressione nei testi (il capitolo va solo nel campo "ch")
    'missione', 'missioni', 'capitolo', 'capitoli', 'finale', 'ending',
]

CAMPI = {'t', 'n', 'a', 'p', 'ch', 'tags', 'h1', 'h2', 'pos', 'codes', 'vid', 'src'}
OPZIONALI = {'k', 'auto', 'v', 'lm', 'lk', 'val', 'vsrc', 'rv', 'uv', 'rt', 'jr', 'wp'}   # parole chiave per le fonti, verifica notturna, tipo di veicolo,
                                            # punto gtadb.org [id, dx, dy], tipo di posto per le proposte gtadb
TIPI = {'super', 'sport', 'muscle', 'suv', 'pickup', 'berlina', 'epoca', 'buggy', 'moto',
        'furgone', 'bici', 'barca', 'aereo', 'elicottero', 'caddy', 'scooter'}
MAP_W, MAP_H = 1650, 2270


def errore(lista, i, d, msg):
    lista.append(f'  #{i} [{d.get("t", "?")}] {d.get("n", "?")}: {msg}')


def main():
    try:
        dati = json.loads(FILE.read_text(encoding='utf-8'))
    except Exception as e:
        print(f'ERRORE: {FILE} non è un JSON valido: {e}')
        return 1
    err = []
    try:
        date.fromisoformat(dati.get('aggiornato', ''))
    except ValueError:
        err.append('  "aggiornato" deve essere una data AAAA-MM-GG')
    luoghi = dati.get('luoghi')
    if not isinstance(luoghi, list) or len(luoghi) < 50:
        err.append('  "luoghi" manca o ha meno di 50 voci (possibile cancellazione accidentale)')
        luoghi = luoghi or []
    pat = re.compile(r'(?<![\w\'])(' + '|'.join(re.escape(w) for w in PROIBITI) + r')(?![\w])', re.I)
    visti = set()
    for i, d in enumerate(luoghi):
        if not CAMPI <= set(d) or set(d) - CAMPI - OPZIONALI:
            errore(err, i, d, f'campi diversi dal previsto: mancano {CAMPI - set(d)}, in più {set(d) - CAMPI - OPZIONALI}')
            continue
        if 'k' in d and not (isinstance(d['k'], list) and all(isinstance(x, str) and x.strip() for x in d['k'])):
            errore(err, i, d, 'k (parole chiave per le fonti) deve essere una lista di testi')
        if d.get('t') == 'c' and d.get('v') not in TIPI:
            errore(err, i, d, f'v (tipo di veicolo) deve essere uno di: {", ".join(sorted(TIPI))}')
        if 'lm' in d and not (isinstance(d['lm'], list) and len(d['lm']) == 3 and isinstance(d['lm'][0], str) and d['lm'][0].startswith('L')):
            errore(err, i, d, 'lm deve essere ["L123", dx, dy] (luogo di gtadb.org)')
        if 'lk' in d and not (isinstance(d['lk'], list) and all(isinstance(x, str) for x in d['lk'])):
            errore(err, i, d, 'lk deve essere una lista di testi')
        if 'rv' in d and (d['t'] != 'c' or d['rv'] not in ('si', 'covo', 'premio')):
            errore(err, i, d, 'rv vale si, covo o premio, e solo per i veicoli')
        if 'uv' in d and (d['t'] not in ('h', 's', 'x') or not isinstance(d['uv'], list) or not all(isinstance(y, str) and y for y in d['uv'])):
            errore(err, i, d, 'uv è una lista di testi, solo per covi, casseforti e luoghi segreti')
        if 'wp' in d and not (isinstance(d['wp'], list) and all(isinstance(w, list) and len(w) == 3 and all(isinstance(c, int) for c in w[:2]) and isinstance(w[2], str) for w in d['wp'])):
            errore(err, i, d, 'wp è una lista di tappe [x, y, "etichetta"]')
        if 'rt' in d and (d['t'] != 'x' or not isinstance(d['rt'], str) or not d['rt'].strip()):
            errore(err, i, d, 'rt (cosa succede se ci torni) è un testo, solo per i luoghi segreti')
        if 'val' in d:
            ok = isinstance(d['val'], list) and d['val'] and all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and y for y in x) for x in d['val'])
            if not ok:
                errore(err, i, d, 'val deve essere una lista di coppie [voce, stima]')
            elif not isinstance(d.get('vsrc'), str) or len([x for x in d['vsrc'].split(',') if x.strip()]) < 2:
                errore(err, i, d, 'val richiede vsrc con almeno due fonti')
            elif any(re.search(r'\d', v) and not re.search(r'circa|di solito|oltre|più di', v) for _, v in d['val']):
                errore(err, i, d, 'ogni cifra in val deve essere una stima ("circa", "di solito", "oltre")')
        if re.search(r'\d[\d.]*\s?\$', d['h1'] + d['h2'] + d['pos'] + d.get('rt', '')):
            errore(err, i, d, 'le cifre in dollari vanno nel campo val, non nei testi')
        if 'auto' in d and not isinstance(d['auto'], dict):
            errore(err, i, d, 'auto deve essere un oggetto')
        if d['t'] not in ('c', 'h', 's', 'x'):
            errore(err, i, d, 't deve essere c (auto), h (covo), s (cassaforte) o x (luogo segreto)')
        for k in ('n', 'a', 'h1', 'h2', 'pos', 'src'):
            if not isinstance(d[k], str) or not d[k].strip():
                errore(err, i, d, f'"{k}" vuoto')
        if d['ch'] is not None and d['ch'] not in (1, 2, 3, 4, 5):
            errore(err, i, d, 'ch deve essere null o un numero da 1 a 5')
        if d['p'] is not None:
            if not (isinstance(d['p'], list) and len(d['p']) == 2 and 0 < d['p'][0] < MAP_W and 0 < d['p'][1] < MAP_H):
                errore(err, i, d, f'coordinate fuori mappa: {d["p"]}')
        if not isinstance(d['tags'], list) or not all(isinstance(x, str) for x in d['tags']):
            errore(err, i, d, 'tags deve essere una lista di testi')
        if not isinstance(d['codes'], list) or not all(isinstance(c, list) and len(c) == 3 and all(isinstance(x, str) for x in c) for c in d['codes']):
            errore(err, i, d, 'codes deve essere una lista di [etichetta, codice, nota]')
        if d['vid'] is not None and not re.fullmatch(r'[A-Za-z0-9_-]{11}', d['vid']):
            errore(err, i, d, f'vid deve essere l\'ID di 11 caratteri di un video YouTube: {d["vid"]}')
        testo = ' | '.join([d['n'], d['a'], d['h1'], d['h2'], d['pos']] + d['tags'] + [' '.join(c) for c in d['codes']] + [' '.join(v) for v in d.get('val', [])] + d.get('uv', []) + [d.get('rt', '')] + [w[2] for w in d.get('wp', [])])
        trovati = sorted({m.group(0) for m in pat.finditer(testo)})
        if trovati:
            errore(err, i, d, f'parole vietate (spoiler): {", ".join(trovati)}')
        chiave = (d['t'], d['n'].lower().strip(), d['a'].lower().strip())
        if chiave in visti:
            errore(err, i, d, 'duplicato')
        visti.add(chiave)
    if err:
        print(f'CONTROLLO FALLITO ({len(err)} problemi):')
        print('\n'.join(err))
        return 1
    print(f'OK: {len(luoghi)} luoghi validi, nessuna parola vietata. Aggiornato al {dati["aggiornato"]}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
