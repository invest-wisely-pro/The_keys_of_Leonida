"""Crea leonida/zone.json: per ogni quadretto della mappa (10x10 unità del poster) la zona (con contea) e il quartiere.

Serve al filtro "Zona / Quartiere" di veicoli, covi, casseforti e segreti, così le zone coincidono con quelle
di casseforti a tastierino e collezionabili. Quartieri dai luoghi di gtadb.org (CC BY 4.0), stessa regola di
tools/gtavimap.py; zona dai punti già assegnati in extra.json e casseforti.json (la più frequente fra i 9 più vicini),
poi allineata al quartiere (ogni quartiere sta in una sola zona).

Uso: python tools/zone_mappa.py landmarks.json   (il file dei luoghi di gtadb.org, map/data/6/landmarks.json)
Da rifare solo se cambiano le zone o i luoghi di gtadb in modo importante: non serve ogni notte.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gtavimap import carica_luoghi_gtadb, VIETATE   # noqa: E402

BASE = Path(__file__).resolve().parent.parent
PASSO, W, H = 10, 1650, 2270


def rle(v):
    out, prev, n = [], None, 0
    for x in v:
        if x == prev:
            n += 1
        else:
            if prev is not None:
                out.append(f'{prev}*{n}' if n > 1 else str(prev))
            prev, n = x, 1
    out.append(f'{prev}*{n}' if n > 1 else str(prev))
    return ','.join(out)


def main():
    lm = carica_luoghi_gtadb(sys.argv[1])
    EX = json.loads((BASE / 'leonida/extra.json').read_text(encoding='utf-8'))
    SF = json.loads((BASE / 'leonida/casseforti.json').read_text(encoding='utf-8'))
    zone = SF['zone']
    pts = [(c[0], c[1], c[3], c[6] if len(c) > 6 else '') for c in EX['p']] + [(c[0], c[1], c[2], c[8]) for c in SF['c']]
    P = np.array([(p[0], p[1]) for p in pts], float)
    PZ = np.array([p[2] for p in pts])
    q_zona = defaultdict(Counter)
    for p in pts:
        if p[3]:
            q_zona[p[3]][p[2]] += 1
    QZ = {q: c.most_common(1)[0][0] for q, c in q_zona.items()}
    LQ = [(x, y, loc) for x, y, _, loc, _ in lm if loc and not VIETATE.search(loc)]
    LC = [(x, y, c) for x, y, _, _, c in lm if c]
    A = np.array([(x, y) for x, y, _ in LQ], float)
    AC = np.array([(x, y) for x, y, _ in LC], float)
    nx, ny = W // PASSO + 1, H // PASSO + 1
    quartieri, zcells, qcells = [], [], []
    qidx = {}
    for j in range(ny):
        cy = j * PASSO + PASSO / 2
        cx = np.arange(nx) * PASSO + PASSO / 2
        C = np.stack([cx, np.full(nx, cy)], 1)
        dq = np.sqrt(((C[:, None, :] - A[None]) ** 2).sum(-1))
        iq = dq.argmin(1)
        dc = np.sqrt(((C[:, None, :] - AC[None]) ** 2).sum(-1))
        ic = dc.argmin(1)
        dz = ((C[:, None, :] - P[None]) ** 2).sum(-1)
        kz = np.argpartition(dz, 9, axis=1)[:, :9]
        for i in range(nx):
            q = LQ[iq[i]][2] if dq[i, iq[i]] < 60 else 'Campagna di ' + LC[ic[i]][2]
            z = Counter(PZ[kz[i]].tolist()).most_common(1)[0][0]
            if q in QZ:
                z = QZ[q]
            if q not in qidx:
                qidx[q] = len(quartieri)
                quartieri.append(q)
            zcells.append(int(z))
            qcells.append(qidx[q])
    out = {'nota': 'Zona e quartiere per quadretti di 10 unità del poster (riga per riga, da nord-ovest). '
                   'Quartieri: luoghi di gtadb.org (CC BY 4.0). Creato da tools/zone_mappa.py.',
           'passo': PASSO, 'nx': nx, 'ny': ny, 'zone': zone, 'quartieri': quartieri,
           'qz': [QZ.get(q, -1) for q in quartieri], 'z': rle(zcells), 'q': rle(qcells)}
    (BASE / 'leonida/zone.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('zone.json:', nx, 'x', ny, 'quadretti,', len(quartieri), 'quartieri,', (BASE / 'leonida/zone.json').stat().st_size, 'byte')


if __name__ == '__main__':
    main()
