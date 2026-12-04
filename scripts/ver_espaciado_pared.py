"""Mide el espaciado entre caras de pared a lo largo del perfil.

    Lee constant/polyMesh/{points,faces,boundary}, toma el parche walls,
    ordena las caras superiores por x e imprime la distancia entre
    centros consecutivos en varias estaciones. Uso:
    python3 ver_espaciado_pared.py <caso>
"""

import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ver_parches import _cuerpo, leer_caras, leer_parches, leer_puntos


def main():
    """Imprime el espaciado de pared en varias estaciones de la cuerda."""
    caso = Path(sys.argv[1])
    puntos = leer_puntos(caso)
    caras = leer_caras(caso)
    parches = leer_parches(caso)
    n, start = parches["walls"]
    centros = np.array([puntos[c].mean(axis=0)
                        for c in caras[start:start + n]])
    sup = centros[centros[:, 1] > 0.02]
    sup = sup[np.argsort(sup[:, 0])]
    dx = np.diff(sup[:, 0])
    print("caras pared superior: %d" % len(sup))
    print("dx min=%.5f max=%.5f media=%.5f m"
          % (dx.min(), dx.max(), dx.mean()))
    for x in [0.005, 0.02, 0.05, 0.1, 0.3, 0.5, 0.7, 0.9, 0.98, 0.995]:
        j = int(np.argmin(np.abs(sup[:, 0] - x)))
        lo = max(j - 1, 0)
        print("  x=%.3f dx_local=%.5f m" % (sup[j, 0], dx[lo]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
