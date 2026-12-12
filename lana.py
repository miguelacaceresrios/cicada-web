"""Teje la portada: la escena, el fondo y el título, hechos de lana.

    python lana.py

No hay dibujo a mano alzada en las texturas: cada pieza es una forma y el
material se simula encima. La lana se enrolla en hebras torcidas que siguen
el volumen de la pieza (o el largo de la rama), los contornos son cordón
trenzado, las hojas van bordadas en espiga, las bayas son pompones de fieltro
y el fondo es fieltro liso. Escribe las imágenes en `lana/`.
"""

import math
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / 'lana'
S = 1.5                      # la escena se pensó en 640 × 800
W, H = int(640 * S), int(800 * S)
SS = 3                       # sobremuestreo de las máscaras (bordes suaves)
LUZ = np.array([-0.45, -0.65, 0.62]); LUZ /= np.linalg.norm(LUZ)


def hexa(c):
    c = c.lstrip('#')
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])


# ── Formas: un lector de trazados SVG, lo justo ─────────────────────────

def trazado(d, paso=2.0):
    """Devuelve una lista de polilíneas (arrays N×2) en coordenadas del SVG."""
    toks = re.findall(r'[MLHVCSQZmlhvcsqz]|-?\d*\.?\d+', d)
    i, cmd = 0, None
    pos = np.zeros(2); ini = np.zeros(2); ctrl = None
    trozos, cur = [], []

    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v

    def bez(p):
        n = max(4, int(sum(np.linalg.norm(p[k + 1] - p[k]) for k in range(len(p) - 1)) / paso))
        t = np.linspace(0, 1, n + 1)[1:, None]
        if len(p) == 3:
            return (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * p[1] + t ** 2 * p[2]
        return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]

    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]):
            cmd = toks[i]; i += 1
            if cmd in 'Zz':
                if cur:
                    cur.append(ini.copy()); trozos.append(np.array(cur)); cur = []
                pos = ini.copy(); ctrl = None
                continue
        rel = cmd.islower(); c = cmd.upper()
        base = pos if rel else np.zeros(2)
        if c == 'M':
            if cur: trozos.append(np.array(cur))
            pos = base + [num(), num()]; ini = pos.copy(); cur = [pos.copy()]
            cmd = 'l' if rel else 'L'; ctrl = None
        elif c == 'L':
            pos = base + [num(), num()]; cur.append(pos.copy()); ctrl = None
        elif c == 'H':
            pos = np.array([(pos[0] if rel else 0) + num(), pos[1]]); cur.append(pos.copy()); ctrl = None
        elif c == 'V':
            pos = np.array([pos[0], (pos[1] if rel else 0) + num()]); cur.append(pos.copy()); ctrl = None
        elif c == 'C':
            p1 = base + [num(), num()]; p2 = base + [num(), num()]; p3 = base + [num(), num()]
            cur.extend(bez([pos, p1, p2, p3])); pos = p3; ctrl = p2
        elif c == 'S':
            p1 = 2 * pos - ctrl if ctrl is not None else pos
            p2 = base + [num(), num()]; p3 = base + [num(), num()]
            cur.extend(bez([pos, p1, p2, p3])); pos = p3; ctrl = p2
        elif c == 'Q':
            p1 = base + [num(), num()]; p2 = base + [num(), num()]
            cur.extend(bez([pos, p1, p2])); pos = p2; ctrl = p1
    if cur: trozos.append(np.array(cur))
    return [np.array(t, float) for t in trozos]


def mascara(d=None, circulo=None, dx=0, dy=0, w=W, h=H, escala=S):
    """Máscara 0..1 con bordes suaves."""
    big = np.zeros((h * SS, w * SS), np.uint8)
    k = escala * SS
    if d is not None:
        polys = [((p + [dx, dy]) * k).astype(np.int32) for p in (trazado(d) if isinstance(d, str) else d)]
        cv2.fillPoly(big, polys, 255, lineType=cv2.LINE_AA)
    if circulo:
        cx, cy, r = circulo
        cv2.circle(big, (int((cx + dx) * k), int((cy + dy) * k)), int(r * k), 255, -1, cv2.LINE_AA)
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


# ── Ruido ───────────────────────────────────────────────────────────────

def ruido(h, w, escala, semilla, octavas=1):
    rng = np.random.default_rng(semilla)
    total = np.zeros((h, w), np.float32); amp, norm = 1.0, 0.0
    for o in range(octavas):
        e = max(1, escala / 2 ** o)
        small = rng.random((int(h / e) + 3, int(w / e) + 3)).astype(np.float32)
        up = cv2.resize(small, (int(small.shape[1] * e), int(small.shape[0] * e)), interpolation=cv2.INTER_CUBIC)
        total += amp * up[:h, :w]; norm += amp; amp *= .5
    return total / norm


def hash1(n, semilla=0):
    n = (n.astype(np.int64) * 374761393 + semilla * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# ── Volumen: la pieza está rellena, como un muñeco de lana ──────────────

def volumen(m, radio):
    d = cv2.distanceTransform((m > .5).astype(np.uint8), cv2.DIST_L2, 5)
    t = np.clip(d / radio, 0, 1)
    alto = np.sqrt(1 - (1 - t) ** 2)
    gy, gx = np.gradient(cv2.GaussianBlur(alto, (0, 0), 2) * radio * .9)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    luz = np.clip(n @ LUZ, 0, 1)
    return alto, luz


# ── Materiales ──────────────────────────────────────────────────────────

def lana(m, color, angulo=0.0, hebra=7.0, radio=40, curva=10, semilla=1, brillo=1.0, campo=None, barniz=0.0):
    """Hebras de lana enrolladas sobre la pieza, con su torsión y su pelusa."""
    h, w = m.shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    alto, luz = volumen(m, radio)
    a = math.radians(angulo)
    ondula = (ruido(h, w, 60, semilla, 2) - .5) * hebra * 2.2
    if campo is None:
        u = xs * math.cos(a) + ys * math.sin(a) + alto * curva + ondula
        v = -xs * math.sin(a) + ys * math.cos(a)
    else:
        u = campo[0] + alto * curva + ondula * .5
        v = campo[1]
    s = u / hebra; idx = np.floor(s); f = s - idx
    perfil = np.sin(np.pi * f) ** .7                     # la hebra es redonda
    fase = hash1(idx, semilla)
    torsion = .5 + .5 * np.cos(2 * np.pi * ((v + f * hebra * 1.6) / (hebra * 1.15) + fase))
    tinte = 1 + (hash1(idx, semilla + 7) - .5) * .12
    pelusa = (ruido(h, w, 1.5, semilla + 3) - .5) * .18
    tono = (.30 + .78 * perfil * (.72 + .28 * torsion)) * (.50 + .62 * luz) * tinte + pelusa
    tono *= .72 + .28 * np.clip(alto * 3, 0, 1)          # se oscurece hacia el borde
    rgb = color[None, None, :] * tono[..., None] * brillo
    rgb += (np.clip(luz - .78, 0, 1) * 1.1 * perfil * torsion)[..., None] * .5
    if barniz:
        # brillo de cáscara: una mancha de luz dura sobre lo más alto
        rgb += (np.clip((luz - .86) * 7, 0, 1) * np.clip(alto * 2, 0, 1) * (.6 + .4 * perfil))[..., None] * barniz
    return np.clip(rgb, 0, 1), m


def en_caja(f, m, *args, margen=24, **kw):
    """Calcula un material solo en la caja de la máscara (mucho más rápido)."""
    ys, xs = np.nonzero(m > .01)
    if not len(ys):
        return np.zeros((*m.shape, 3), np.float32), np.zeros(m.shape, np.float32)
    y0, y1 = max(0, ys.min() - margen), min(m.shape[0], ys.max() + margen)
    x0, x1 = max(0, xs.min() - margen), min(m.shape[1], xs.max() + margen)
    if 'campo' in kw and kw['campo'] is not None:
        kw['campo'] = tuple(c[y0:y1, x0:x1] for c in kw['campo'])
    rgb_c, a_c = f(m[y0:y1, x0:x1], *args, **kw)
    rgb = np.zeros((*m.shape, 3), np.float32); a = np.zeros(m.shape, np.float32)
    rgb[y0:y1, x0:x1] = rgb_c; a[y0:y1, x0:x1] = a_c
    return rgb, a


def fieltro(m, color, radio=18, semilla=5):
    h, w = m.shape
    alto, luz = volumen(m, radio)
    fibra = ruido(h, w, 1.2, semilla, 2) - .5
    nubes = ruido(h, w, 14, semilla + 1, 3) - .5
    tono = (.80 + .30 * luz) * (1 + fibra * .22 + nubes * .16)
    tono *= .82 + .18 * np.clip(alto * 2, 0, 1)
    rgb = color[None, None, :] * tono[..., None]
    # pelusa que se sale del borde
    borde = cv2.GaussianBlur(m, (0, 0), 1.6)
    pelo = np.clip((ruido(h, w, 1, semilla + 9) - .55) * 3, 0, 1)
    alfa = np.maximum(m, borde * pelo * .8)
    return np.clip(rgb, 0, 1), alfa


def punto(m, color, celda=(16, 18), radio=40, semilla=3, angulo=0.0, plano=False, periodo=None, pelusa_px=1.3, suave=False):
    """Punto jersey: filas de uves entrelazadas."""
    h, w = m.shape
    cw, ch = celda
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    if angulo:
        a = math.radians(angulo)
        xs, ys = xs * math.cos(a) + ys * math.sin(a), -xs * math.sin(a) + ys * math.cos(a)
    mejor = np.zeros((h, w), np.float32); luzp = np.full((h, w), .9, np.float32)
    var = np.ones((h, w), np.float32)
    for fila_extra in (0, 1):
        fila = np.floor(ys / ch) - fila_extra
        col = np.floor(xs / cw)
        lx = xs / cw - col                    # 0..1 dentro de la celda
        ly = (ys - fila * ch) / ch            # 0..2 (la fila de arriba invade)
        for lado in (-1, 1):
            # cada pierna de la uve: de arriba-afuera al centro-abajo
            x0, y0 = .5 + lado * .46, .05
            x1, y1 = .5 + lado * .02, 1.25
            dxs, dys = x1 - x0, y1 - y0
            L2 = dxs * dxs + dys * dys
            t = np.clip(((lx - x0) * dxs + (ly - y0) * dys) / L2, 0, 1)
            px, py = x0 + t * dxs, y0 + t * dys
            dist = np.hypot((lx - px) * cw, (ly - py) * ch)
            r = cw * .30 * (.55 + .45 * np.clip(np.sin(np.pi * t), 0, 1) ** .5)
            alto = np.sqrt(np.clip(1 - (dist / r) ** 2, 0, 1))
            # la luz: la pierna izquierda mira a la luz, la derecha no
            l = .78 + .22 * (-lado) * .6 + .25 * (1 - t)
            mayor = alto > mejor
            mejor = np.where(mayor, alto, mejor)
            luzp = np.where(mayor, l, luzp)
            fi, co = (fila % periodo[1], col % periodo[0]) if periodo else (fila, col)
            var = np.where(mayor, 1 + (hash1(fi * 977 + co * 131 + lado, semilla) - .5) * .14, var)
    pelusa = 0 if periodo else (ruido(h, w, pelusa_px, semilla) - .5) * .14
    if suave:
        tono = (.66 + .40 * mejor ** .6) * (1 + (luzp - .95) * .45) * var + pelusa
    else:
        tono = (.30 + .80 * mejor ** .6) * luzp * var + pelusa
    if not plano:
        alto, luz = volumen(m, radio)
        tono *= .55 + .55 * luz
    rgb = color[None, None, :] * tono[..., None]
    return np.clip(rgb, 0, 1), m


def cordon(lienzo, polilineas, grosor, color, oscuro=None, semilla=2, escala=S, sombra_px=3):
    """Cordón trenzado a lo largo de una línea: eslabones inclinados que se
    montan uno sobre otro, como un hilo de dos cabos."""
    oscuro = color * .45 if oscuro is None else oscuro
    h, w = lienzo[0].shape[:2]
    capa = np.zeros((h * 2, w * 2, 4), np.float32)          # a doble resolución
    k = 2
    rng = np.random.default_rng(semilla)
    for pl in polilineas:
        pts = pl * escala * k
        seg = np.diff(pts, axis=0); lon = np.hypot(*seg.T)
        tot = lon.sum()
        if tot < 1: continue
        paso = grosor * k * .42
        n = max(2, int(tot / paso))
        acum = np.concatenate([[0], np.cumsum(lon)])
        for j in range(n + 1):
            d = j * tot / n
            q = min(np.searchsorted(acum, d, 'right') - 1, len(seg) - 1)
            t = (d - acum[q]) / max(lon[q], 1e-6)
            p = pts[q] + seg[q] * t
            ang = math.degrees(math.atan2(seg[q][1], seg[q][0])) + 52 + rng.uniform(-6, 6)
            ax = (grosor * k * .62, grosor * k * .30)
            c = (int(p[0] * 4), int(p[1] * 4))
            for esc, col, off in ((1.0, oscuro, (0, 0)), (.78, color * .82, (-.6, -.8)), (.45, color * 1.08, (-1.4, -1.8)), (.18, np.minimum(color * 1.4 + .15, 1), (-2, -2.4))):
                cc = (int((p[0] + off[0] * k * grosor / 10) * 4), int((p[1] + off[1] * k * grosor / 10) * 4))
                cv2.ellipse(capa, cc, (int(ax[0] * esc * 4), int(ax[1] * esc * 4)), ang, 0, 360,
                            (*[float(x) for x in col], 1.0), -1, cv2.LINE_AA, shift=2)
    capa = cv2.resize(capa, (w, h), interpolation=cv2.INTER_AREA)
    sombra(lienzo, capa[..., 3], sombra_px, (2, 3), .45)
    poner(lienzo, capa[..., :3], capa[..., 3])


def puntadas(lienzo, m, color, adentro=9, largo=13, hueco=9, grosor=3.2):
    """Puntada corrida a lo largo del borde, por dentro."""
    er = cv2.erode((m > .5).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=adentro)
    conts, _ = cv2.findContours(er, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    capa = np.zeros((*m.shape, 4), np.float32)
    for c in conts:
        c = c[:, 0, :].astype(float)
        if len(c) < 20: continue
        seg = np.diff(np.vstack([c, c[:1]]), axis=0); lon = np.hypot(*seg.T)
        acum = np.concatenate([[0], np.cumsum(lon)]); tot = acum[-1]
        d = 0.0
        while d + largo < tot:
            a = c[min(np.searchsorted(acum, d) , len(c) - 1)]
            b = c[min(np.searchsorted(acum, d + largo), len(c) - 1)]
            for g, col in ((grosor + 1.6, color * .5), (grosor, color), (grosor * .4, np.minimum(color * 1.3 + .1, 1))):
                cv2.line(capa, (int(a[0] * 8), int(a[1] * 8)), (int(b[0] * 8), int(b[1] * 8)),
                         (*[float(x) for x in col], 1.0), max(1, int(round(g))), cv2.LINE_AA, shift=3)
            d += largo + hueco
    sombra(lienzo, capa[..., 3], 1.5, (1, 2), .4)
    poner(lienzo, capa[..., :3], capa[..., 3])


# ── Lienzo ──────────────────────────────────────────────────────────────

def sombra(lienzo, alfa, blur, off, fuerza):
    s = cv2.GaussianBlur(alfa, (0, 0), blur)
    mat = np.float32([[1, 0, off[0]], [0, 1, off[1]]])        # se corre sin dar la vuelta
    s = cv2.warpAffine(s, mat, (s.shape[1], s.shape[0]), borderValue=0) * fuerza
    rgb, a = lienzo
    if a is None:
        rgb *= (1 - s)[..., None]
        return
    # sobre transparente: la sombra es negro con alfa
    nueva = s + a * (1 - s)
    rgb[:] = rgb * (a * (1 - s) / np.maximum(nueva, 1e-6))[..., None]
    a[:] = nueva


def poner(lienzo, rgb, alfa):
    base, a = lienzo
    if a is None:
        base[:] = base * (1 - alfa[..., None]) + rgb * alfa[..., None]
        return
    nueva = alfa + a * (1 - alfa)
    base[:] = np.where(nueva[..., None] > 0,
                       (rgb * alfa[..., None] + base * a[..., None] * (1 - alfa[..., None])) / np.maximum(nueva[..., None], 1e-6), 0)
    a[:] = nueva


def pieza(lienzo, material, sombra_px=6):
    rgb, alfa = material
    sombra(lienzo, alfa, sombra_px, (sombra_px * .5, sombra_px * .8), .42)
    poner(lienzo, rgb, alfa)


def guardar(lienzo, nombre, calidad=88):
    rgb, a = lienzo
    arr = np.dstack([rgb, a]) if a is not None else rgb
    img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
    img.save(OUT / nombre, quality=calidad, method=6)
    print(f'  {nombre}  {img.size[0]}×{img.size[1]}  {(OUT / nombre).stat().st_size // 1024} KB')


def transparente(w=W, h=H):
    return (np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32))


# ── Geometría ───────────────────────────────────────────────────────────

def mover(polys, rot=0.0, voltear=False, k=1.0, origen=(0, 0), destino=(0, 0)):
    """Lleva formas de su dibujo local a la escena: voltea, gira, escala, coloca."""
    a = math.radians(rot); c, s_ = math.cos(a), math.sin(a)
    out = []
    for p in polys:
        q = np.asarray(p, float) - origen
        if voltear: q = q * [1, -1]
        q = np.stack([q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c], 1) * k + destino
        out.append(q)
    return out


def elipse(cx, cy, rx, ry, rot=0.0, n=64):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    p = np.stack([rx * np.cos(t), ry * np.sin(t)], 1)
    return mover([p], rot, destino=(cx, cy))[0]


def bezier(*p, n=80):
    p = [np.asarray(q, float) for q in p]
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]


def gota(base, ang, largo, ancho, curva=0.0):
    """Hoja en gota, como las del ornamento: devuelve (hoja, mitad, mitad, nervio)."""
    s = np.linspace(0, 1, 40)
    eje = np.stack([largo * s, curva * largo * s ** 2], 1)
    d = np.gradient(eje, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    w = ancho * np.sin(np.pi * s ** .7) ** .9
    arriba, abajo = eje + n * w[:, None], eje - n * w[:, None]
    piezas = [np.vstack([arriba, abajo[::-1]]), np.vstack([arriba, eje[::-1]]), np.vstack([abajo, eje[::-1]]), eje[:-4]]
    return mover(piezas, ang, destino=base)


def espiral(c, r0, giros, ang0, sentido=1, n=120):
    t = np.linspace(0, 1, n)
    r = r0 * (1 - .72 * t)
    th = math.radians(ang0) + sentido * 2 * np.pi * giros * t
    return np.stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)], 1)


def campo_eje(eje, m, escala=S):
    """Para envolver una rama: cada punto sabe a qué altura del eje está (u) y
    a qué distancia (v). Se calcula solo donde hay rama."""
    pts = eje * escala
    seg = np.hypot(*np.diff(pts, axis=0).T); largo = np.concatenate([[0], np.cumsum(seg)])
    ys, xs = np.nonzero(cv2.dilate((m > .01).astype(np.uint8), np.ones((5, 5), np.uint8)))
    u = np.zeros(m.shape, np.float32); v = np.zeros(m.shape, np.float32)
    for i in range(0, len(ys), 20000):
        q = np.stack([xs[i:i + 20000], ys[i:i + 20000]], 1).astype(np.float32)
        d = np.hypot(q[:, None, 0] - pts[None, :, 0], q[:, None, 1] - pts[None, :, 1])
        j = d.argmin(1)
        # se proyecta sobre el tramo de al lado, para que u no vaya a saltos
        mejor_u = largo[j].copy(); mejor_d = d[np.arange(len(j)), j]
        for k0 in (j - 1, j):
            k0 = np.clip(k0, 0, len(pts) - 2)
            a_, b_ = pts[k0], pts[k0 + 1]
            ab = b_ - a_; L2 = (ab ** 2).sum(1) + 1e-6
            t = np.clip(((q - a_) * ab).sum(1) / L2, 0, 1)
            dd = np.hypot(*(q - (a_ + ab * t[:, None])).T)
            mejor = dd < mejor_d
            mejor_u = np.where(mejor, largo[k0] + t * np.sqrt(L2), mejor_u)
            mejor_d = np.where(mejor, dd, mejor_d)
        u[ys[i:i + 20000], xs[i:i + 20000]] = mejor_u
        v[ys[i:i + 20000], xs[i:i + 20000]] = mejor_d
    return u, v


# ── Piezas de la escena ─────────────────────────────────────────────────

C = {
    'cielo': hexa('#8fd3c9'), 'cielo_claro': hexa('#d4f2ea'), 'rama': hexa('#3b7f8c'), 'rama_osc': hexa('#15424c'),
    'oro': hexa('#e0aa32'), 'oro_osc': hexa('#8a5a12'), 'hoja': hexa('#6fae4c'), 'hoja_osc': hexa('#2f5f25'),
    'baya': hexa('#d83a2c'), 'baya_osc': hexa('#6e1410'), 'crema': hexa('#f6efd8'),
    'ambar': hexa('#c98536'), 'ambar_cl': hexa('#f3c46a'), 'ambar_osc': hexa('#5e3210'), 'hueco': hexa('#3a2110'),
    'verde': hexa('#5cb84a'), 'verde_claro': hexa('#a9dc6c'), 'tinta': hexa('#22652e'),
    'ala': hexa('#f1f4dc'), 'vena': hexa('#7fb63a'), 'noche': hexa('#1f2c2a'),
}


def hoja(L, base, ang, largo, ancho, color, oscuro, curva=.12, semilla=1, hebra=3.6, escala=S, sombra_px=3):
    """Hoja bordada en espiga: cada mitad con su puntada inclinada hacia el nervio."""
    entera, m1, m2, nervio = gota(base, ang, largo, ancho, curva)
    for mitad, giro, sem in ((m1, -48, semilla), (m2, 48, semilla + 1)):
        m = mascara([mitad], w=L[0].shape[1], h=L[0].shape[0], escala=escala)
        rgb, a = en_caja(lana, m, color, ang + giro, hebra=hebra, radio=ancho * escala * .7, curva=2, semilla=sem)
        pieza(L, (rgb, a), sombra_px)
    cordon(L, [nervio], 3.2, oscuro * 1.3, oscuro * .6, sombra_px=1.5, escala=escala)


def baya(L, c, r, semilla=1, color=None, escala=S, sombra_px=4):
    color = C['baya'] if color is None else color
    m = mascara(circulo=(c[0], c[1], r), w=L[0].shape[1], h=L[0].shape[0], escala=escala)
    rgb, a = en_caja(fieltro, m, color, radio=r * escala * .95, semilla=semilla)
    pieza(L, (rgb, a), sombra_px)
    brillo = mascara(circulo=(c[0] - r * .35, c[1] - r * .38, r * .22), w=L[0].shape[1], h=L[0].shape[0], escala=escala)
    poner(L, np.ones((*brillo.shape, 3), np.float32) * hexa('#ffb3a0'), cv2.GaussianBlur(brillo, (0, 0), 2.2) * .45)


def racimo(L, c, n, r, semilla=1, color=None, escala=S, sombra_px=4):
    rng = np.random.default_rng(semilla)
    pts = []
    for i in range(n):
        a = i * 2.4; d = r * 1.05 * math.sqrt(i)
        pts.append((c[0] + d * math.cos(a) + rng.uniform(-2, 2), c[1] + d * math.sin(a) * .9 + rng.uniform(-2, 2)))
    for i, p in sorted(enumerate(pts), key=lambda q: q[1][1]):
        baya(L, p, r * rng.uniform(.88, 1.08), semilla + i, color, escala, sombra_px)


# La rama: sube de abajo a la izquierda hacia arriba a la derecha.
RAMA = np.vstack([bezier((-30, 830), (60, 690), (110, 560), (190, 470)),
                  bezier((190, 470), (270, 380), (360, 290), (470, 240))[1:],
                  bezier((470, 240), (560, 200), (620, 190), (690, 196))[1:]])


def rama(L):
    t = np.linspace(0, 1, len(RAMA))
    ancho = 30 - 16 * t                                     # más gruesa abajo
    d = np.gradient(RAMA, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    poly = np.vstack([RAMA + n * ancho[:, None], (RAMA - n * ancho[:, None])[::-1]])
    m = mascara([poly])
    u, v = campo_eje(RAMA, m)
    rgb, a = lana(m, C['rama'], hebra=7, radio=26, curva=6, semilla=51, campo=(u, v))
    pieza(L, (rgb, a), 8)
    cordon(L, [RAMA + n * ancho[:, None], RAMA - n * ancho[:, None]], 6, C['rama'] * .8, C['rama_osc'] * .6, sombra_px=2)


def ramitas_y_hojas(L, delante):
    """Ramitas con hojas y bayas. Unas van detrás de la rama y otras delante."""
    if not delante:
        cordon(L, [bezier((430, 252), (440, 300), (470, 330), (500, 352)),
                   bezier((560, 205), (600, 230), (612, 268), (604, 300)),
                   bezier((120, 600), (70, 590), (40, 560), (30, 520))], 10, C['rama'], C['rama_osc'] * .7)
        hoja(L, (500, 352), 70, 92, 24, C['oro'], C['oro_osc'], .18, 61)
        hoja(L, (604, 300), 96, 104, 26, C['hoja'], C['hoja_osc'], -.15, 63)
        hoja(L, (470, 330), 160, 80, 21, C['hoja'], C['hoja_osc'], .2, 65)
        hoja(L, (30, 520), -110, 96, 24, C['oro'], C['oro_osc'], .2, 67)
        hoja(L, (60, 575), 200, 84, 22, C['hoja'], C['hoja_osc'], -.2, 69)
        hoja(L, (640, 196), -60, 90, 22, C['oro'], C['oro_osc'], .2, 71)
        hoja(L, (330, 312), -70, 84, 22, C['hoja'], C['hoja_osc'], -.18, 73)
    else:
        cordon(L, [bezier((604, 300), (612, 330), (606, 360), (598, 380)),
                   bezier((500, 352), (506, 380), (500, 400), (492, 414))], 4, C['rama'], C['rama_osc'] * .6)
        racimo(L, (596, 398), 7, 12, 81)
        racimo(L, (488, 430), 5, 11, 91)
        racimo(L, (52, 470), 6, 11, 95)
        hoja(L, (150, 560), 168, 96, 25, C['oro'], C['oro_osc'], -.15, 75)
        hoja(L, (112, 660), 205, 76, 20, C['hoja'], C['hoja_osc'], .2, 77)


def sol(L, c=(132, 138), r=46):
    """Un sol de ornamento: pétalos en gota bordados, rojo y oro, y el
    centro de fieltro con su puntada."""
    n = 14
    for i in range(n):
        ang = i * 360 / n + 8
        a = math.radians(ang)
        base = (c[0] + math.cos(a) * r * .78, c[1] + math.sin(a) * r * .78)
        color, osc = (C['baya'], C['baya_osc']) if i % 2 else (C['oro'], C['oro_osc'])
        largo = r * (1.0 if i % 2 else .78)
        hoja(L, base, ang, largo, largo * .3, color, osc, .25, 300 + i, hebra=3.2)
    m = mascara(circulo=(c[0], c[1], r))
    pieza(L, en_caja(fieltro, m, C['oro'], radio=r * S * .8, semilla=31), 5)
    puntadas(L, m, C['baya'] * 1.05, adentro=9, largo=10, hueco=7, grosor=3)
    m = mascara(circulo=(c[0], c[1], r * .42))
    pieza(L, en_caja(fieltro, m, C['baya'], radio=r * S * .4, semilla=33), 3)
    cordon(L, [espiral(c, r * .3, 1.6, 0, 1)], 3.6, C['oro'] * 1.05, C['oro_osc'])


def nubes(L):
    """Nubes de algodón abajo, como en un cielo de lana."""
    rng = np.random.default_rng(5)
    for capa, (y0, color, sem) in enumerate(((728, hexa('#d6f1eb'), 41), (768, hexa('#fbfbf3'), 43))):
        circulos = []
        x = -40
        while x < 700:
            r = rng.uniform(34, 62) if capa else rng.uniform(40, 70)
            circulos.append((x, y0 + rng.uniform(-14, 14) - r * .3, r))
            x += r * rng.uniform(1.0, 1.35)
        big = np.zeros((H * SS, W * SS), np.uint8)
        for cx, cy, r in circulos:
            cv2.circle(big, (int(cx * S * SS), int(cy * S * SS)), int(r * S * SS), 255, -1, cv2.LINE_AA)
        cv2.rectangle(big, (0, int((y0 + 10) * S * SS)), (W * SS, H * SS), 255, -1)
        m = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        rgb, a = en_caja(fieltro, m, color, radio=46, semilla=sem)
        # la sombra de las nubes tira a turquesa
        sombra_tono = np.clip(1 - rgb.mean(2, keepdims=True) / color.mean(), 0, 1)
        rgb = rgb * (1 - sombra_tono * .5) + C['cielo'] * .8 * sombra_tono * .5
        pieza(L, (rgb, a), 7)


def panel_mascara(margen=10, radio=46):
    big = np.zeros((H * SS, W * SS), np.uint8)
    k = S * SS; r = int(radio * k); x0, y0 = int(margen * k), int(margen * k)
    x1, y1 = W * SS - x0, H * SS - y0
    cv2.rectangle(big, (x0 + r, y0), (x1 - r, y1), 255, -1)
    cv2.rectangle(big, (x0, y0 + r), (x1, y1 - r), 255, -1)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        cv2.circle(big, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def panel(E):
    """La escena cosida como un parche: tela de cielo más fina, lo bordado
    encima, recortado, y el canto con cordón de oro y puntada corrida."""
    m = panel_mascara()
    P = transparente()
    tela, _ = punto(np.ones((H, W), np.float32), hexa('#a3ddd3') / .98, celda=(20, 23), semilla=21,
                    plano=True, suave=True)
    pieza(P, (tela, m), 10)
    puntadas(P, m, C['crema'], adentro=16, largo=14, hueco=9, grosor=3.4)
    poner(P, E[0], E[1] * m)
    conts, _ = cv2.findContours((m > .5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    borde_ = [c[:, 0, :].astype(float) / S for c in conts]
    borde_ = [np.vstack([b, b[:1]]) for b in borde_]
    cordon(P, borde_, 11, C['oro'], C['oro_osc'], semilla=9)
    return P


# ── La muda: dibujada de lado, cabeza a la derecha, el vientre abajo ────

MUDA = dict(rot=-52, voltear=True, k=1.0, origen=(0, 0), destino=(282, 484))


def m_(polys):
    return mover(polys, **MUDA)


def muda(L):
    ang = -52                                   # hacia dónde apunta la cabeza
    oro, osc, cl = C['ambar'], C['ambar_osc'], C['ambar_cl']

    # patas del lado de allá, más oscuras
    cordon(L, m_([np.array([[96, 46], [122, 84], [150, 96]]), np.array([[40, 54], [28, 84], [48, 98]]),
                  np.array([[-20, 56], [-44, 88], [-28, 102]])]), 9, oro * .62, osc * .6)

    # abdomen: anillos de atrás hacia delante, cada uno con su relieve
    cola = m_([np.array([[-200, 30], [-236, 40], [-224, 18], [-198, 6]])])
    rgb, a = en_caja(lana, mascara(cola), oro * .9, ang + 90, hebra=5, radio=10, curva=3, semilla=101, barniz=.4)
    pieza(L, (rgb, a), 5)
    for i in range(5, -1, -1):
        cx, ry = -52 - i * 27, 50 - i * 6.5
        anillo = m_([elipse(cx, 6 + i * 2.4, 22, ry)])
        rgb, a = en_caja(lana, mascara(anillo), oro * (1 - i * .04), ang + 90, hebra=5.2, radio=16,
                         curva=5, semilla=110 + i, barniz=.55)
        pieza(L, (rgb, a), 5)
        cordon(L, anillo, 4, oro * .75, osc * .55, semilla=120 + i, sombra_px=1.5)

    # tórax: la joroba
    torax = m_(trazado('M -40 48 C -52 10 -42 -50 -10 -70 C 20 -90 70 -86 94 -52 C 110 -26 110 24 94 48 C 60 66 -10 66 -40 48 Z'))
    rgb, a = en_caja(lana, mascara(torax), oro, ang + 70, hebra=5.5, radio=40, curva=14, semilla=131, barniz=.7)
    pieza(L, (rgb, a), 6)
    cordon(L, m_(trazado('M 22 -82 C 30 -40 30 20 18 60')), 4, oro * .75, osc * .55)

    # la grieta por donde salió: el hueco oscuro y los bordes rasgados, levantados
    hueco = m_(trazado('M -34 -54 L -22 -70 L -8 -62 L 6 -82 L 20 -68 L 36 -86 L 50 -70 L 66 -80 L 78 -62 '
                       'C 58 -46 0 -40 -34 -54 Z'))
    rgb, a = en_caja(fieltro, mascara(hueco), C['hueco'], radio=6, semilla=133)
    pieza(L, (rgb, a), 2)
    cordon(L, m_(trazado('M -34 -54 L -22 -70 L -8 -62 L 6 -82 L 20 -68 L 36 -86 L 50 -70 L 66 -80 L 78 -62')),
           5, cl, osc * .7)
    cordon(L, m_(trazado('M -34 -54 C 0 -42 50 -44 78 -62')), 4, oro * .8, osc * .6)

    # cabeza, con el ojo vacío (una burbuja de ámbar) y la cara estriada
    cab = m_(trazado('M 86 -46 C 118 -62 152 -42 160 -6 C 166 26 148 54 118 58 C 100 60 88 50 86 40 Z'))
    rgb, a = en_caja(lana, mascara(cab), oro, ang + 95, hebra=5, radio=26, curva=10, semilla=141, barniz=.7)
    pieza(L, (rgb, a), 5)
    cordon(L, m_([np.array([[144, 6], [162, 4]]), np.array([[142, 18], [162, 18]]), np.array([[138, 30], [158, 32]])]),
           3.6, oro * .7, osc * .5)
    ojo = m_([elipse(128, -30, 15, 13)])
    rgb, a = en_caja(fieltro, mascara(ojo), cl * 1.05, radio=10, semilla=143)
    pieza(L, (rgb, a), 3)
    cordon(L, ojo, 4, oro * .8, osc * .5)
    brillo = mascara(m_([elipse(123, -35, 4, 3)]))
    poner(L, np.ones((H, W, 3), np.float32), cv2.GaussianBlur(brillo, (0, 0), 1) * .9)

    # contornos del cuerpo
    cordon(L, torax + cab, 5.5, oro * .72, osc * .5)

    # patas de este lado: la garra delantera dentada, las demás articuladas
    garra = m_(trazado('M 98 30 C 120 34 146 60 156 86 C 160 98 146 104 138 94 C 126 76 108 60 94 50 Z'))
    rgb, a = en_caja(lana, mascara(garra), oro, ang + 40, hebra=4.5, radio=10, curva=3, semilla=151, barniz=.6)
    pieza(L, (rgb, a), 4)
    cordon(L, garra, 4, oro * .72, osc * .5)
    cordon(L, m_([np.array([[118, 62], [110, 74]]), np.array([[130, 74], [121, 86]]), np.array([[142, 86], [134, 96]])]),
           3.6, cl, osc * .6)
    cordon(L, m_([np.array([[150, 94], [176, 98], [190, 86], [192, 74]])]), 8.5, oro, osc * .6)
    cordon(L, m_([np.array([[44, 50], [24, 98], [44, 126], [52, 126]]), np.array([[-16, 52], [-50, 102], [-36, 132], [-28, 134]])]),
           10, oro, osc * .6)
    cordon(L, m_([np.array([[24, 98], [31, 84]]), np.array([[-50, 102], [-41, 88]])]), 3, cl, osc * .6)


def muda_punto(x, y):
    return m_([np.array([[x, y]])])[0][0]


# ── La cigarra adulta: el dibujo de siempre, colgada cabeza arriba ──────

ALA = 'M462 230 C410 198 300 194 200 212 C140 224 102 252 106 284 C110 318 160 336 232 336 C302 336 382 320 440 292 C462 280 472 262 468 246 Z'
ABD = 'M476 288 C470 330 420 362 352 366 C316 368 300 352 312 338 C330 318 400 300 446 280 Z'
TOR = 'M440 240 C452 196 520 180 572 194 C606 204 624 232 626 260 C628 292 606 318 570 326 C520 336 470 324 450 302 C436 286 434 262 440 240 Z'
CAB = 'M598 238 C618 222 652 226 668 246 C684 268 682 302 668 320 C654 336 628 338 614 326 C598 312 592 264 598 238 Z'
OJO = (658, 246, 19)
ADULTO = dict(rot=-76, voltear=True, k=.74, origen=(530, 262), destino=(470, 464))


def a_(polys):
    return mover(polys if not isinstance(polys, str) else trazado(polys), **ADULTO)


def a_punto(x, y):
    return a_([np.array([[x, y]])])[0][0]


def ala_venas():
    raiz = np.array([466, 262])
    borde = [(254, 204), (184, 216), (132, 242), (110, 280), (130, 314), (190, 332), (262, 334), (336, 324), (404, 302)]
    radiales = [np.array([raiz, raiz + (np.array(p) - raiz) * .9]) for p in borde]
    fila = [raiz + (np.array(p) - raiz) * .62 for p in borde]
    curva = []
    for a, b in zip(fila, fila[1:]):
        mid = (a + b) / 2; out = mid - raiz; out = out / np.linalg.norm(out)
        ctl = mid + out * np.linalg.norm(b - a) * .3
        t = np.linspace(0, 1, 12)[:, None]
        curva.extend((1 - t) ** 2 * a + 2 * (1 - t) * t * ctl + t ** 2 * b)
    return radiales + [np.array(curva)]


def adulto(L):
    giro = ADULTO['rot']                      # el eje del cuerpo en la escena
    # patas: del vientre a la espalda de la muda, dobladas por el peso
    pies = [muda_punto(104, -42), muda_punto(58, -66), muda_punto(6, -70)]
    raices = [a_punto(624, 330), a_punto(556, 320), a_punto(500, 316)]
    for i, (r, p) in enumerate(zip(raices, pies)):
        d = p - r; n = np.array([d[1], -d[0]]) / (np.linalg.norm(d) + 1e-6)
        if n[1] < 0: n = -n
        rodilla = (r + p) / 2 + n * 16
        cordon(L, [np.array([r, rodilla, p])], 9, C['verde_claro'], C['tinta'], semilla=200 + i)
        cordon(L, [np.array([p, p + d / np.linalg.norm(d) * 9 + n * 4]), np.array([p, p - n * 8])], 4.5, C['tinta'])

    m = mascara(a_(ABD))
    pieza(L, en_caja(lana, m, C['verde'], giro + 70, hebra=6.5, radio=22, curva=8, semilla=211))
    cordon(L, a_(ABD), 6, C['tinta'])

    # el ala recién abierta: tela pálida y casi transparente, las venas bordadas
    m = mascara(a_(ALA))
    rgb, a = en_caja(punto, m, C['ala'], celda=(12, 13), radio=30, semilla=4, angulo=giro + 90, suave=True)
    pieza(L, (rgb, a * .9), 6)
    cordon(L, a_(ala_venas()), 4.6, hexa('#d9a72e'), hexa('#6e5410'))
    cordon(L, a_(ALA), 6.5, C['tinta'])

    m = mascara(a_(TOR))
    pieza(L, en_caja(lana, m, C['verde'], giro + 8, hebra=7, radio=48, curva=20, semilla=231))
    cordon(L, a_('M590 206 C604 232 606 280 594 318'), 5.5, C['tinta'])
    cordon(L, a_(TOR), 6.5, C['tinta'])

    cordon(L, a_('M672 248 C680 240 690 236 702 236 M668 240 C672 230 680 222 690 218'), 5, C['tinta'])
    m = mascara(a_(CAB))
    pieza(L, en_caja(lana, m, C['verde'], giro + 82, hebra=6, radio=30, curva=14, semilla=241))
    cordon(L, a_('M660 280 l20 1 M658 292 l22 1 M656 304 l20 1'), 4.6, C['tinta'])
    cordon(L, a_(CAB), 6.5, C['tinta'])

    cx, cy = a_punto(OJO[0], OJO[1]); r = OJO[2] * ADULTO['k']
    m = mascara(circulo=(cx, cy, r))
    pieza(L, en_caja(fieltro, m, C['crema'], radio=10, semilla=12), 3)
    t = np.linspace(0, 2 * np.pi, 60)[:, None]
    cordon(L, [np.hstack([cx + r * np.cos(t), cy + r * np.sin(t)])], 5.5, C['tinta'])
    return cx, cy


def pupila():
    lado = 48
    rgb, a = transparente(lado, lado)
    m = mascara(circulo=(16, 16, 9.5), w=lado, h=lado, escala=S)
    rgb2, a2 = fieltro(m, hexa('#1f3a25'), radio=6, semilla=2)
    for hx in (-3.3, 3.3):
        hm = mascara(circulo=(16 + hx, 16, 1.7), w=lado, h=lado, escala=S)
        rgb2 = rgb2 * (1 - hm[..., None] * .7)
    br = mascara(circulo=(12.8, 11.8, 2.4), w=lado, h=lado, escala=S)
    rgb2 = rgb2 + br[..., None] * .55
    L = (rgb, a)
    pieza(L, (np.clip(rgb2, 0, 1), a2), 2)
    return L


# ── El fondo, el marco y el título ──────────────────────────────────────

def ruido_ciclico(n, escala, semilla, octavas=1):
    """Ruido que se repite cada n píxeles, para teselas sin costura."""
    rng = np.random.default_rng(semilla)
    total = np.zeros((n, n), np.float32); amp, norm = 1.0, 0.0
    for o in range(octavas):
        g = max(2, int(round(n / max(1, escala / 2 ** o))))
        small = rng.random((g, g)).astype(np.float32)
        big = cv2.resize(np.tile(small, (3, 3)), (n * 3, n * 3), interpolation=cv2.INTER_CUBIC)
        total += amp * big[n:2 * n, n:2 * n]; norm += amp; amp *= .5
    return total / norm


def fondo(n=512):
    """Fieltro turquesa liso (a 2×): solo fibra y nubes suaves, sin dibujo,
    para que la escena mande."""
    fibra = ruido_ciclico(n, 1.4, 61, 2) - .5
    nubes = ruido_ciclico(n, 64, 62, 3) - .5
    tono = 1 + fibra * .16 + nubes * .12
    rgb = C['cielo'][None, None, :] * tono[..., None]
    # pelos sueltos, claros y oscuros, que cruzan el borde y vuelven por el otro lado
    rng = np.random.default_rng(63)
    capa = np.zeros((n * 3, n * 3, 3), np.float32); alfa = np.zeros((n * 3, n * 3), np.float32)
    for _ in range(420):
        x, y = rng.uniform(0, n, 2); a = rng.uniform(0, np.pi); l = rng.uniform(6, 18)
        col = C['cielo'] * (1.22 if rng.random() < .6 else .78)
        for ox in (0, n, 2 * n):
            for oy in (0, n, 2 * n):
                p0 = (int((x + ox) * 4), int((y + oy) * 4))
                p1 = (int((x + ox + math.cos(a) * l) * 4), int((y + oy + math.sin(a) * l) * 4))
                cv2.line(capa, p0, p1, tuple(float(c) for c in col), 1, cv2.LINE_AA, shift=2)
                cv2.line(alfa, p0, p1, .55, 1, cv2.LINE_AA, shift=2)
    capa, alfa = capa[n:2 * n, n:2 * n], alfa[n:2 * n, n:2 * n]
    rgb = rgb * (1 - alfa[..., None]) + capa * alfa[..., None]
    guardar((np.clip(rgb, 0, 1).astype(np.float32), None), 'fondo.webp', 84)


def bordado(texto, tam, color, hebra, nombre, contorno=None, fuente_archivo='georgiaz.ttf'):
    """Texto bordado a punto de satén (a 2×), con cordón alrededor si se pide."""
    ruta = Path('C:/Windows/Fonts') / fuente_archivo
    fuente = ImageFont.truetype(str(ruta), tam) if ruta.exists() else ImageFont.load_default(tam)
    caja = fuente.getbbox(texto)
    mg = int(tam * .25)
    w, h = caja[2] - caja[0] + 2 * mg, caja[3] - caja[1] + 2 * mg
    big = Image.new('L', (w * SS, h * SS), 0)
    ImageDraw.Draw(big).text((mg * SS - caja[0] * SS, mg * SS - caja[1] * SS), texto,
                             font=fuente.font_variant(size=tam * SS), fill=255)
    m = cv2.resize(np.array(big), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    L = transparente(w, h)
    pieza(L, lana(m, color, 62, hebra=hebra, radio=tam * .06, curva=3, semilla=17, brillo=1.05), max(3, tam / 40))
    if contorno is not None:
        conts, _ = cv2.findContours((m > .5).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        lineas = [np.vstack([c[:, 0, :], c[:1, 0, :]]).astype(float) for c in conts if len(c) > 8]
        cordon(L, lineas, tam / 32, contorno, contorno * .45, semilla=19, escala=1, sombra_px=1.5)
    if nombre is None:
        return L
    guardar(L, nombre, 90)


def titulo():
    """«cicada» grande, rojo con cordón de oro; «keep it under» debajo, más
    pequeño, como lema."""
    bordado('cicada', 230, hexa('#d2402e'), 4.4, 'titulo.webp', contorno=C['oro'])
    bordado('keep it under', 96, hexa('#15424c'), 3.0, 'lema.webp')


def flor(L, c, r, petalos, color, osc, centro, semilla, sombra_px=2):
    """Flor del ornamento: pétalos en gota bordados y el botón de fieltro."""
    for i in range(petalos):
        ang = i * 360 / petalos - 90
        a = math.radians(ang)
        base = (c[0] + math.cos(a) * r * .3, c[1] + math.sin(a) * r * .3)
        hoja(L, base, ang, r, r * .42, color, osc, 0, semilla + i, hebra=3, escala=1, sombra_px=sombra_px)
    m = mascara(circulo=(c[0], c[1], r * .38), w=L[0].shape[1], h=L[0].shape[0], escala=1)
    pieza(L, en_caja(fieltro, m, centro, radio=r * .4, semilla=semilla), sombra_px)


def ramillete(L, c, ang, k, semilla, espejo=1):
    """Un ramillete de jojloma: tallo de oro que se curva, hojas en oro y
    verde, un racimo de bayas y una flor roja en la punta."""
    def p(x, y):
        a = math.radians(ang); y *= espejo
        return (c[0] + (x * math.cos(a) - y * math.sin(a)) * k, c[1] + (x * math.sin(a) + y * math.cos(a)) * k)
    tallo = bezier(p(0, 0), p(40, -30), p(90, -10), p(130, -40))
    cordon(L, [tallo], 5 * k, C['oro'], C['oro_osc'], semilla=semilla, escala=1, sombra_px=1.5)
    for j, (f, lado, col) in enumerate(((.2, -1, 'oro'), (.38, 1, 'hoja'), (.56, -1, 'oro'), (.74, 1, 'hoja'))):
        i = int(f * (len(tallo) - 1)); d = tallo[i + 1] - tallo[i - 1]
        a_ = math.degrees(math.atan2(d[1], d[0])) + lado * espejo * 58
        hoja(L, tuple(tallo[i]), a_, 46 * k * (1 - j * .1), 13 * k, C[col], C[col + '_osc'],
             .2 * lado, semilla + j * 3, hebra=3, escala=1, sombra_px=2)
    rama_b = bezier(tallo[int(.45 * len(tallo))], p(70, 20), p(80, 30), p(84, 40))
    cordon(L, [rama_b], 3 * k, C['oro'], C['oro_osc'], escala=1, sombra_px=1)
    racimo(L, tuple(rama_b[-1] + [0, 8 * k]), 6, 7 * k, semilla + 20, escala=1, sombra_px=2)
    flor(L, tuple(tallo[-1]), 22 * k, 7, C['baya'], C['baya_osc'], C['oro'], semilla + 30)


def banner(w=1200, h=630, nombre='banner.jpg', tam=190, sitios=None):
    """El banner para compartir: el ornamento de jojloma sobre punto oscuro
    y el título bordado encima, sin nada más. Con otra medida (la del README
    de cicada) se le pasan sus propios sitios."""
    tela, _ = punto(np.ones((h, w), np.float32), C['noche'] / .9, celda=(26, 29), semilla=9, plano=True, suave=True)
    L = (tela.copy(), None)
    rng = np.random.default_rng(8)
    sitios = sitios or [(70, 90, 20), (250, 40, 160), (420, 100, -10), (800, 90, 190), (980, 40, 20), (1150, 110, 170),
              (60, 330, -30), (150, 560, 10), (360, 540, -20), (1140, 330, 210), (1050, 560, 160), (840, 540, 200),
              (600, 600, -90), (600, 20, 90)]
    for i, (x, y, a) in enumerate(sitios):
        ramillete(L, (x, y), a + rng.uniform(-12, 12), rng.uniform(.95, 1.2), 500 + i * 40, 1 if i % 2 else -1)
    t = bordado('cicada', tam, hexa('#d2402e'), 4, None, contorno=C['oro'])
    th, tw = t[1].shape
    y0, x0 = int(h / 2 - th / 2 - 6), int(w / 2 - tw / 2)
    sub = (L[0][y0:y0 + th, x0:x0 + tw], None)
    sub[0][:] = sub[0] * (1 - t[1][..., None]) + t[0] * t[1][..., None]
    img = Image.fromarray((np.clip(L[0], 0, 1) * 255).astype(np.uint8))
    img.save(OUT / nombre, quality=88, optimize=True)
    print(f'  {nombre}  {w}×{h}  {(OUT / nombre).stat().st_size // 1024} KB')


def icono():
    """El favicon: un botón de fieltro rojo con su cordón y una c bordada."""
    n = 256
    L = transparente(n, n)
    m = mascara(circulo=(128, 128, 112), w=n, h=n, escala=1)
    pieza(L, en_caja(fieltro, m, C['baya'], radio=60, semilla=4), 6)
    t = np.linspace(0, 2 * np.pi, 90)[:, None]
    cordon(L, [np.hstack([128 + 100 * np.cos(t), 128 + 100 * np.sin(t)])], 16, C['oro'], C['oro_osc'], escala=1)
    c = bordado('c', 230, C['crema'], 5, None)
    ch, cw = c[1].shape
    y0, x0 = 128 - ch // 2 - 14, 128 - cw // 2 + 4
    y1, x1 = max(0, y0), max(0, x0)
    sub = (L[0][y1:y0 + ch, x1:x0 + cw], L[1][y1:y0 + ch, x1:x0 + cw])
    poner(sub, c[0][y1 - y0:, x1 - x0:][:sub[1].shape[0], :sub[1].shape[1]], c[1][y1 - y0:, x1 - x0:][:sub[1].shape[0], :sub[1].shape[1]])
    img = Image.fromarray((np.clip(np.dstack([L[0], L[1]]), 0, 1) * 255).astype(np.uint8))
    img.resize((180, 180), Image.LANCZOS).save(HERE / 'apple-touch-icon.png')
    img.resize((64, 64), Image.LANCZOS).save(HERE / 'favicon.png')
    img.save(HERE / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
    print('  favicon.png, favicon.ico, apple-touch-icon.png')


def cuadro_mascara(n, margen, radio):
    """Cuadrado de esquinas redondas, como el de los íconos de Windows."""
    big = np.zeros((n * SS, n * SS), np.uint8)
    r, a, b = radio * SS, margen * SS, (n - margen) * SS
    cv2.rectangle(big, (a + r, a), (b - r, b), 255, -1)
    cv2.rectangle(big, (a, a + r), (b, b - r), 255, -1)
    for cx, cy in ((a + r, a + r), (b - r, a + r), (a + r, b - r), (b - r, b - r)):
        cv2.circle(big, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return cv2.resize(big, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def app(tela_color='#6cc3b6', nombre='app.png'):
    """El ícono de CICADA Studio: la cigarra de frente con las alas abiertas
    (el dibujo de siempre), tejida, sobre un botón de punto turquesa."""
    n = 512
    L = transparente(n, n)
    espejo = lambda polys: [np.asarray(q, float) * [-1, 1] + [n, 0] for q in polys]
    M = lambda polys: mascara(polys, w=n, h=n, escala=1)

    fondo_m = cuadro_mascara(n, 22, 104)
    tela, _ = punto(np.ones((n, n), np.float32), hexa(tela_color) / .98, celda=(22, 25), semilla=31, plano=True, suave=True)
    pieza(L, (tela, fondo_m), 8)
    puntadas(L, fondo_m, C['crema'], adentro=24, largo=15, hueco=10, grosor=3.6)

    # las alas: de atrás hacia delante, primero las traseras
    for base, ang, largo, ancho, curva in (((268, 268), 20, 150, 36, .1), ((270, 238), -14, 206, 54, .1)):
        der = gota(base, ang, largo, ancho, curva)
        for lado, polys in ((1, der), (-1, espejo(der))):
            m = M(polys[:1])
            rgb, a = en_caja(punto, m, C['ala'], celda=(11, 12), radio=26, semilla=7 + abs(int(ang)) + (lado > 0), angulo=90 - ang * lado, suave=True)
            pieza(L, (rgb, a * .94), 7)
            cordon(L, [polys[3]], 4.4, hexa('#d9a72e'), hexa('#6e5410'), escala=1, sombra_px=1.2)
            cordon(L, [np.vstack([polys[0], polys[0][:1]])], 6.5, C['tinta'], escala=1, sombra_px=2)

    # el abdomen, con los anillos bordados
    abd = gota((256, 236), 90, 196, 52)
    m = M(abd[:1])
    pieza(L, en_caja(lana, m, C['verde'], 0, hebra=6.5, radio=40, curva=12, semilla=301), 8)
    for y in (300, 330, 360, 390):
        xs = np.nonzero(m[y] > .5)[0]
        if len(xs) > 6:
            x0, x1 = xs.min() + 5, xs.max() - 5
            cordon(L, [bezier((x0, y - 4), ((2 * x0 + x1) / 3, y + 8), ((x0 + 2 * x1) / 3, y + 8), (x1, y - 4))],
                   4.6, C['tinta'], escala=1, sombra_px=1)
    cordon(L, [np.vstack([abd[0], abd[0][:1]])], 6.5, C['tinta'], escala=1, sombra_px=2)

    # el escudo del tórax, en V, como en el dibujo
    tor = trazado('M184 214 C190 186 322 186 328 214 C330 248 296 280 256 292 C216 280 182 248 184 214 Z')
    m = M(tor)
    pieza(L, en_caja(lana, m, C['verde_claro'], 90, hebra=6, radio=34, curva=12, semilla=311), 6)
    cordon(L, [np.array([(214, 226), (256, 262), (298, 226)], float)], 4.6, C['tinta'], escala=1, sombra_px=1)
    cordon(L, [np.vstack([t, t[:1]]) for t in tor], 6.5, C['tinta'], escala=1, sombra_px=2)

    # las antenas y la cabeza ancha
    ant = bezier((236, 160), (232, 140), (222, 128), (206, 122))
    cordon(L, [ant, espejo([ant])[0]], 5, C['tinta'], escala=1, sombra_px=1.5)
    cab = [elipse(256, 180, 74, 34)]
    m = M(cab)
    pieza(L, en_caja(lana, m, C['verde'], 90, hebra=6, radio=26, curva=10, semilla=321), 6)
    cordon(L, [np.vstack([cab[0], cab[0][:1]])], 6.5, C['tinta'], escala=1, sombra_px=2)

    # los ojos: botones de fieltro crema con la pupila negra y su brillo
    t = np.linspace(0, 2 * np.pi, 60)[:, None]
    for cx in (190, 322):
        cy, r = 168, 27
        m = mascara(circulo=(cx, cy, r), w=n, h=n, escala=1)
        pieza(L, en_caja(fieltro, m, C['crema'], radio=14, semilla=cx), 4)
        cordon(L, [np.hstack([cx + r * np.cos(t), cy + r * np.sin(t)])], 6, C['tinta'], escala=1, sombra_px=1.5)
        mira = 5 if cx < 256 else -5
        m = mascara(circulo=(cx - mira * -1 + (4 if cx < 256 else -4), cy + 3, 12), w=n, h=n, escala=1)
        pieza(L, en_caja(fieltro, m, hexa('#1f3a25'), radio=8, semilla=cx + 1), 2)
        br = mascara(circulo=(cx + (4 if cx < 256 else -4) - 4, cy - 2, 4), w=n, h=n, escala=1)
        poner(L, np.ones((n, n, 3), np.float32), cv2.GaussianBlur(br, (0, 0), 1) * .8)

    conts, _ = cv2.findContours((fondo_m > .5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cordon(L, [np.vstack([c[:, 0, :], c[:1, 0, :]]).astype(float) for c in conts], 14, C['oro'], C['oro_osc'], semilla=33, escala=1)
    img = Image.fromarray((np.clip(np.dstack([L[0], L[1]]), 0, 1) * 255).astype(np.uint8))
    img.save(OUT / nombre, optimize=True)
    print(f'  {nombre}  {n}×{n}')
    return img


if __name__ == '__main__':
    import sys
    OUT.mkdir(exist_ok=True)
    solo = set(sys.argv[1:])
    if not solo or 'escena' in solo:
        print('  tejiendo la escena…')
        E = transparente()
        sol(E)
        ramitas_y_hojas(E, delante=False)
        rama(E)
        muda(E)
        ramitas_y_hojas(E, delante=True)
        nubes(E)
        E = panel(E)
        guardar(E, 'escena.webp')
        B = transparente()
        ojo = adulto(B)
        guardar(B, 'cigarra.webp')
        P = pupila(); guardar(P, 'pupila.webp', 92)
        print(f'  el ojo está en {ojo[0]:.1f}, {ojo[1]:.1f} (de 640 × 800)')
    if not solo or 'fondo' in solo:
        fondo()
    if not solo or 'titulo' in solo:
        titulo()
    if not solo or 'banner' in solo:
        banner()
    if not solo or 'icono' in solo:
        icono()
    if not solo or 'app' in solo:
        app()
        banner(1600, 500, 'banner-repo.jpg', 200, [
            (60, 80, 20), (300, 40, 165), (560, 50, -12), (1030, 50, 192), (1290, 40, 15), (1540, 90, 168),
            (70, 330, -32), (230, 470, 8), (500, 480, -18), (1100, 480, 198), (1370, 470, 172), (1530, 330, 212),
            (760, 30, 4)])
