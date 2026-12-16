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
    err += controlla_livelli(pat)
    if err:
        print(f'CONTROLLO FALLITO ({len(err)} problemi):')
        print('\n'.join(err))
        return 1
    print(f'OK: {len(luoghi)} luoghi validi, nessuna parola vietata. Aggiornato al {dati["aggiornato"]}.')
    return 0


def controlla_livelli(pat):
    """Controlla anche i file aggiornati di notte (collezionabili, casseforti a tastierino, zone, foto): se uno è rotto,
    il workflow si ferma prima di pubblicare e l'app resta com'era."""
    err = []
    base = Path(__file__).resolve().parent.parent / 'leonida'

    def leggi(nome):
        f = base / nome
        if not f.exists():
            return None
        try:
            return json.loads(f.read_text(encoding='utf-8'))
        except Exception as e:
            err.append(f'{nome}: non è un JSON valido ({e})')
            return None

    def dentro(x, y):
        return isinstance(x, (int, float)) and isinstance(y, (int, float)) and -200 < x < MAP_W + 200 and -200 < y < MAP_H + 200

    ex = leggi('extra.json')
    if ex:
        ng, nz, chiavi = len(ex.get('gruppi', [])), len(ex.get('zone', [])), set()
        if ng == 0 or nz != 6 or len(ex.get('p', [])) < 100:
            err.append(f'extra.json: struttura inattesa (gruppi {ng}, zone {nz}, punti {len(ex.get("p", []))})')
        for c in ex.get('p', []):
            if not (isinstance(c, list) and len(c) >= 6 and dentro(c[0], c[1]) and isinstance(c[2], int) and 0 <= c[2] < ng
                    and isinstance(c[3], int) and 0 <= c[3] < nz and isinstance(c[5], str) and c[5]):
                err.append(f'extra.json: punto non valido {str(c)[:80]}')
                continue
            if c[5] in chiavi:
                err.append(f'extra.json: chiave doppia {c[5]}')
            chiavi.add(c[5])
            testo = ' '.join(str(v) for v in c[4:8] if isinstance(v, str))
            if pat.search(testo):
                err.append(f'extra.json: parole vietate in {testo[:60]}')
        for g in ex.get('gruppi', []):
            if pat.search(g.get('nome', '') + ' ' + g.get('nota', '')):
                err.append(f'extra.json: parole vietate nel gruppo {g.get("nome")}')
    tr = leggi('trucchi.json')
    if tr:
        cats = {c[0] for c in tr.get('cat', []) if isinstance(c, list) and len(c) == 2}
        ids = set()
        for d in tr.get('t', []):
            nome = str(d.get('n', '?'))[:40]
            if not (isinstance(d.get('s'), list) and d['s'] and all(isinstance(x, str) and x.strip() for x in d['s'])
                    and all(isinstance(d.get(k), str) and d[k].strip() for k in ('id', 'n', 'h', 'src'))
                    and d.get('c') in cats and d.get('ch') in (1, 2, 3, 4, 5) and d.get('f') in (1, 2)):
                err.append(f'trucchi.json: scheda non valida {nome}')
                continue
            if d['id'] in ids:
                err.append(f'trucchi.json: id doppio {d["id"]}')
            ids.add(d['id'])
            testo = ' | '.join([d['n'], d['h'], d.get('nota', ''), d['src']] + d['s'])
            trov = sorted({m.group(0) for m in pat.finditer(testo)})
            if trov:
                err.append(f'trucchi.json: parole vietate in «{nome}»: {", ".join(trov)}')
    gi = leggi('gioco.json')
    if gi:
        if not isinstance(gi.get('f'), dict):
            err.append('gioco.json: struttura inattesa')
        else:
            for k, v in gi['f'].items():
                if not (isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and y for y in x) for x in v)):
                    err.append(f'gioco.json: voce non valida {k}')
                    continue
                for f, cr in v:
                    if not re.fullmatch(r'[a-z0-9-]+\.jpg', f) or not (base / 'gioco' / f).exists():
                        err.append(f'gioco.json: manca la foto {f}')
                    if pat.search(cr):
                        err.append(f'gioco.json: parole vietate in {k}')
    au = leggi('auto.json')
    if au:
        if not all(isinstance(au.get(k), dict) for k in ('m', 'u', 'foto')):
            err.append('auto.json: struttura inattesa')
        else:
            for k, v in list(au['m'].items()) + list(au['u'].items()):
                if not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0] and v[1] in (1, 2)):
                    err.append(f'auto.json: voce non valida {k}')
                elif pat.search(v[0]):
                    err.append(f'auto.json: parole vietate in {k}')
            for k, v in au['foto'].items():
                if not (isinstance(v, list) and len(v) == 4 and all(isinstance(x, str) for x in v)):
                    err.append(f'auto.json: foto non valida {k}')
                elif not (base / 'auto' / v[0]).exists():
                    err.append(f'auto.json: manca la foto {v[0]}')
    mo = leggi('modelli.json')
    if mo:
        if not isinstance(mo.get('m'), list) or len(mo['m']) < 20:
            err.append('modelli.json: struttura inattesa')
        for r in mo.get('m', []):
            if not (isinstance(r, list) and len(r) >= 3 and isinstance(r[0], str) and r[0] and isinstance(r[2], list)
                    and len(r[2]) >= 2 and len(r[2]) % 2 == 0 and all(dentro(r[2][i], r[2][i + 1]) for i in range(0, len(r[2]), 2))):
                err.append(f'modelli.json: modello non valido {str(r)[:80]}')
                continue
            if pat.search(r[0] + ' ' + str(r[1])):
                err.append(f'modelli.json: parole vietate in {r[0]}')
        if pat.search(str(mo.get('nota', ''))):
            err.append('modelli.json: parole vietate nella nota')
    sf = leggi('casseforti.json')
    if sf:
        chiavi = set()
        if len(sf.get('zone', [])) != 6 or len(sf.get('c', [])) < 50:
            err.append('casseforti.json: struttura inattesa')
        for c in sf.get('c', []):
            if not (isinstance(c, list) and len(c) >= 8 and dentro(c[0], c[1]) and isinstance(c[2], int) and 0 <= c[2] < 6
                    and c[4] in ('c', 'p', 'r', 'n', 'u') and isinstance(c[3], str) and c[3]):
                err.append(f'casseforti.json: cassaforte non valida {str(c)[:80]}')
                continue
            if c[4] in ('c', 'p') and not re.fullmatch(r'\d{3,6}(/\d{3,6})*', str(c[5])):
                err.append(f'casseforti.json: codice non valido {c[3]}: {c[5]}')
            if c[3] in chiavi:
                err.append(f'casseforti.json: chiave doppia {c[3]}')
            chiavi.add(c[3])
            if pat.search(' '.join(str(v) for v in c[7:10] if isinstance(v, str))):
                err.append(f'casseforti.json: parole vietate in {c[3]}')
    zo = leggi('zone.json')
    if zo and not (zo.get('nx', 0) * zo.get('ny', 0) > 0 and len(zo.get('zone', [])) == 6 and zo.get('quartieri')):
        err.append('zone.json: struttura inattesa')
    fo = leggi('foto.json')
    if fo:
        for r in fo.get('f', []):
            if not (isinstance(r, list) and len(r) == 4 and re.fullmatch(r'L\d+', str(r[0])) and dentro(r[1], r[2])):
                err.append(f'foto.json: voce non valida {str(r)[:60]}')
            elif not (base / 'foto' / f'{r[0]}.jpg').exists():
                err.append(f'foto.json: manca la foto {r[0]}.jpg')
            elif pat.search(str(r[3])):
                err.append(f'foto.json: parole vietate in {r[3]}')
    if not err:
        print(f'OK livelli: {len(ex["p"]) if ex else 0} collezionabili, {len(sf["c"]) if sf else 0} casseforti a tastierino, '
              f'{len(fo["f"]) if fo else 0} foto.')
    return err


if __name__ == '__main__':
    sys.exit(main())
