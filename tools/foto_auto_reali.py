#!/usr/bin/env python3
"""Auto vere a cui si ispirano i veicoli del gioco, con una foto libera.

Legge tools/auto_reali.json (modello del gioco -> auto vera, raccolto dalla comunità)
e scrive leonida/auto.json, che l'app usa per mostrare nome e foto dell'auto vera.

Le foto vengono da Wikipedia / Wikimedia Commons: si prende l'immagine principale
della voce dell'auto, solo se ha una licenza libera (CC0, pubblico dominio, CC BY,
CC BY-SA), e si salva rimpicciolita in leonida/auto/ con autore e licenza.
Scarica solo le foto che mancano; se Wikipedia non risponde lascia tutto com'era.

Uso:  python tools/foto_auto_reali.py            (cerca le foto mancanti)
      python tools/foto_auto_reali.py --senza-rete (rifà solo leonida/auto.json)
"""
import html
import io
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'auto_reali.json'
STATO = ROOT / 'tools' / 'auto_foto_stato.json'
OUT = ROOT / 'leonida' / 'auto.json'
DIR = ROOT / 'leonida' / 'auto'
API = 'https://en.wikipedia.org/w/api.php'
COMMONS = 'https://commons.wikimedia.org/w/api.php'
UA = ('TaccuinoDiLeonida/1.0 (https://github.com/invest-wisely-pro/the_keys_of_leonida; '
      'guida non commerciale per GTA VI)')
LARGO = 480
LICENZE_OK = re.compile(r'^(cc0|public domain|pd\b|pd-|cc[ -]by(-sa)?([ -][0-9.]+)?)', re.I)
ORD = ['', 'first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth']
VIA = re.compile(r'\b(monster truck|rat rod|lowrider|ambulanza|portavalori|concept)\b', re.I)
PAUSA = 0.4


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:60]


def chiedi(params, api=API):
    params = {**params, 'format': 'json', 'formatversion': '2'}
    req = urllib.request.Request(api + '?' + urllib.parse.urlencode(params), headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def scarica(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def candidati(nome, wiki):
    """Titoli di Wikipedia da provare, dal più preciso al più generico."""
    base = nome.split(' / ')[0]
    pulito = VIA.sub('', re.sub(r'\s*\(.*?\)', '', base)).strip()
    c = [wiki] if wiki else []
    g = re.search(r'\((\d+)ª serie\)', base)
    if g and int(g.group(1)) < len(ORD):
        c.append(f'{pulito} ({ORD[int(g.group(1))]} generation)')
    c.append(pulito)
    return list(dict.fromkeys(x for x in c if x)), pulito


def immagine_della_voce(titolo):
    j = chiedi({'action': 'query', 'titles': titolo, 'prop': 'pageimages', 'piprop': 'name',
                'pilicense': 'free', 'redirects': 1})
    for p in j.get('query', {}).get('pages', []):
        if not p.get('missing') and p.get('pageimage'):
            return p['title'], p['pageimage']
    return None


def cerca_voce(testo):
    j = chiedi({'action': 'query', 'list': 'search', 'srsearch': testo, 'srlimit': 1, 'srnamespace': 0})
    r = j.get('query', {}).get('search', [])
    return r[0]['title'] if r else None


def testo_semplice(h):
    t = html.unescape(re.sub(r'<[^>]+>', '', h or '')).strip()
    return re.sub(r'\s+', ' ', t)[:80]


def info_file(nome_file, api=API):
    j = chiedi({'action': 'query', 'titles': 'File:' + nome_file, 'prop': 'imageinfo',
                'iiprop': 'url|size|extmetadata', 'iiurlwidth': LARGO}, api)
    for p in j.get('query', {}).get('pages', []):
        for ii in p.get('imageinfo', []):
            md = ii.get('extmetadata', {})
            lic = testo_semplice(md.get('LicenseShortName', {}).get('value'))
            autore = testo_semplice(md.get('Artist', {}).get('value')) or 'autore non indicato'
            return {'url': ii.get('thumburl') or ii.get('url'), 'licenza': lic, 'autore': autore,
                    'w': ii.get('width', 0), 'h': ii.get('height', 0)}
    return None


NO_FILE = re.compile(r'rear|\bback\b|heck|interior|innen|dashboard|cockpit|engine|motor\b|badge|emblem|logo|wheel|\brims?\b|detail|'
                     r'\bseats?\b|trunk|\bboot\b|tail|lights?\b|grille|steering|gauge|brochure|advert|\bad\b|\btoy|diecast|scale model|'
                     r'crash|wreck|damaged|rust|junk|\.svg$|\.gif$|\.tif', re.I)


def file_dalla_categoria(cat):
    """Sceglie in una categoria di Commons la foto migliore dell'auto (di fronte o di tre quarti)."""
    j = chiedi({'action': 'query', 'list': 'categorymembers', 'cmtitle': 'Category:' + cat,
                'cmtype': 'file', 'cmlimit': 60}, COMMONS)
    files = [m['title'][5:] for m in j.get('query', {}).get('categorymembers', [])]
    time.sleep(PAUSA)
    if not files:                                   # a volte le foto sono nelle sottocategorie
        j = chiedi({'action': 'query', 'list': 'categorymembers', 'cmtitle': 'Category:' + cat,
                    'cmtype': 'subcat', 'cmlimit': 5}, COMMONS)
        time.sleep(PAUSA)
        for sc in j.get('query', {}).get('categorymembers', [])[:3]:
            jj = chiedi({'action': 'query', 'list': 'categorymembers', 'cmtitle': sc['title'],
                         'cmtype': 'file', 'cmlimit': 40}, COMMONS)
            files += [m['title'][5:] for m in jj.get('query', {}).get('categorymembers', [])]
            time.sleep(PAUSA)
    def voto(f):
        v = 0
        if re.search(r'front|fl\b|3/4|three.quarter|vorne|avant', f, re.I):
            v += 3
        if re.search(r'\b(19|20)\d\d\b', f):
            v += 1
        return v
    buoni = sorted((f for f in files if f.lower().endswith(('.jpg', '.jpeg')) and not NO_FILE.search(f)),
                   key=lambda f: -voto(f))
    for f in buoni[:6]:
        inf = info_file(f, COMMONS)
        time.sleep(PAUSA)
        if not inf or not inf['url'] or not LICENZE_OK.search(inf['licenza']):
            continue
        if inf['w'] < 800 or not (1.15 <= inf['w'] / max(inf['h'], 1) <= 2.4):
            continue                                # foto piccole o verticali: meglio un'altra
        return {'voce': 'Commons: ' + cat, 'file': f, **inf}
    return None


def trova_da_commons(cats):
    for c in cats:
        r = file_dalla_categoria(c)
        if r:
            return r
    return None


def trova_foto(nome, wiki):
    tit, pulito = candidati(nome, wiki)
    marca = pulito.split()[0].lower() if pulito else ''
    trovata = None
    for t in tit:
        trovata = immagine_della_voce(t)
        time.sleep(PAUSA)
        if trovata:
            break
    if not trovata:
        t = cerca_voce(pulito)
        time.sleep(PAUSA)
        parole = [w.lower() for w in pulito.split()[1:] if len(w) > 2]
        if t and marca and marca in t.lower() and (not parole or any(w in t.lower() for w in parole)):
            trovata = immagine_della_voce(t)
            time.sleep(PAUSA)
    if not trovata:
        return None, 'nessuna foto libera trovata'
    voce, file = trovata
    if file.lower().endswith('.svg') or re.search(r'logo|wordmark|emblem|badge', file, re.I):
        return None, f'è un logo ({file})'
    if marca and marca not in voce.lower() and marca not in file.lower():
        return None, f'voce non pertinente ({voce})'
    inf = info_file(file)
    time.sleep(PAUSA)
    if not inf or not inf['url']:
        return None, 'dati della foto mancanti'
    if not LICENZE_OK.search(inf['licenza']):
        return None, f'licenza non libera ({inf["licenza"]})'
    return {'voce': voce, 'file': file, **inf}, ''


def salva_jpg(dati, dest):
    from PIL import Image
    im = Image.open(io.BytesIO(dati))
    im = im.convert('RGB')
    if im.width > LARGO:
        im = im.resize((LARGO, round(im.height * LARGO / im.width)), Image.LANCZOS)
    if im.width < 200 or im.height < 120:
        raise ValueError('foto troppo piccola')
    from PIL import ImageStat
    if max(ImageStat.Stat(im).stddev) < 18:
        raise ValueError('foto vuota o di un solo colore')
    im.save(dest, 'JPEG', quality=78, optimize=True, progressive=True)


def scrivi_app(src, stato):
    foto = {}
    for nome, s in stato.items():
        if src['wiki'].get(nome, False) is False:
            continue
        if s.get('ok') and (DIR / s['jpg']).exists():
            foto[nome] = [s['jpg'], s['autore'], s['licenza'], s['voce']]
    out = {'fonte': src['fonte'], 'f': src['f'], 'm': src['m'], 'u': src['u'], 'foto': foto,
           'crediti_foto': 'Foto: Wikimedia Commons, con l\'autore e la licenza indicati sotto ogni foto. '
                           'Sono foto dell\'auto vera, non del gioco.'}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return foto


def main():
    src = json.loads(SRC.read_text(encoding='utf-8'))
    stato = json.loads(STATO.read_text(encoding='utf-8')) if STATO.exists() else {}
    DIR.mkdir(parents=True, exist_ok=True)
    nuove, fallite, errori_rete = [], [], 0
    if '--senza-rete' not in sys.argv:
        for nome, wiki in sorted(src['wiki'].items()):
            cats = src.get('commons', {}).get(nome)
            vecchia = stato.get(nome, {})
            gia_ok = vecchia.get('ok') and (DIR / vecchia['jpg']).exists()
            if wiki is not False and cats and gia_ok and not vecchia.get('voce', '').startswith('Commons:') \
                    and vecchia.get('commons_tentativi', 0) < 3:
                try:                                    # c'è una foto più precisa (anno o serie giusti)?
                    r = trova_da_commons(cats)
                    errori_rete = 0
                    if r:
                        jpg = slug(nome) + '.jpg'
                        salva_jpg(scarica(r['url']), DIR / jpg)
                        time.sleep(PAUSA)
                        stato[nome] = {'ok': True, 'jpg': jpg, 'autore': r['autore'], 'licenza': r['licenza'],
                                       'voce': r['voce'], 'file': r['file']}
                        nuove.append(f'{nome} → {r["voce"]} ({r["licenza"]}) [più precisa]')
                    else:
                        vecchia['commons_tentativi'] = vecchia.get('commons_tentativi', 0) + 1
                        fallite.append(f'{nome}: nessuna foto precisa su Commons, resta quella di prima')
                except Exception as e:
                    errori_rete += 1
                    fallite.append(f'{nome}: errore {type(e).__name__} (Commons)')
                    if errori_rete >= 5:
                        print('Wikimedia non risponde: mi fermo e lascio tutto com\'era.')
                        break
                continue
            if wiki is False or gia_ok:
                continue
            v = stato.get(nome)
            if v and not v.get('ok') and v.get('wiki_provata') == wiki and v.get('tentativi', 0) >= 3:
                continue                                   # ritenta al massimo 3 notti
            try:
                r = trova_da_commons(cats) if cats else None
                r, perche = (r, '') if r else trova_foto(nome, wiki)
                errori_rete = 0
                if r:
                    jpg = slug(nome) + '.jpg'
                    salva_jpg(scarica(r['url']), DIR / jpg)
                    time.sleep(PAUSA)
                    stato[nome] = {'ok': True, 'jpg': jpg, 'autore': r['autore'], 'licenza': r['licenza'],
                                   'voce': r['voce'], 'file': r['file']}
                    nuove.append(f'{nome} → {r["voce"]} ({r["licenza"]})')
                else:
                    v = stato.get(nome, {})
                    stato[nome] = {'ok': False, 'perche': perche, 'wiki_provata': wiki,
                                   'tentativi': (v.get('tentativi', 0) + 1) if v.get('wiki_provata') == wiki else 1}
                    fallite.append(f'{nome}: {perche}')
            except Exception as e:                     # rete o immagine rotta: si riprova la notte dopo
                errori_rete += 1
                fallite.append(f'{nome}: errore {type(e).__name__}')
                if errori_rete >= 5:
                    print('Wikipedia non risponde: mi fermo e lascio tutto com\'era.')
                    break
        STATO.write_text(json.dumps(stato, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    foto = scrivi_app(src, stato)
    usate = {v[0] for v in foto.values()}
    for f in DIR.glob('*.jpg'):
        if f.name not in usate:
            f.unlink()
    print(f'Auto vere: {len(src["wiki"])}, con foto: {len(foto)}. Nuove stanotte: {len(nuove)}.')
    for x in nuove:
        print('  +', x)
    for x in fallite[:40]:
        print('  -', x)


if __name__ == '__main__':
    main()
