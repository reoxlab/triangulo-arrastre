"""Diagnóstico rápido: dónde están las caras no-ortogonales de la malla.

    Lee constant/polyMesh/{points,faces,owner,neighbour} y el faceSet
    constant/polyMesh/sets/nonOrthoFaces, y resume la distribución de
    las caras malas en x e y. Uso: python3 diag_nonortho.py <caso>
"""

import re
import sys
from pathlib import Path

import numpy as np


def leer_lista(ruta, etiqueta):
    """Lee un archivo OpenFOAM con una lista y devuelve sus elementos.

    Parámetros: ruta (Path), etiqueta (nombre para el error).
    Devuelve una lista de cadenas (una por elemento). Solo soporta el
    formato ascii con contador y paréntesis externos.
    """
    texto = Path(ruta).read_text()
    ini = texto.index("(")
    fin = texto.rindex(")")
    cuerpo = texto[ini + 1:fin].strip()
    return cuerpo


def leer_puntos(caso):
    """Devuelve los puntos de la malla como array (n, 3) en metros."""
    texto = leer_lista(caso / "constant/polyMesh/points", "points")
    numeros = np.fromstring(re.sub(r"[()]", " ", texto), sep=" ")
    return numeros.reshape(-1, 3)


def leer_caras(caso):
    """Devuelve la lista de caras (cada una, lista de índices de punto)."""
    texto = leer_lista(caso / "constant/polyMesh/faces", "faces")
    caras = []
    for m in re.finditer(r"\(([^()]*)\)", texto):
        partes = m.group(1).split()
        if partes and partes[0].isdigit():
            caras.append([int(p) for p in partes])
    return caras


def leer_set(caso, nombre):
    """Devuelve los índices del faceSet dado como array de enteros."""
    texto = (caso / "constant/polyMesh/sets" / nombre).read_text()
    ini = texto.index("(")
    fin = texto.rindex(")")
    cuerpo = texto[ini + 1:fin].strip().split()
    return np.array([int(v) for v in cuerpo if v.lstrip("-").isdigit()])


def main():
    """Resume la ubicación de las caras del set dado del caso dado."""
    caso = Path(sys.argv[1])
    nombre_set = sys.argv[2] if len(sys.argv) > 2 else "nonOrthoFaces"
    puntos = leer_puntos(caso)
    caras = leer_caras(caso)
    malas = leer_set(caso, nombre_set)
    centros = np.array([puntos[c].mean(axis=0) for c in caras])
    malos = centros[malas]
    print("caras totales: %d, no-ortogonales: %d" % (len(caras), len(malas)))
    print("x malas: min %.2f max %.2f media %.2f" % (
        malos[:, 0].min(), malos[:, 0].max(), malos[:, 0].mean()))
    print("y malas: min %.2f max %.2f media %.2f" % (
        malos[:, 1].min(), malos[:, 1].max(), malos[:, 1].mean()))
    # Histograma por bandas en x.
    for x0, x1 in [(-10, -2), (-2, 0), (0, 1), (1, 2), (2, 5), (5, 15)]:
        n = int(((malos[:, 0] >= x0) & (malos[:, 0] < x1)).sum())
        print("  x en [%g, %g): %d" % (x0, x1, n))
    # Histograma por bandas en |y|.
    ay = np.abs(malos[:, 1])
    for y0, y1 in [(0, 0.2), (0.2, 1), (1, 3), (3, 6), (6, 11)]:
        n = int(((ay >= y0) & (ay < y1)).sum())
        print("  |y| en [%g, %g): %d" % (y0, y1, n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
