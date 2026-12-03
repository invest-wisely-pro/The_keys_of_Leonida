"""Passaggio notturno con i dati di GTAVIMap (jeanropke): https://jeanropke.github.io/GTAVIMap/

Il sito consente il riuso dei dati ("You may reuse the data collected by GTAVIMap"); interfaccia e codice no:
qui si leggono solo i file di dati pubblici (data/gtavi/*.json e locales/en.json), una volta a notte,
rispettando il robots.txt e presentandosi come TaccuinoLeonidaBot.

Cosa può fare da solo, e solo sui due livelli che vengono interamente da GTAVIMap:
- leonida/extra.json (collezionabili, scansioni, attività, eventi) e leonida/casseforti.json (casseforti a tastierino):
  sposta i punti che GTAVIMap ha corretto, aggiorna i codici delle casseforti, toglie i punti che GTAVIMap ha tolto,
  aggiunge i punti nuovi dei gruppi che l'app già mostra (con il controllo delle parole vietate).
Cosa NON fa mai: toccare leonida/data.json (i luoghi verificati con le guide). Per quelli scrive solo nel rapporto
i punti che GTAVIMap ha spostato o tolto, e le categorie nuove comparse sul sito.
Freno di sicurezza: se un file non si scarica, o un gruppo ha molti meno punti di prima, quel gruppo non si tocca.

Uso: python tools/gtavimap.py [--gtadb landmarks.json] [--da cartella_locale --loc en.json]  (le ultime due per le prove)
"""
import json
import math
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggiorna_dati import UA, permesso, oggi_italia      # noqa: E402
from luoghi_gtadb import poster                          # noqa: E402
from verifica_dati import PROIBITI                       # noqa: E402

BASE = Path(__file__).resolve().parent.parent
SITO = 'https://jeanropke.github.io/GTAVIMap/'
STATO = BASE / 'tools' / 'gtavimap_stato.json'
EXTRA = BASE / 'leonida' / 'extra.json'
CASSE = BASE / 'leonida' / 'casseforti.json'
DATI = BASE / 'leonida' / 'data.json'
RAPPORTO = BASE / 'tools' / 'rapporto_fonti.md'
MODELLI = BASE / 'leonida' / 'modelli.json'
# "Dove trovo questo modello": punti in cui compaiono i modelli comuni. Esclusi i veicoli unici (l'app li svela per gradi)
# e i veicoli delle scene (legati alla storia).
MODELLI_FILE = ('native-vehicle-spawns.json', 'native-additional-vehicle-spawns.json', 'native-vehicle-variants.json',
                'native-excavator-spawns.json')
TIPI = {'native_vehicle_cars_sedan': 'Berlina', 'native_vehicle_cars_pickup': 'Pick-up', 'native_vehicle_cars_suv': 'SUV',
        'native_vehicle_motorbikes': 'Moto', 'native_vehicle_vans': 'Furgone', 'native_vehicle_trucks': 'Camion',
        'native_vehicle_cars_muscle': 'Muscle car', 'native_vehicle_cars_coupe': 'Coupé', 'native_vehicle_cars_sport': 'Sportiva',
        'native_vehicle_industrial': 'Mezzo da lavoro', 'native_vehicle_planes': 'Aereo', 'native_vehicle_bicycles': 'Bicicletta',
        'native_vehicle_utility': 'Servizio', 'native_vehicle_cars_off_road': 'Fuoristrada', 'native_vehicle_helicopters': 'Elicottero',
        'native_vehicle_cars_classic': 'Classica', 'native_vehicle_law': 'Forze dell\'ordine', 'native_vehicle_cars_sport_classic': 'Sportiva classica',
        'native_vehicle_bus': 'Autobus', 'native_vehicle_cars_super': 'Supercar', 'native_vehicle_cars_convertible': 'Cabrio',
        'native_vehicle_cars_luxury': 'Lusso', 'native_vehicle_cars_electric': 'Elettrica', 'native_vehicle_quadbikes': 'Quad',
        'native_vehicle_cars_compact': 'Utilitaria', 'native_vehicle_cars_hyper': 'Hypercar', 'native_vehicle_cars_custom': 'Personalizzata',
        'native_vehicle_boats': 'Barca', 'native_vehicle_trailers': 'Rimorchio', 'native_vehicle_drones': 'Drone', 'native_vehicle_other': 'Altro'}

SPOSTA = 1.5        # unità del poster: sotto questa soglia è solo arrotondamento
AVVISA_LUOGHI = 8   # per i luoghi verificati: segnala se GTAVIMap si è spostato di più
FRENO = 0.8         # un gruppo con meno dell'80% dei punti di prima non si tocca
SOLO_RAPPORTO = {'Riviste di stile'}   # gruppi con nomi rinominati a mano: i nuovi punti vanno solo nel rapporto
VIETATE = re.compile(r"(?<![\w'])(" + '|'.join(re.escape(w) for w in PROIBITI) + r')(?![\w])', re.I)

# Quartieri per le casseforti nuove (luoghi di gtadb.org, CC BY 4.0): stessa regola usata per le altre.
QUARTIERI = {'Ocean Beach', 'Washington Beach', 'Salton', 'La Perle', 'Downtown', 'Little Cuba', 'Balsero', 'Southside',
             'Tequesta', 'Rockridge', 'Crosstown', 'Peacock Bay', 'Stockyard', 'Bayside', 'Vice Decor District',
             'Decor District', 'Leaf Links', 'Shoreline', 'Tequesta Retreat', 'Starfish Island', 'Vinewood Beach',
             'Port Vice City', 'Catalan Key', 'Allied Crystal', 'Vice City International Airport',
             'Gellhorn International Raceway', 'Grassrivers', 'Goliath', 'Sundown', 'Grayson', 'Millport',
             'Waning Sands', 'Belville', 'Moreau', 'Emerald Springs', 'Buckskin', 'Southwind', 'Bluegrass',
             'Watson Bay', 'Key Lento', 'Hamlet', 'Capri', 'Port Gellhorn', 'Ambrosia', 'Rialto Islands',
             'Gloriana Key', 'Dalton Island', 'Peregrine Bay', 'Abismo Key', 'Maroon Key', 'Frampton Islands',
             'Mount Kalaga National Park', 'Zephyr Islands', 'Switchback Point', 'Draper Island', 'Washington Island'}
ALIAS = {'Decor District': 'Vice Decor District', 'Tequesta Retreat': 'Tequesta',
         'Vice City International Airport': 'Aeroporto di Vice City', 'Gellhorn International Raceway': 'Gellhorn Raceway',
         'Mount Kalaga National Park': 'Parco di Mount Kalaga'}
CONTEE = {'Mariana County', 'Kelly County', 'Lummox County', 'Leonard County', 'Vice-Dale County'}
GENERICI = re.compile(r'^(house|home|residence|building|apartment|shed|garage|warehouse|store|shop|trailer|unknown|\?)$', re.I)


def scarica_json(url):
    if not permesso(url):
        raise PermissionError('robots.txt non consente ' + url)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode('utf-8'))


def leggi_sorgente(cartella=None, loc=None):
    """Restituisce (marker per chiave, gruppi, nomi dei gruppi, file non letti, testi in inglese)."""
    prendi = (lambda p: json.loads((Path(cartella) / Path(p).name).read_text(encoding='utf-8'))) if cartella \
        else (lambda p: scarica_json(SITO + p))
    # L'indice elenca i file come "data/gtavi/<nome>.json": provo i posti possibili dell'indice e,
    # se nessuno risponde, uso l'elenco dei file già conosciuti (stesso percorso data/gtavi/).
    indice, errori = None, []
    for percorso in ('data/datasets.json', 'datasets.json', 'data/gtavi/datasets.json'):
        try:
            indice = prendi(percorso)
            if isinstance(indice, dict) and indice.get('datasets'):
                break
            indice = None
        except Exception as e:
            errori.append(f'{percorso}: {e}')
    if not indice:
        noti = json.loads(STATO.read_text(encoding='utf-8')).get('file_noti', [])
        if not noti:
            return None, '; '.join(errori)
        indice = {'datasets': [{'path': 'data/gtavi/' + f} for f in noti]}
    testi = None
    for percorso in ([loc] if loc else ['locales/en.json', 'data/locales/en.json', 'data/gtavi/locales/en.json']):
        try:
            testi = json.loads(Path(percorso).read_text(encoding='utf-8')) if loc else scarica_json(SITO + percorso)
            break
        except Exception as e:
            errori.append(f'{percorso}: {e}')
    if not testi:
        # senza i testi non si leggono i codici delle casseforti: meglio non toccare niente
        return None, 'testi in inglese non trovati (' + '; '.join(errori[-3:]) + ')'
    if isinstance(testi, dict) and 'base' in testi and isinstance(testi['base'], dict):     # se un giorno diventa annidato
        piatto = {}
        def giu(o, pre):
            for k, v in o.items():
                if isinstance(v, dict):
                    giu(v, pre + k + '.')
                else:
                    piatto[pre + k] = v
        giu(testi, '')
        testi = piatto
    src, gruppi, falliti = {}, {}, []
    for d in indice.get('datasets', []):
        p = d.get('path', '')
        if not Path(p).name.startswith('native-'):
            continue
        try:
            j = prendi(p)
        except Exception as e:
            falliti.append(f'{Path(p).name} ({e.__class__.__name__})')
            continue
        f = Path(p).name
        for g in j if isinstance(j, list) else []:
            if not isinstance(g, dict) or 'markers' not in g:
                continue
            gid = f + '|' + g['key']
            gruppi[gid] = g
            for m in g['markers']:
                if 'x' in m and 'y' in m and not m.get('hidden'):
                    src[m['key']] = (gid, m)
    return (src, gruppi, falliti, testi), None


def nome(testi, m, g):
    for k in (m.get('i18nKey'), g.get('markerNameI18nKey')):
        if k and testi.get(f'base.{k}.name'):
            return testi[f'base.{k}.name']
    return ''


def codice_cassaforte(testi, m):
    """(tipo, codici, stimata, testo inglese in più da tradurre a mano)."""
    dk = m.get('descriptionI18nKey', '')
    d = testi.get(f'base.{dk}.desc', '') or ''
    stimata = 1 if 'alignment is estimated' in d.lower() else 0
    if dk == 'native_safe_no_code':
        return 'n', '', stimata, ''
    if dk == 'native_safe_runtime_code':
        return 'r', '', stimata, ''
    if dk == 'native_safe_missing_reference':
        return 'u', '', stimata, ''
    pos = re.search(r'Possible codes?:\s*([\d\s/,]+)', d)
    if pos:
        cc = re.findall(r'\d{3,6}', pos.group(1))
        return ('p' if len(cc) > 1 else 'c'), '/'.join(cc), stimata, ''
    one = re.search(r'(?:Configured code|Try|Code)[:\s]+(\d{3,6})', d)
    if one:
        resto = re.sub(r'(Configured code|Try)[:\s]+\d+\.?|Availability can depend on game conditions\.|Map alignment is estimated\.', '', d).strip()
        return 'c', one.group(1), stimata, resto
    return 'u', '', stimata, ''


def carica_luoghi_gtadb(path):
    if not path or not Path(path).exists():
        return []
    out = []
    for v in json.loads(Path(path).read_text(encoding='utf-8')).values():
        if not (isinstance(v, list) and len(v) > 1 and v[1] and len(v[1]) == 2):
            continue
        parti = [s.strip() for s in v[0].split(',') if s.strip()]
        if not parti:
            continue
        loc = None
        for s in reversed(parti[1:] or parti):
            if s in QUARTIERI:
                loc = ALIAS.get(s, s)
        out.append((*poster(*v[1]), parti, loc, next((s for s in parti if s in CONTEE), None)))
    return out


def quartiere_e_nome(lm, x, y, zona_nome):
    if not lm:
        return zona_nome, ''
    vicini = sorted(lm, key=lambda p: math.hypot(p[0] - x, p[1] - y))[:40]
    q = next((p[3] for p in vicini if p[3] and math.hypot(p[0] - x, p[1] - y) < 60), None)
    if not q:
        c = next((p[4] for p in vicini if p[4]), None)
        q = 'Campagna di ' + c if c else 'Fuori dai centri'
    if VIETATE.search(q):
        q = 'Fuori dai centri'
    nm = ''
    for p in vicini[:3]:
        if math.hypot(p[0] - x, p[1] - y) > 6:
            break
        n0 = p[2][0]
        if VIETATE.search(n0) or GENERICI.match(n0) or len(n0) > 40 or re.search(r'\d{3,}', n0):
            continue
        nm = n0
        break
    return q, nm


def scrivi_modelli(src, gruppi, testi, falliti):
    """Riscrive leonida/modelli.json da zero (niente stato da tenere). Se un file manca o i punti calano troppo, non tocca niente."""
    if {f.split(' ')[0] for f in falliti} & set(MODELLI_FILE):
        return 'file dei veicoli non scaricati: elenco dei modelli lasciato com\'era'
    per = {}
    for full, (g, m) in src.items():
        f, gk = g.split('|', 1)
        gr = gruppi[g]
        if f not in MODELLI_FILE or gr.get('group') == 'native_vehicle_unique':
            continue
        n = testi.get(f'base.{gr.get("markerNameI18nKey", "")}.name') or testi.get(f'base.{m.get("i18nKey", "")}.name') or ''
        if not n or VIETATE.search(n):
            continue
        x, y = poster(m['x'], m['y'])
        e = per.setdefault(n, [TIPI.get(gr.get('group'), 'Altro'), []])
        if not any(abs(x - a) < 2 and abs(y - b) < 2 for a, b in zip(e[1][::2], e[1][1::2])):
            e[1] += [x, y]
    nuovi = sorted(([n, t, pts] for n, (t, pts) in per.items()), key=lambda r: r[0].lstrip("'0123456789 ").lower())
    tot = sum(len(r[2]) // 2 for r in nuovi)
    try:
        prima = sum(len(r[2]) // 2 for r in json.loads(MODELLI.read_text(encoding='utf-8'))['m'])
    except Exception:
        prima = 0
    if prima and tot < FRENO * prima:
        return f'modelli: {tot} punti contro {prima} di prima, elenco lasciato com\'era'
    MODELLI.write_text(json.dumps({'fonte': 'GTAVIMap (jeanropke): punti in cui compaiono i modelli comuni, dai dati del gioco. '
                                            'Esclusi i veicoli unici e quelli legati alla storia.',
                                   'nota': 'Punto in cui il veicolo può comparire: presenza e accesso possono variare. '
                                           'Scansionalo con WAiNK per vedere serratura e chiavi.',
                                   'campi': ['modello', 'tipo', 'x1,y1,x2,y2… (coordinate del poster)'], 'm': nuovi},
                                  ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return f'modelli: {len(nuovi)} modelli, {tot} punti'


def zona_vicina(punti, x, y, iz):
    best = min(punti, key=lambda c: math.hypot(c[0] - x, c[1] - y), default=None)
    return best[iz] if best else 0


def main():
    args = sys.argv[1:]
    opt = {args[i]: args[i + 1] for i in range(0, len(args) - 1, 2) if args[i].startswith('--')}
    righe = ['', '## Dati di GTAVIMap (jeanropke)', '']
    letto, errore = leggi_sorgente(opt.get('--da'), opt.get('--loc'))
    if not letto:
        righe.append(f'Non letti stanotte ({errore}): nessuna modifica.')
        with RAPPORTO.open('a', encoding='utf-8') as f:
            f.write('\n'.join(righe) + '\n')
        print('GTAVIMap non raggiunto:', errore)
        return 0
    src, gruppi, falliti, testi = letto
    stato = json.loads(STATO.read_text(encoding='utf-8'))
    esclusi = set(stato.get('esclusi', []))
    lm = carica_luoghi_gtadb(opt.get('--gtadb'))
    log = defaultdict(list)

    def gruppi_bloccati(mappa):
        prima = Counter()
        ora = Counter()
        for full in mappa.values():
            g = full_gid.get(full)
            if g:
                prima[g] += 1
        for full, (g, _) in src.items():
            if g in prima:
                ora[g] += 1
        file_falliti = {f.split(' ')[0] for f in falliti}
        return {g for g in prima if ora[g] < FRENO * prima[g] or g.split('|')[0] in file_falliti}

    # gruppo d'origine dei punti già nell'app (serve anche per quelli spariti stanotte)
    full_gid = dict(stato.get('gid', {}))
    full_gid.update({k: g for k, (g, _) in src.items()})

    # ---- Collezionabili e attività ----
    EX = json.loads(EXTRA.read_text(encoding='utf-8'))
    mx = stato['extra']
    blocc = gruppi_bloccati(mx)
    nostro = defaultdict(Counter)                       # gruppo GTAVIMap -> nostro gruppo
    per_chiave = {c[5]: c for c in EX['p']}
    for short, full in mx.items():
        if full in full_gid and short in per_chiave:
            nostro[full_gid[full]][per_chiave[short][2]] += 1
    con_nomi = {gi for gi in range(len(EX['gruppi'])) if any(c[4] for c in EX['p'] if c[2] == gi)}
    tieni = []
    for c in EX['p']:
        full = mx.get(c[5])
        g = full_gid.get(full)
        if full and full in src:
            x, y = poster(src[full][1]['x'], src[full][1]['y'])
            while len(c) < 9:
                c.append('')
            del c[9:]
            c[8] = round(src[full][1].get('z', 0))
            if math.hypot(x - c[0], y - c[1]) > SPOSTA:
                log['ex_spostati'].append(f'{EX["gruppi"][c[2]]["nome"]}: {c[4] or c[5]} ({c[0]},{c[1]} → {x},{y})')
                c[0], c[1] = x, y
        elif full and g not in blocc and g is not None:
            log['ex_tolti'].append(f'{EX["gruppi"][c[2]]["nome"]}: {c[4] or c[5]}')
            mx.pop(c[5], None)
            continue
        tieni.append(c)
    EX['p'] = tieni
    usati_ex = set(mx.values())
    for full, (g, m) in sorted(src.items()):
        if g not in nostro or g in blocc or full in usati_ex or full in esclusi:
            continue
        gi = nostro[g].most_common(1)[0][0]
        gnome = EX['gruppi'][gi]['nome']
        n = nome(testi, m, gruppi[g]) if gi in con_nomi else ''
        if VIETATE.search(n + ' ' + full.replace('_', ' ')):
            esclusi.add(full)
            log['ex_vietati'].append(f'{gnome}: un punto con parole vietate, escluso')
            continue
        if gnome in SOLO_RAPPORTO:
            log['ex_a_mano'].append(f'{gnome}: {n or full}')
            continue
        x, y = poster(m['x'], m['y'])
        short = full[-10:]
        i = 2
        while short in mx:
            short = full[-10:] + str(i)
            i += 1
        z = zona_vicina(EX['p'], x, y, 3)
        q, nm = quartiere_e_nome(lm, x, y, EX['zone'][z])
        zq = Counter(c[3] for c in EX['p'] if len(c) > 6 and c[6] == q)
        if zq and not q.startswith(('Campagna', 'Fuori')):
            z = zq.most_common(1)[0][0]
        EX['p'].append([x, y, gi, z, n, short, q, nm, round(m.get('z', 0))])
        mx[short] = full
        log['ex_nuovi'].append(f'{gnome}: {n or "senza nome"} ({EX["zone"][EX["p"][-1][3]].split(" (")[0]})')
    for gi, g in enumerate(EX['gruppi']):
        g['n'] = sum(1 for c in EX['p'] if c[2] == gi)

    # ---- Casseforti a tastierino ----
    SF = json.loads(CASSE.read_text(encoding='utf-8'))
    ms = stato['casseforti']
    blocc_sf = gruppi_bloccati(ms)
    tieni = []
    for c in SF['c']:
        full = ms.get(c[3])
        if full and full in src:
            m = src[full][1]
            x, y = poster(m['x'], m['y'])
            if math.hypot(x - c[0], y - c[1]) > SPOSTA:
                log['sf_spostate'].append(f'{c[9] or c[8]} ({c[0]},{c[1]} → {x},{y})')
                c[0], c[1] = x, y
            t, cc, st, _ = codice_cassaforte(testi, m)
            if (t, cc) != (c[4], c[5]):
                log['sf_codici'].append(f'{c[9] or c[8]}: {c[4]} {c[5] or "-"} → {t} {cc or "-"}')
                c[4], c[5] = t, cc
            c[6] = st
            while len(c) < 11:
                c.append('')
            c[10] = round(m.get('z', 0))
        elif full and full_gid.get(full) not in blocc_sf:
            log['sf_tolte'].append(f'{c[9] or c[8]} ({SF["zone"][c[2]].split(" (")[0]})')
            ms.pop(c[3], None)
            continue
        tieni.append(c)
    SF['c'] = tieni
    gid_sf = {full_gid[f] for f in ms.values() if f in full_gid}
    usati_sf = set(ms.values())
    zona_q = defaultdict(Counter)
    for c in SF['c']:
        zona_q[c[8]][c[2]] += 1
    for full, (g, m) in sorted(src.items()):
        if g not in gid_sf or g in blocc_sf or full in usati_sf or full in esclusi:
            continue
        x, y = poster(m['x'], m['y'])
        t, cc, st, extra_en = codice_cassaforte(testi, m)
        z = zona_vicina(SF['c'], x, y, 2)
        q, nm = quartiere_e_nome(lm, x, y, SF['zone'][z])
        if zona_q.get(q) and not q.startswith(('Campagna', 'Fuori')):
            z = zona_q[q].most_common(1)[0][0]
        short = full.replace('native_safe_', '')
        SF['c'].append([x, y, z, short, t, cc, st, '', q, nm, round(m.get('z', 0))])
        ms[short] = full
        log['sf_nuove'].append(f'{nm or q} ({SF["zone"][z].split(" (")[0]}), {t}{" " + cc if cc else ""}')
        if extra_en:
            log['sf_testi'].append(f'{nm or q}: "{extra_en}" (nota da tradurre a mano)')

    # ---- Luoghi verificati dell'app: solo rapporto ----
    D = json.loads(DATI.read_text(encoding='utf-8'))
    for d in D['luoghi']:
        full = d.get('jr')
        if not full or not d.get('p'):
            continue
        if full in src:
            x, y = poster(src[full][1]['x'], src[full][1]['y'])
            dist = math.hypot(x - d['p'][0], y - d['p'][1])
            if dist > AVVISA_LUOGHI and 'Zona indicativa' not in d.get('tags', []):
                log['luoghi_spostati'].append(f'{d["n"]}: nell\'app {d["p"]}, GTAVIMap ora {[x, y]} ({dist:.0f} unità)')
        elif full_gid.get(full) and full_gid.get(full).split('|')[0] not in {f.split(' ')[0] for f in falliti}:
            log['luoghi_spariti'].append(d['n'])
    # Easter egg nuovi: mai nell'app da soli (vanno scritti per gradi e senza spoiler), solo nel rapporto.
    ee_noti = set(stato.get('easter_egg_noti', []))
    ee_file = 'native-easter-eggs.json'
    if ee_file not in {f.split(' ')[0] for f in falliti}:
        for full, (g, m) in sorted(src.items()):
            if g.startswith(ee_file + '|') and full not in ee_noti:
                n = nome(testi, m, gruppi[g]) or full
                gn = testi.get(f'base.{gruppi[g].get("markerNameI18nKey", "")}.name') or testi.get(f'base.{gruppi[g]["key"]}.name') or g.split('|')[1]
                log['ee_nuovi'].append('(nome con parole vietate)' if VIETATE.search(f'{gn} {n} {full}') else f'{gn}: {n}')
                ee_noti.add(full)
    log['modelli'].append(scrivi_modelli(src, gruppi, testi, falliti))
    noti = set(stato.get('gruppi_noti', []))
    for g in sorted(set(gruppi) - noti):
        n = (testi.get(f'base.{gruppi[g].get("markerNameI18nKey", "")}.name') or testi.get(f'base.{gruppi[g]["key"]}.name')
             or gruppi[g]['key'].replace('_', ' '))
        quanti = sum(1 for k, (gg, _) in src.items() if gg == g)
        log['categorie_nuove'].append(f'{"(nome con parole vietate)" if VIETATE.search(n + " " + g) else n} – {quanti} punti ({g.split("|")[0]})')
        noti.add(g)

    # ---- Salvataggio ----
    EXTRA.write_text(json.dumps(EX, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    CASSE.write_text(json.dumps(SF, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    stato.update({'aggiornato': oggi_italia(), 'extra': mx, 'casseforti': ms, 'esclusi': sorted(esclusi),
                  'gruppi_noti': sorted(noti), 'easter_egg_noti': sorted(ee_noti),
                  'gid': {f: full_gid[f] for f in list(mx.values()) + list(ms.values()) if f in full_gid}})
    STATO.write_text(json.dumps(stato, ensure_ascii=False, indent=0), encoding='utf-8')

    def sez(titolo, chiave, limite=40):
        v = log.get(chiave, [])
        out = ['', f'### {titolo} ({len(v)})', '']
        out += [f'- {s}' for s in v[:limite]] or ['- nessuno']
        if len(v) > limite:
            out.append(f'- … e altri {len(v) - limite}')
        return out
    righe.append(f'Punti letti: {len(src)}. Collezionabili nell\'app: {len(EX["p"])}. Casseforti a tastierino: {len(SF["c"])}.')
    if falliti:
        righe.append('File non scaricati (i loro gruppi non sono stati toccati): ' + ', '.join(falliti))
    if blocc | blocc_sf:
        righe.append('Gruppi con molti meno punti di prima, lasciati com\'erano: ' + ', '.join(sorted(blocc | blocc_sf)))
    righe += ['', 'Aggiornati da soli (livelli presi da GTAVIMap):']
    righe += sez('Collezionabili e attività nuovi', 'ex_nuovi') + sez('Collezionabili spostati', 'ex_spostati')
    righe += sez('Collezionabili tolti da GTAVIMap', 'ex_tolti') + sez('Casseforti a tastierino nuove', 'sf_nuove')
    righe += sez('Casseforti spostate', 'sf_spostate') + sez('Codici delle casseforti cambiati', 'sf_codici')
    righe += sez('Casseforti tolte da GTAVIMap', 'sf_tolte')
    righe += ['', 'Da decidere a mano (l\'app non è stata toccata):']
    righe += sez('Luoghi verificati che GTAVIMap ha spostato', 'luoghi_spostati') + sez('Luoghi verificati spariti da GTAVIMap', 'luoghi_spariti')
    righe += sez('Easter egg nuovi su GTAVIMap (da scrivere per gradi)', 'ee_nuovi')
    righe += sez('Categorie nuove su GTAVIMap', 'categorie_nuove') + sez('Punti nuovi da sistemare a mano', 'ex_a_mano')
    righe += sez('Dove trovo questo modello', 'modelli')
    righe += sez('Note in inglese da tradurre', 'sf_testi') + sez('Esclusi per parole vietate', 'ex_vietati')
    with RAPPORTO.open('a', encoding='utf-8') as f:
        f.write('\n'.join(righe) + '\n')
    print('GTAVIMap:', {k: len(v) for k, v in log.items()} or 'nessuna novità')
    return 0


if __name__ == '__main__':
    sys.exit(main())
