"""Verifica notturna dei luoghi del Taccuino di Leonida sulle guide pubblicate online.

Nessuna chiave, nessun servizio a pagamento: legge le pagine elencate in tools/fonti.json e
per ogni luogo di leonida/data.json conta quante guide lo nominano e quante confermano i suoi codici.

Cosa può cambiare (e solo questo):
- il campo "auto" di ogni luogo (menzioni e conferme dei codici, usato dall'app per considerarlo confermato);
- il tag "Codice da ricontrollare", quando almeno due guide indicano lo stesso codice diverso dal nostro
  e nessuna conferma il nostro (l'app allora lo nasconde, finché non viene sistemato a mano);
- "verificato" e "fonti_raggiunte" in cima al file.
Non scrive mai testi, indizi o luoghi nuovi: le possibili novità vanno in tools/rapporto_fonti.md,
da rileggere a mano prima di aggiungerle.

    python3 tools/aggiorna_dati.py                 legge le fonti online
    python3 tools/aggiorna_dati.py --cartella DIR  usa pagine salvate in DIR (una per fonte: <nome>.html), per le prove
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATI = BASE / 'leonida' / 'data.json'
FONTI = BASE / 'tools' / 'fonti.json'
RAPPORTO = BASE / 'tools' / 'rapporto_fonti.md'
TAG_RICONTROLLA = 'Codice da ricontrollare'
MIN_FONTI = 3                      # sotto questa soglia di pagine raggiunte non si cambia nulla
FINESTRA_PRIMA, FINESTRA_DOPO = 250, 400
# Ci presentiamo per quello che siamo e rispettiamo il robots.txt di ogni sito: una visita al giorno per pagina,
# si leggono solo nomi e codici per contare le conferme, niente viene copiato nell'app.
UA = 'TaccuinoLeonidaBot/1.0 (+https://github.com/invest-wisely-pro/The_keys_of_Leonida; guida gratuita dei fan)'
_robots = {}


def permesso(url):
    """True se il robots.txt del sito consente di leggere la pagina (robots.txt assente = consentito)."""
    p = urllib.parse.urlsplit(url)
    base = f'{p.scheme}://{p.netloc}'
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + '/robots.txt', headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                rp.parse(r.read().decode('utf-8', 'replace').splitlines())
        except urllib.error.HTTPError as e:
            rp = False if e.code in (401, 403) else None    # 401/403: il sito non vuole robot; 404: nessuna regola
        except Exception:
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else (rp is not False and rp.can_fetch(UA, url))


def oggi_italia():
    # Ora italiana senza dipendenze: UTC+1 d'inverno, UTC+2 d'estate (ultima domenica di marzo/ottobre).
    now = datetime.now(timezone.utc)
    y = now.year
    def ultima_domenica(m):
        d = datetime(y, m + 1, 1, tzinfo=timezone.utc) - timedelta(days=1) if m < 12 else datetime(y, 12, 31, tzinfo=timezone.utc)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    estate = ultima_domenica(3).replace(hour=1) <= now < ultima_domenica(10).replace(hour=1)
    return (now + timedelta(hours=2 if estate else 1)).date().isoformat()


def scarica(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en,it;q=0.8'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')


def testo(pagina):
    """HTML → testo semplice (anche i dati JSON nelle pagine vengono tenuti come testo)."""
    t = re.sub(r'(?is)<style.*?</style>', ' ', pagina)
    t = re.sub(r'(?is)<script(?![^>]*application/(?:ld\+)?json)[^>]*>.*?</script>', ' ', t)
    t = re.sub(r'(?i)</?(?:td|th|tr|li|p|div|h[1-6]|br|dt|dd|section|article)\b[^>]*>', ' | ', t)
    t = re.sub(r'(?s)<[^>]+>', ' ', t)
    t = html.unescape(t)
    t = t.replace('’', "'").replace('‘', "'").replace(' ', ' ').replace('\\n', ' ')
    return re.sub(r'\s+', ' ', t)


def trova(alias, t):
    """Posizioni in cui compare l'alias, a parola intera."""
    return [m.start() for m in re.finditer(r'(?<![\w])' + re.escape(alias) + r'(?![\w])', t)]


def numeri_codice(s):
    """Numeri di 4-6 cifre che possono essere codici (esclude soldi, distanze, percentuali, migliaia)."""
    out = []
    for m in re.finditer(r'(?<![\w$.,])(\d{4,6})(?![\w%]|,\d|\.\d| ?(?:m|ft|km|mi|mph|kg|\$)\b)', s):
        prima = s[max(0, m.start() - 2):m.start()]
        if '$' in prima:
            continue
        out.append(m.group(1))
    return out


def cifre_dollari(s):
    """Importi in dollari citati in un testo ($9,800 · $12400 · 9,800$)."""
    out = []
    for m in re.finditer(r'\$\s?(\d{1,3}(?:,\d{3})+|\d{3,7})(?![\d,])|(?<![\d,.])(\d{1,3}(?:,\d{3})+)\s?\$', s):
        out.append(int((m.group(1) or m.group(2)).replace(',', '')))
    return out


def nostre_cifre(val):
    """Le cifre delle nostre stime (es. 'di solito 21.000–29.500 $' → [21000, 29500])."""
    return [int(x.replace('.', '')) for _, v in val for x in re.findall(r'\d{1,3}(?:\.\d{3})+|\d+', v)]


def main():
    cartella = None
    if '--cartella' in sys.argv:
        cartella = Path(sys.argv[sys.argv.index('--cartella') + 1])
    dati = json.loads(DATI.read_text(encoding='utf-8'))
    fonti = json.loads(FONTI.read_text(encoding='utf-8'))

    pagine, stato = {}, []
    for f in fonti:
        try:
            if cartella:
                grezzo = (cartella / (re.sub(r'\W+', '_', f['nome']) + '.html')).read_text(encoding='utf-8')
            else:
                if not permesso(f['url']):
                    stato.append((f['nome'], 'esclusa: il robots.txt del sito non lo consente', 0))
                    continue
                grezzo = scarica(f['url'])
                time.sleep(1.5)                      # gentilezza verso i siti
            t = testo(grezzo).lower()
            if len(t) < 1500 or 'gta' not in t:
                raise ValueError('pagina vuota o bloccata')
            pagine[f['nome']] = t
            stato.append((f['nome'], 'raggiunta', len(t)))
        except Exception as e:
            stato.append((f['nome'], f'non raggiunta ({type(e).__name__})', 0))

    ok = len(pagine)
    righe = [f'# Rapporto fonti – {oggi_italia()}', '',
             '> Rapporto tecnico per l\'aggiornamento dei dati. Le "possibili novità" in fondo sono testo estratto in automatico dalle guide: '
             'quelle vicine a nomi di personaggi o missioni vengono scartate, ma è meglio farle leggere a Claude invece di aprirle tu.', '',
             f'Pagine raggiunte: **{ok} su {len(fonti)}**', '']
    righe += ['| Fonte | Stato |', '|---|---|'] + [f'| {n} | {s} |' for n, s, _ in stato] + ['']
    if ok < MIN_FONTI:
        righe += [f'Troppe poche pagine raggiunte (servono almeno {MIN_FONTI}): nessuna modifica ai dati.']
        RAPPORTO.write_text('\n'.join(righe) + '\n', encoding='utf-8')
        print(f'Solo {ok} pagine raggiunte: nessuna modifica.')
        return 0

    nuovi_conf, da_ricontrollare, risolti, noti = [], [], [], set()
    valori_dubbi = []
    tutti_codici = Counter(c[1] for d in dati['luoghi'] for c in d['codes'])
    for d in dati['luoghi']:
        alias = [a.lower() for a in d.get('k', [])]
        noti.update(alias)
        menzioni, conferme = 0, Counter()
        alternative = defaultdict(set)                    # codice alternativo → fonti
        nostri = [c[1] for c in d['codes'] if re.fullmatch(r'[A-Za-z0-9#]{4,10}', c[1] or '')]
        codici_altrui = {c for c in tutti_codici if c not in {x[1] for x in d['codes']}}
        for nome, t in pagine.items():
            pos = [p for a in alias for p in trova(a, t)]
            if not pos:
                continue
            menzioni += 1
            finestre = [t[max(0, p - FINESTRA_PRIMA):p + FINESTRA_DOPO] for p in pos]
            visti = set()
            for v in nostri:
                pat = r'(?<![\w])' + re.escape(v.lower()) + r'(?![\w])'
                if any(re.search(pat, w) for w in finestre):
                    conferme[v] += 1
                    visti.add(v)
            if nostri and not visti and d['t'] in ('h', 's'):
                for p in pos:
                    for n in numeri_codice(t[p:p + 160]):
                        if n not in nostri and n not in codici_altrui:
                            alternative[n].add(nome)
        # Valori stimati: solo un controllo per il rapporto, l'app non viene modificata.
        if d.get('val'):
            noi = nostre_cifre(d['val'])
            lo, hi = min(noi) * 0.7, max(noi) * 1.3
            dentro, fuori = 0, {}
            for nome, t in pagine.items():
                pos = [p for a in alias for p in trova(a, t)]
                importi = [c for p in pos for c in cifre_dollari(t[max(0, p - FINESTRA_PRIMA):p + FINESTRA_DOPO]) if c >= 100]
                if any(lo <= c <= hi for c in importi):
                    dentro += 1
                elif importi:
                    fuori[nome] = sorted(set(importi))[:4]
            if not dentro and len(fuori) >= 2:
                valori_dubbi.append((d['n'], d['val'], fuori))
        prima_ok = (d.get('auto') or {}).get('menzioni', 0) >= 2
        d['auto'] = {'menzioni': menzioni, 'conferme': {v: conferme[v] for v in nostri}}
        if menzioni >= 2 and not prima_ok:
            nuovi_conf.append(d['n'])
        # Codice in disaccordo: nessuna conferma del nostro e lo STESSO altro codice in almeno 2 guide.
        forti = sorted(n for n, s in alternative.items() if len(s) >= 2)
        if nostri and sum(conferme.values()) == 0 and forti:
            if TAG_RICONTROLLA not in d['tags']:
                d['tags'].append(TAG_RICONTROLLA)
            da_ricontrollare.append((d['n'], nostri, forti))
        elif TAG_RICONTROLLA in d['tags'] and all(conferme[v] >= 2 for v in nostri):
            d['tags'].remove(TAG_RICONTROLLA)
            risolti.append(d['n'])

    # Possibili novità: per ogni codice citato, le parole che lo precedono; servono almeno 2 guide e non deve essere già nell'app.
    codici_noti = {c[1].lower() for d in dati['luoghi'] for c in d['codes']}
    vuote = {'safe', 'code', 'codes', 'the', 'is', 'at', 'in', 'on', 'of', 'a', 'an', 'and', 'combination', 'door',
             'keypad', 'office', 'wall', 'room', 'its', 'it', 'with', 'use', 'enter', 'number', 'opens', 'reported'}
    sys.path.insert(0, str(BASE / 'tools'))
    from verifica_dati import PROIBITI          # le stesse parole vietate dell'app: niente spoiler neanche nel rapporto
    vietate = re.compile(r'(?<![\w\'])(' + '|'.join(re.escape(w) for w in PROIBITI) + r')(?![\w])', re.I)
    ignora_file = BASE / 'tools' / 'ignora.json'
    ignora = [x.lower() for x in json.loads(ignora_file.read_text(encoding='utf-8'))] if ignora_file.exists() else []
    candidati = defaultdict(lambda: [set(), Counter()])
    for nome, t in pagine.items():
        for m in re.finditer(r'(?<![\w$.,])(\d{4,6})(?![\w%]|,\d|\.\d)', t):
            codice = m.group(1)
            if codice in codici_noti or re.fullmatch(r'(19|20)\d\d', codice):
                continue
            pezzo = re.split(r'[.;|!?()\[\]"]', t[max(0, m.start() - 80):m.start()])[-1]
            parole = re.findall(r"[a-z][a-z0-9'&-]*", pezzo)
            while parole and parole[-1] in vuote:
                parole.pop()
            parole = parole[-3:]
            while parole and parole[0] in vuote:
                parole.pop(0)
            frase = ' '.join(parole)
            if len(parole) < 2 or any(a in frase or frase in a for a in noti) or any(x in frase for x in ignora) or vietate.search(pezzo + ' ' + re.split(r'[.;|!?]', t[m.end():m.end() + 160])[0]):
                continue
            candidati[frase][0].add(nome)
            candidati[frase][1][codice] += 1
    novita = sorted(((f, s, c) for f, (s, c) in candidati.items() if len(s) >= 2), key=lambda x: -len(x[1]))[:40]

    dati['verificato'] = oggi_italia()
    dati['fonti_raggiunte'] = ok
    DATI.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    righe += ['## Esito', '',
              f'- Luoghi citati da almeno 2 guide: **{sum(1 for d in dati["luoghi"] if d["auto"]["menzioni"] >= 2)}** su {len(dati["luoghi"])}',
              f'- Diventati confermati oggi: {", ".join(nuovi_conf) or "nessuno"}',
              f'- Codici tornati confermati: {", ".join(risolti) or "nessuno"}', '']
    righe += ['## Codici da ricontrollare (nascosti nell\'app)', '']
    righe += [f'- **{n}**: nostro {", ".join(v)} · altre guide indicano {", ".join(a)}' for n, v, a in da_ricontrollare] or ['- nessuno']
    righe += ['', '## Valori stimati da ricontrollare (restano nell\'app finché non li correggi)', '']
    righe += [f'- **{n}**: nostro {"; ".join(k + " " + v for k, v in val)} · le guide di oggi citano ' +
              '; '.join(f'{g}: ' + ', '.join(f'{c:,} $'.replace(',', '.') for c in cc) for g, cc in list(fu.items())[:4])
              for n, val, fu in valori_dubbi] or ['- nessuno']
    righe += ['', '## Luoghi non citati dalle pagine raggiunte oggi (solo da controllare, restano nell\'app)', '']
    righe += [f'- {d["n"]}' + (' (punto dai dati di GTAVIMap: normale che le guide non lo citino)' if d.get('jr') else '')
              for d in dati['luoghi'] if d['auto']['menzioni'] == 0] or ['- nessuno']
    righe += ['', '## Possibili novità da rileggere a mano (non sono nell\'app)', '',
              'Testo estratto automaticamente: può contenere errori e spoiler. Non copiarlo nell\'app senza controllo.', '']
    righe += [f'- "{f}" → codici {", ".join(c for c, _ in cod.most_common(3))} · {len(s)} guide' for f, s, cod in novita] or ['- nessuna']
    RAPPORTO.write_text('\n'.join(righe) + '\n', encoding='utf-8')
    print(f'Fatto: {ok} pagine, {len(nuovi_conf)} nuovi confermati, {len(da_ricontrollare)} da ricontrollare.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
