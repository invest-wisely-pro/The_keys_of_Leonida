"""Foto indicative dei luoghi, dalle foto di gioco di gtadb.org (CC BY 4.0, "GTA VI Landmarks Data — https://map.gtadb.org").

Per ogni luogo dell'app (veicoli, covi, casseforti, segreti) e per ogni cassaforte a tastierino cerca il posto di gtadb
più vicino che ha una BUONA foto scattata nel gioco ("ig"; le foto "rl" del mondo reale non si usano), la riduce
(640 px, JPEG leggero) in leonida/foto/ e scrive leonida/foto.json con l'elenco usato dall'app. Le foto che non servono
più vengono tolte.

Una foto è buona se: il posto ha un nome certo (niente "?"), nessuna parola vietata, almeno 600 px di larghezza,
formato da foto (rapporto 1,3–2,1), nitida, e senza volti in primo piano (OpenCV, se installato; senza OpenCV le foto
nuove restano "da valutare" e non si usano). I giudizi restano in tools/foto_stato.json, così ogni notte si valutano solo
le foto nuove; in "esclusi_a_mano" ci sono quelle tolte dopo averle guardate (persone in primo piano, mappe, fuori tema).

Uso (nel workflow, dopo il clone parziale di gtadb.org in /tmp/gtadb):
    python tools/foto_luoghi.py /tmp/gtadb
"""
import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from luoghi_gtadb import poster          # noqa: E402
from gtavimap import VIETATE             # noqa: E402

BASE = Path(__file__).resolve().parent.parent
CARTELLA = BASE / 'leonida' / 'foto'
ELENCO = BASE / 'leonida' / 'foto.json'
STATO = BASE / 'tools' / 'foto_stato.json'
RAGGIO_LUOGHI = 25     # unità del poster (circa un isolato): "foto indicativa del posto qui vicino"
RAGGIO_CASSE = 10      # casseforti a tastierino: solo se la foto è proprio del negozio dove si trova
LARGHEZZA = 640

try:
    import cv2
    _d = getattr(getattr(cv2, 'data', None), 'haarcascades', '')
    VOLTI = [cv2.CascadeClassifier(_d + f) for f in ('haarcascade_frontalface_default.xml', 'haarcascade_profileface.xml')]
    VOLTI = [c for c in VOLTI if not c.empty()] or None
except Exception:
    cv2, VOLTI = None, None


def git(repo, *a, input_bytes=None):
    return subprocess.run(['git', '-C', str(repo), '-c', 'core.autogc=0', *a], input=input_bytes,
                          capture_output=True, check=True).stdout


def nome_posto(v):
    return v[0].split(',')[0].strip()


def valuta(dati):
    im = Image.open(io.BytesIO(dati))
    w, h = im.size
    if w < 600:
        return 'piccola'
    if not 1.3 <= w / h <= 2.1:
        return 'formato'
    g = im.convert('L').resize((320, round(320 * h / w)))
    if np.asarray(g.filter(ImageFilter.FIND_EDGES), float).var() < 500:
        return 'sfocata'
    if not VOLTI:
        return 'da valutare'
    g6 = np.asarray(im.convert('L').resize((640, round(640 * h / w))))
    if len(VOLTI[0].detectMultiScale(g6, 1.1, 6, minSize=(40, 40))):
        return 'volto'
    if len(VOLTI) > 1:
        for gg in (g6, np.ascontiguousarray(g6[:, ::-1])):
            if len(VOLTI[1].detectMultiScale(gg, 1.1, 5, minSize=(50, 50))):
                return 'volto'
    return 'ok'


def main():
    repo = Path(sys.argv[1])
    lm = json.loads((repo / 'map/data/6/landmarks.json').read_text(encoding='utf-8'))
    stato = json.loads(STATO.read_text(encoding='utf-8')) if STATO.exists() else {'giudizi': {}, 'esclusi_a_mano': []}
    giudizi, a_mano = stato['giudizi'], set(stato.get('esclusi_a_mano', []))
    con_foto = set()
    for riga in git(repo, 'ls-tree', '-r', '--name-only', 'HEAD', 'map/photos/6').decode().split('\n'):
        if riga.endswith(',ig.jpg'):
            con_foto.add(riga.rsplit('/', 1)[1].split(',')[0])

    # 1) giudico le foto nuove (solo quelle dei posti con un nome certo)
    nuove = []
    for k in sorted(con_foto):
        v = lm.get(k)
        if k in giudizi and giudizi[k] != 'da valutare':
            continue
        if not (isinstance(v, list) and len(v) > 1 and v[1] and len(v[1]) == 2):
            continue
        n = nome_posto(v)
        if not n or '?' in n:
            giudizi[k] = 'senza nome'
        elif VIETATE.search(v[0]):
            giudizi[k] = 'vietato'
        else:
            nuove.append(k)
    if nuove:
        git(repo, 'sparse-checkout', 'add', '--stdin', input_bytes='\n'.join(f'/map/photos/6/{k},ig.jpg' for k in nuove).encode())
        for k in nuove:
            try:
                giudizi[k] = valuta((repo / f'map/photos/6/{k},ig.jpg').read_bytes())
            except Exception:
                giudizi[k] = 'non letta'

    buone = [(k, *poster(*lm[k][1]), nome_posto(lm[k])) for k, g in giudizi.items()
             if g == 'ok' and k not in a_mano and k in lm and lm[k][1] and len(lm[k][1]) == 2]
    if not buone:
        print('Nessuna foto buona: niente da fare')
        return 0

    def vicino(x, y, r):
        b = min(buone, key=lambda p: math.hypot(p[1] - x, p[2] - y))
        return b if math.hypot(b[1] - x, b[2] - y) <= r else None

    # 2) scelgo la foto buona più vicina a ogni luogo
    usati = {}
    D = json.loads((BASE / 'leonida/data.json').read_text(encoding='utf-8'))
    for d in D['luoghi']:
        if d.get('p'):
            b = vicino(d['p'][0], d['p'][1], RAGGIO_LUOGHI)
            if b:
                usati[b[0]] = b
    SF = json.loads((BASE / 'leonida/casseforti.json').read_text(encoding='utf-8'))
    for c in SF['c']:
        # solo la foto del negozio o dell'attività dove si trova la cassaforte (stesso nome), non di un posto accanto
        b = vicino(c[0], c[1], RAGGIO_CASSE)
        if b and len(c) > 9 and c[9] and b[3] == c[9]:
            usati[b[0]] = b

    # 3) riduco solo quelle che mancano, tolgo quelle che non servono più
    CARTELLA.mkdir(parents=True, exist_ok=True)
    mancanti = [k for k in usati if not (CARTELLA / f'{k}.jpg').exists()]
    da_prendere = [k for k in mancanti if not (repo / f'map/photos/6/{k},ig.jpg').exists()]
    if da_prendere:
        git(repo, 'sparse-checkout', 'add', '--stdin', input_bytes='\n'.join(f'/map/photos/6/{k},ig.jpg' for k in da_prendere).encode())
    fatte = 0
    for k in mancanti:
        try:
            im = Image.open(repo / f'map/photos/6/{k},ig.jpg').convert('RGB')
            if im.width > LARGHEZZA:
                im = im.resize((LARGHEZZA, round(im.height * LARGHEZZA / im.width)), Image.LANCZOS)
            im.save(CARTELLA / f'{k}.jpg', 'JPEG', quality=72, optimize=True, progressive=True)
            fatte += 1
        except Exception as e:
            usati.pop(k, None)
            print('foto non letta', k, e.__class__.__name__)
    tolte = 0
    for f in CARTELLA.glob('*.jpg'):
        if f.stem not in usati:
            f.unlink()
            tolte += 1
    ELENCO.write_text(json.dumps({
        'fonte': 'Foto di gioco dei luoghi: gtadb.org, GTA VI Landmarks Data (CC BY 4.0) — https://map.gtadb.org. '
                 'Ridotte a 640 px. Ogni foto mostra un posto vicino al punto, non l\'oggetto da trovare.',
        'campi': ['id gtadb (file foto/<id>.jpg)', 'x', 'y', 'nome del posto'],
        'f': sorted(([k, x, y, n] for k, x, y, n in usati.values()), key=lambda r: int(r[0][1:]))},
        ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    stato.update({'giudizi': dict(sorted(giudizi.items(), key=lambda t: int(t[0][1:]))), 'esclusi_a_mano': sorted(a_mano)})
    STATO.write_text(json.dumps(stato, ensure_ascii=False, indent=0), encoding='utf-8')
    peso = sum(f.stat().st_size for f in CARTELLA.glob('*.jpg')) // 1024
    print(f'Foto dei luoghi: {len(usati)} in uso ({fatte} nuove, {tolte} tolte), {len(nuove)} foto giudicate stanotte, {peso} KB in tutto')
    return 0


if __name__ == '__main__':
    sys.exit(main())
