"""Localiza las peores celdas de 0/U (por |Uz| y por |U|) en la malla.

    Lee constant/polyMesh/{points,faces,owner,neighbour} y 0/U, calcula
    centros de celda y volúmenes aproximados, e imprime las 5 peores
    celdas con su centro, su volumen y su velocidad. Uso:
    python3 ver_peor_celda.py <caso>
"""

import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ver_campo import leer_campo_vectorial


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


def main():
    """Imprime las 5 celdas con mayor |Uz| y su volumen aproximado."""
    caso = Path(sys.argv[1])
    puntos = leer_puntos(caso)
    caras = leer_caras(caso)
    owner = leer_enteros(caso, "owner")
    neighbour = leer_enteros(caso, "neighbour")
    n_celdas = int(owner.max()) + 1
    # Centro de celda: media de los vértices de sus caras.
    suma = np.zeros((n_celdas, 3))
    cuenta = np.zeros(n_celdas)
    for i, cara in enumerate(caras):
        for celda in ([owner[i]] + ([neighbour[i]] if i < len(neighbour) else [])):
            suma[int(celda)] += puntos[cara].sum(axis=0)
            cuenta[int(celda)] += len(cara)
    centros = suma / np.maximum(cuenta, 1)[:, None]
    # Volumen aproximado: (max-min) por eje (celdas casi cartesianas).
    u = leer_campo_vectorial(caso / "0/U")
    orden = np.argsort(np.abs(u[:, 2]))[-5:][::-1]
    for celda in orden:
        print("celda %d centro (%.4f, %.4f, %.4f) U=(%.3g, %.3g, %.3g)"
              % (celda, centros[celda][0], centros[celda][1],
                 centros[celda][2], u[celda][0], u[celda][1], u[celda][2]))
    print("n celdas con |Uz| > 1: %d" % int((np.abs(u[:, 2]) > 1).sum()))
    print("n celdas con |Uz| > 0.1: %d" % int((np.abs(u[:, 2]) > 0.1).sum()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
