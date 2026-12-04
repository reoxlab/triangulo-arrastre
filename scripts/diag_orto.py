"""Mide la no-ortogonalidad por cara y revisa la suavidad de la pared.

    Lee constant/polyMesh/{points,faces,owner,neighbour,boundary} del
    caso dado, calcula el ángulo entre la normal de cada cara interna y
    el vector entre centros de celda, e imprime las 10 peores caras y
    un resumen por región. También lista la superficie superior de la
    pared (y frente a x) para detectar oscilaciones del spline.
    Uso: python3 diag_orto.py <caso>
"""

import re
import sys
from pathlib import Path

import numpy as np


def _cuerpo(texto):
    """Devuelve el texto entre el primer '(' y el último ')'."""
    return texto[texto.index("(") + 1: texto.rindex(")")]


def leer_puntos(caso):
    """Devuelve los puntos de la malla como array (n, 3) en metros."""
    texto = _cuerpo((caso / "constant/polyMesh/points").read_text())
    numeros = np.fromstring(re.sub(r"[()]", " ", texto), sep=" ")
    return numeros.reshape(-1, 3)


def leer_caras(caso):
    """Devuelve la lista de caras (cada una, lista de índices de punto)."""
    texto = _cuerpo((caso / "constant/polyMesh/faces").read_text())
    caras = []
    for m in re.finditer(r"\(([^()]*)\)", texto):
        partes = m.group(1).split()
        if partes and partes[0].isdigit():
            caras.append([int(p) for p in partes])
    return caras


def leer_enteros(caso, nombre):
    """Devuelve un array de enteros del archivo polyMesh dado."""
    texto = _cuerpo((caso / "constant/polyMesh" / nombre).read_text())
    return np.fromstring(re.sub(r"[()]", " ", texto), sep=" ",
                         dtype=int)


def leer_parches(caso):
    """Devuelve {nombre: (nFaces, startFace)} de polyMesh/boundary."""
    texto = (caso / "constant/polyMesh/boundary").read_text()
    parches = {}
    for m in re.finditer(
            r"(\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);",
            texto):
        parches[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return parches


def centros_caras(puntos, caras):
    """Devuelve el centro de cada cara como array (n, 3) en metros."""
    return np.array([puntos[c].mean(axis=0) for c in caras])


def normal_cara(puntos, cara):
    """Devuelve la normal (Newell) no unitaria de una cara."""
    pts = puntos[cara]
    normal = np.zeros(3)
    for i in range(len(cara)):
        a, b = pts[i], pts[(i + 1) % len(cara)]
        normal[0] += (a[1] - b[1]) * (a[2] + b[2])
        normal[1] += (a[2] - b[2]) * (a[0] + b[0])
        normal[2] += (a[0] - b[0]) * (a[1] + b[1])
    return normal


def main():
    """Imprime las peores caras y la suavidad de la pared superior."""
    caso = Path(sys.argv[1])
    puntos = leer_puntos(caso)
    caras = leer_caras(caso)
    owner = leer_enteros(caso, "owner")
    neighbour = leer_enteros(caso, "neighbour")
    parches = leer_parches(caso)
    n_caras = len(caras)
    n_internas = int(neighbour.shape[0]) if neighbour.size else 0
    # Centros de celda: media de los vértices de sus caras.
    centros_celda = {}
    for i, cara in enumerate(caras):
        for celda in ([owner[i]] + ([neighbour[i]] if i < n_internas else [])):
            centros_celda.setdefault(int(celda), []).append(cara)
    cc = {}
    for celda, lista in centros_celda.items():
        verts = np.unique(np.concatenate(lista))
        cc[celda] = puntos[verts].mean(axis=0)
    angulos = np.zeros(n_internas)
    for i in range(n_internas):
        n = normal_cara(puntos, caras[i])
        d = cc[int(neighbour[i])] - cc[int(owner[i])]
        nn = np.linalg.norm(n)
        dd = np.linalg.norm(d)
        if nn == 0 or dd == 0:
            angulos[i] = 0.0
        else:
            angulos[i] = np.degrees(np.arccos(
                min(1.0, abs(float(n @ d)) / (nn * dd))))
    ccara = centros_caras(puntos, caras)
    print("caras internas: %d, ángulo medio: %.1f, p90: %.1f, max: %.1f"
          % (n_internas, angulos.mean(), np.percentile(angulos, 90),
             angulos.max()))
    peores = np.argsort(angulos)[-10:][::-1]
    for i in peores:
        print("  cara %d ángulo %.1f centro (%.3f, %.3f)"
              % (i, angulos[i], ccara[i][0], ccara[i][1]))
    # Pared: centros de cara del parche walls, ordenados por x.
    n_faces, start = parches["walls"]
    pared = ccara[start:start + n_faces]
    sup = pared[pared[:, 1] > 0.02]
    sup = sup[np.argsort(sup[:, 0])]
    print("pared superior: %d caras; y(x) en x = 0.01..0.99:" % len(sup))
    for x in [0.01, 0.05, 0.1, 0.3, 0.5, 0.7, 0.9, 0.99]:
        j = int(np.argmin(np.abs(sup[:, 0] - x)))
        print("  x=%.2f y=%.5f" % (sup[j, 0], sup[j, 1]))
    # Monotonía de y en la pared superior entre x=0.05 y 0.5.
    tramo = sup[(sup[:, 0] > 0.05) & (sup[:, 0] < 0.5)]
    dy = np.diff(tramo[:, 1])
    print("pared superior x 0.05-0.5: cambios de signo de dy: %d de %d"
          % (int((np.diff(np.sign(dy)) != 0).sum()), len(dy)))
    # Ángulo medio por distancia a la pared (perfil NACA 0012 girado:
    # se aproxima por |y| en la banda x 0.2-0.8, donde el perfil es fino).
    print("ángulo medio por |y| (x en 0.2-0.8, caras internas):")
    banda = (ccara[:n_internas, 0] > 0.2) & (ccara[:n_internas, 0] < 0.8)
    for y0, y1 in [(0, 0.01), (0.01, 0.05), (0.05, 0.2), (0.2, 1), (1, 11)]:
        sel = banda & (np.abs(ccara[:n_internas, 1]) >= y0) & (
            np.abs(ccara[:n_internas, 1]) < y1)
        if sel.sum():
            print("  |y| [%g, %g): n=%d media=%.1f"
                  % (y0, y1, int(sel.sum()), float(angulos[sel].mean())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
