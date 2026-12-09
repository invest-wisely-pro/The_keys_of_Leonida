#!/usr/bin/env python3
"""Crea leonida/terra.png: una piccola maschera terra/mare della mappa (1 pixel = 4 unità del poster 1650x2270).
Serve all'app per non mettere mai in mare i punti che ha spostato un po' (livelli di indizio bassi).
Si usa una volta sola (la mappa non cambia): python tools/maschera_terra.py
Legge solo i tasselli già presenti in leonida/tiles (gtadb.org, CC BY 4.0). Nessuna rete."""
import os, sys
import numpy as np
from PIL import Image

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'leonida')
SX, SY, TX, TY = 1.16225579, 1.15610693, 637.894473, 635.266234  # stesse costanti di index.html
MW, MH, CELLA, Z = 1650, 2270, 4, 4
NX, NY = -(-MW // CELLA), -(-MH // CELLA)
cache = {}

def tassello(ty, tx):
    k = (ty, tx)
    if k not in cache:
        f = os.path.join(BASE, 'tiles', str(Z), f'{Z},{ty},{tx}.jpg')
        cache[k] = np.asarray(Image.open(f).convert('RGB')).astype(np.float32) / 255 if os.path.exists(f) else None
    return cache[k]

def acqua(rgb):
    """Il mare ha tinta ciclamino-azzurra (180-205°) e saturazione medio-alta (anche le acque basse); strade, edifici e parchi no."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(mx)
    d = np.maximum(mx - mn, 1e-6)
    m = (mx == b) & (b > g)
    h = np.where(mx == g, 60 * (2 + (b - r) / d), h)
    h = np.where(mx == b, 60 * (4 + (r - g) / d), h)
    h = np.where(mx == r, 60 * (((g - b) / d) % 6), h)
    return (h >= 176) & (h <= 208) & (s >= .27)

def main():
    scala = 2 ** Z
    out = np.zeros((NY, NX), np.uint8)
    for j in range(NY):
        for i in range(NX):
            vot = tot = 0
            for dy in (.2, .5, .8):
                for dx in (.2, .5, .8):
                    x, y = (i + dx) * CELLA, (j + dy) * CELLA
                    X, Y = (x * SX + TX) / 4 * scala, (y * SY + TY) / 4 * scala
                    t = tassello(int(Y // 256), int(X // 256))
                    if t is None:
                        continue
                    px_ = t[int(Y % 256), int(X % 256)]
                    tot += 1
                    vot += bool(acqua(px_))
            # 1 = terra; fuori dalle tessere (mare aperto) = mare
            out[j, i] = 1 if tot and vot * 2 < tot else 0
    Image.fromarray(out * 255).convert('1').save(os.path.join(BASE, 'terra.png'), optimize=True)
    print('terra.png', NX, 'x', NY, 'terra:', round(out.mean() * 100, 1), '%')

if __name__ == '__main__':
    main()
