"""Verifica los parches de la malla: nº de caras y centros por parche.

    Lee constant/polyMesh/{points,faces,boundary} y para cada parche
    imprime nº de caras, rango de x/y/z de sus centros y área total.
    Uso: python3 ver_parches.py <caso>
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


def leer_parches(caso):
    """Devuelve {nombre: (nFaces, startFace)} de polyMesh/boundary."""
    texto = (caso / "constant/polyMesh/boundary").read_text()
    parches = {}
    for m in re.finditer(
            r"(\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);",
            texto):
        parches[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return parches


def area_cara(puntos, cara):
    """Devuelve el área de una cara plana por triangulación en abanico."""
    pts = puntos[cara]
    centro = pts.mean(axis=0)
    area = 0.0
    for i in range(len(cara)):
        a, b = pts[i] - centro, pts[(i + 1) % len(cara)] - centro
        area += 0.5 * np.linalg.norm(np.cross(a, b))
    return area


def main():
    """Imprime el resumen de cada parche del caso dado."""
    caso = Path(sys.argv[1])
    puntos = leer_puntos(caso)
    caras = leer_caras(caso)
    parches = leer_parches(caso)
    centros = np.array([puntos[c].mean(axis=0) for c in caras])
    for nombre, (n, start) in parches.items():
        cc = centros[start:start + n]
        areas = np.array([area_cara(puntos, caras[start + i])
                          for i in range(n)])
        print("%s: n=%d x[%.2f, %.2f] y[%.2f, %.2f] z[%.2f, %.2f] "
              "área total=%.4f min=%.3g"
              % (nombre, n, cc[:, 0].min(), cc[:, 0].max(),
                 cc[:, 1].min(), cc[:, 1].max(), cc[:, 2].min(),
                 cc[:, 2].max(), areas.sum(), areas.min()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
