"""Lee 0/U y 0/p de un caso y reporta min/max de |U| y p.

    Uso: python3 ver_campo.py <caso>. Sirve para detectar campos
    explotados tras potentialFoam o foamRun.
"""

import re
import sys
from pathlib import Path

import numpy as np


def leer_campo_vectorial(ruta):
    """Devuelve el array (n, 3) del internalField de un campo vectorial.

    Parámetros: ruta (Path al archivo 0/U). Soporta internalField
    uniform (devuelve un array de 1 fila) y nonuniform List<vector>.
    Devuelve None si no se encuentra el campo.
    """
    texto = Path(ruta).read_text()
    m = re.search(r"internalField\s+nonuniform List<vector>\s*\d+\s*\((.*?)\)\s*;",
                  texto, re.S)
    if m:
        vals = np.fromstring(re.sub(r"[()]", " ", m.group(1)), sep=" ")
        return vals.reshape(-1, 3)
    m = re.search(r"internalField\s+uniform\s*\(([^)]*)\)", texto)
    if m:
        return np.fromstring(m.group(1), sep=" ").reshape(1, 3)
    return None


def leer_campo_escalar(ruta):
    """Devuelve el array (n,) del internalField de un campo escalar.

    Parámetros: ruta (Path al archivo 0/p). Como leer_campo_vectorial
    pero para List<scalar> o uniform escalar.
    """
    texto = Path(ruta).read_text()
    m = re.search(r"internalField\s+nonuniform List<scalar>\s*\d+\s*\((.*?)\)\s*;",
                  texto, re.S)
    if m:
        return np.fromstring(m.group(1), sep=" ")
    m = re.search(r"internalField\s+uniform\s+([-\d.e+]+)", texto)
    if m:
        return np.array([float(m.group(1))])
    return None


def main():
    """Imprime min/max/media de |U| y p del caso dado."""
    caso = Path(sys.argv[1])
    u = leer_campo_vectorial(caso / "0/U")
    if u is not None:
        mag = np.linalg.norm(u, axis=1)
        print("U celdas: n=%d min|U|=%.3f max|U|=%.3f media=%.3f"
              % (len(mag), mag.min(), mag.max(), mag.mean()))
        print("peor celda U:", u[int(np.argmax(mag))])
    p = leer_campo_escalar(caso / "0/p")
    if p is not None:
        print("p celdas: n=%d min=%.3f max=%.3f"
              % (len(p), p.min(), p.max()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
