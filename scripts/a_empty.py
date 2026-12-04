"""Convierte el parche frontAndBack de un caso snappy a tipo `empty`.

    snappyHexMesh no admite parches `empty` en la malla de fondo, así
    que el fondo lleva frontAndBack como `patch` y, tras el mallado,
    este script cambia su tipo a `empty` en constant/polyMesh/boundary
    (la malla tiene una celda en z con caras planas en z = 0 y z = 0.1,
    así que el cambio es válido). Uso:

        python3 scripts/a_empty.py runs/<clave>

    Supuestos y límites:
    - El caso debe tener ya constant/polyMesh/boundary con un bloque
      frontAndBack. Si no lo encuentra, sale con error sin tocar nada.
"""

import re
import sys
from pathlib import Path


def a_empty(caso):
    """Cambia frontAndBack a empty en el boundary del caso dado.

    Parámetros: caso (Path del caso). Devuelve True si cambió el tipo
    (o ya era empty) y False si no encontró el parche. Reescribe el
    archivo solo si cambia algo.
    """
    ruta = Path(caso) / "constant" / "polyMesh" / "boundary"
    texto = ruta.read_text()
    patron = re.compile(
        r"(frontAndBack\s*\{\s*type\s+)patch(\s*;)", re.MULTILINE)
    nuevo, n = patron.subn(r"\1empty\2", texto)
    if n == 0:
        if re.search(r"frontAndBack\s*\{\s*type\s+empty\s*;",
                     texto):
            return True
        return False
    ruta.write_text(nuevo)
    return True


def main():
    """Convierte el caso dado por argv[1] y resume el resultado."""
    caso = Path(sys.argv[1])
    if a_empty(caso):
        print("frontAndBack -> empty en %s" % caso)
        return 0
    print("no se encontró frontAndBack como patch en %s" % caso,
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
