"""Traza líneas de corriente reales sobre los campos muestreados.

    Lee resultados/campos.npz (scripts/muestrear_campo.py: (Ux, Uy) en
    rejilla x [-0,6, 1,4] m, y [-0,3, 0,3] m, paso 0,01 m) e integra
    líneas de corriente con Runge-Kutta de 4º orden (RK4) en longitud
    de arco, con interpolación bilineal del campo. Escribe
    resultados/streamlines.npz con las líneas por orientación, que es
    lo que dibuja render/video_pygame.py.

    Semillas: una fila aguas arriba, x = -0,55 m, y de -0,28 a 0,28 m
    cada 0,02 m (29 semillas por orientación). No se siembran líneas
    dentro del triángulo: cada línea que lo rodea lo hace porque el
    campo resuelto la lleva; las que chocan con el triángulo se
    detienen en el muro, como corresponde. Se descartan las líneas de
    menos de 0,5 m (choques casi inmediatos), que solo añaden ruido
    visual.

    Integrador y paradas:
    - RK4 clásico en longitud de arco: dx/ds = U/|U|, paso ds = 0,0025 m
      (un cuarto del paso de la rejilla, 0,01 m).
    - Parada: rapidez local < 0,08 m/s (aire parado o muro sólido),
      salida de la rejilla, o 800 pasos (2 m de línea).
    - Solo integración hacia adelante (aguas abajo): las semillas ya
      están aguas arriba; integrar hacia atrás duplicaría líneas fuera
      del dominio.

    Uso: python3 scripts/streamlines.py [resultados]

    Supuestos y límites:
    - La rejilla de 0,01 m difumina los detalles menores que ~1 cm: las
      líneas son las del campo muestreado, no las del campo de celda.
"""

import sys
from pathlib import Path

import numpy as np

SEMILLAS_X = -0.55  # fila de semillas aguas arriba, en metros
SEMILLAS_Y = np.round(np.arange(-0.28, 0.281, 0.02), 2)  # 29 semillas
DS = 0.0025  # paso de integración en longitud de arco, en metros
MAX_PASOS = 800  # tope de pasos por línea (2 m de línea)
UMBRAL_PARADA = 0.08  # rapidez mínima local para seguir, en m/s
LONG_MIN = 0.5  # longitud mínima de línea para conservarla, en metros


def velocidad_bilineal(xs, ys, U, x, y):
    """Interpola bilinealmente (Ux, Uy) en el punto (x, y) [m].

    Parámetros: xs, ys (nodos de la rejilla en metros), U (ny, nx, 2)
    en m/s, x, y (punto en metros). Devuelve (ux, uy) en m/s, o
    (0, 0) si el punto cae fuera de la rejilla. Los nodos sobre el
    triángulo sólido valen cero, así que la interpolación frena la línea
    al acercarse al muro.
    """
    if x < xs[0] or x > xs[-1] or y < ys[0] or y > ys[-1]:
        return 0.0, 0.0
    fx = (x - xs[0]) / (xs[1] - xs[0])
    fy = (y - ys[0]) / (ys[1] - ys[0])
    i = min(int(fx), len(xs) - 2)
    j = min(int(fy), len(ys) - 2)
    ax, ay = fx - i, fy - j
    u = (U[j, i] * (1 - ax) * (1 - ay) + U[j, i + 1] * ax * (1 - ay)
         + U[j + 1, i] * (1 - ax) * ay + U[j + 1, i + 1] * ax * ay)
    return float(u[0]), float(u[1])


def integrar_linea(xs, ys, U, x0, y0):
    """Integra una línea de corriente RK4 desde (x0, y0) [m].

    Parámetros: xs, ys, U (campo muestreado), x0, y0 (semilla en
    metros). Devuelve un array (m, 2) con los puntos de la línea en
    metros, o un array vacío si la línea es más corta que LONG_MIN.
    """
    puntos = [(x0, y0)]
    x, y = x0, y0
    for _ in range(MAX_PASOS):
        ux, uy = velocidad_bilineal(xs, ys, U, x, y)
        rapidez = float(np.hypot(ux, uy))
        if rapidez < UMBRAL_PARADA:
            break
        dx1, dy1 = ux / rapidez, uy / rapidez
        ux2, uy2 = velocidad_bilineal(xs, ys, U, x + 0.5 * DS * dx1,
                                      y + 0.5 * DS * dy1)
        r2 = float(np.hypot(ux2, uy2))
        if r2 < UMBRAL_PARADA:
            break
        dx2, dy2 = ux2 / r2, uy2 / r2
        ux3, uy3 = velocidad_bilineal(xs, ys, U, x + 0.5 * DS * dx2,
                                      y + 0.5 * DS * dy2)
        r3 = float(np.hypot(ux3, uy3))
        if r3 < UMBRAL_PARADA:
            break
        dx3, dy3 = ux3 / r3, uy3 / r3
        ux4, uy4 = velocidad_bilineal(xs, ys, U, x + DS * dx3,
                                      y + DS * dy3)
        r4 = float(np.hypot(ux4, uy4))
        if r4 < UMBRAL_PARADA:
            break
        dx4, dy4 = ux4 / r4, uy4 / r4
        x += DS * (dx1 + 2 * dx2 + 2 * dx3 + dx4) / 6.0
        y += DS * (dy1 + 2 * dy2 + 2 * dy3 + dy4) / 6.0
        puntos.append((x, y))
    linea = np.array(puntos)
    if len(linea) < 2:
        return np.empty((0, 2))
    longitud = float(np.linalg.norm(np.diff(linea, axis=0), axis=1).sum())
    return linea if longitud >= LONG_MIN else np.empty((0, 2))


def trazar_campo(xs, ys, U):
    """Traza las líneas de corriente de un campo muestreado.

    Parámetros: xs, ys, U (campo). Devuelve una lista de arrays (m, 2)
    con las líneas conservadas (longitud >= LONG_MIN).
    """
    lineas = []
    for y0 in SEMILLAS_Y:
        linea = integrar_linea(xs, ys, U, SEMILLAS_X, float(y0))
        if len(linea):
            lineas.append(linea)
    return lineas


def main():
    """Traza las líneas de todos los campos y escribe streamlines.npz."""
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("resultados")
    datos = np.load(raiz / "campos.npz")
    xs, ys = datos["xs"], datos["ys"]
    salida = {}
    for clave in datos.files:
        if clave in ("xs", "ys"):
            continue
        lineas = trazar_campo(xs, ys, datos[clave])
        salida[clave] = np.array(lineas, dtype=object)
        print("%s: %d líneas" % (clave, len(lineas)))
    np.savez_compressed(raiz / "streamlines.npz", **salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
