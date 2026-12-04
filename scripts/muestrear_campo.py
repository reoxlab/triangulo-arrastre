"""Muestrea (Ux, Uy) y |U| de los casos resueltos en rejillas regulares.

    Lee la malla (scripts/leer_openfoam.py: centros de celda) y el
    campo U de los últimos instantes reconstruidos de cada caso, los
    promedia en el tiempo y los proyecta en una rejilla regular
    x [-0,6, 1,4] m, y [-0,3, 0,3] m, paso 0,01 m, promediando las
    celdas en una caja de 0,014 x 0,014 m alrededor de cada nodo
    (cKDTree de scipy); si la caja está vacía se toma la celda más
    cercana a menos de 0,08 m, y si no la hay el nodo queda a cero
    (sólido: ahí no hay aire y las líneas de corriente se detienen).

    Uso: python3 scripts/muestrear_campo.py [runs] [resultados]

    Escribe resultados/campos.npz (xs, ys, U[orientación] y rapidez) y
    resultados/campos.txt con el resumen.

    Supuestos y límites:
    - El campo es 2D por simetría (la malla snappy tiene varias capas
      en z junto al triángulo, pero el flujo no varía en z): se usan
      todas las celdas proyectadas al plano xy.
    - Paso de rejilla 0,01 m: cerca del triángulo cada nodo promedia
      varias celdas (malla de 0,0016 m); lejos, la malla se engruesa a
      0,05 m y el relleno por celda más cercana no inventa estructura
      (campo casi uniforme).
    - Los cuatro casos son SIMPLE estacionarios con estela oscilante:
      un solo instante no representa el campo medio (a x = 0,3 m el
      ancho de estela salía 0,000 m en las cuatro orientaciones). Se
      promedian los 3 últimos instantes escritos (1000, 1100, 1200: la
      misma ventana que el promedio de fuerzas de extraer_fuerzas.py)
      y se guarda un solo campo por orientación, con instante «media».
"""

import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from leer_openfoam import centros_celda, leer_campo_vectorial

ORIENTACIONES_ORDEN = ["punta-arriba", "base-frente", "punta-abajo",
                       "vertice-frente"]
XS = np.round(np.arange(-0.6, 1.41, 0.01), 2)  # 201 nodos
YS = np.round(np.arange(-0.3, 0.31, 0.01), 2)  # 61 nodos
RADIO_CAJA = 0.014  # semiancho de la caja de promediado, en metros
RADIO_LEJOS = 0.08  # radio máximo para la celda más cercana, en metros
                    # (0,08 cubre la diagonal de la celda gruesa de
                    # fondo, 0,05 m: con menos quedaban nodos a cero
                    # lejos del triángulo)


N_INSTANTES_MEDIA = 3  # instantes promediados (ventana de fuerzas)


def ultimos_tiempos(caso, n=N_INSTANTES_MEDIA):
    """Devuelve los nombres de los n últimos directorios de tiempo.

    Parámetros: caso (Path del caso), n (cuántos). Los tiempos son
    directorios con nombre numérico que contienen un fichero U; el
    «0» es la condición inicial y no cuenta. Devuelve la lista
    ordenada de menor a mayor; si hay menos de n, devuelve los que
    haya.
    """
    tiempos = [d for d in Path(caso).iterdir()
               if d.is_dir() and (d / "U").exists()
               and d.name.replace(".", "", 1).isdigit()
               and d.name != "0"]
    tiempos.sort(key=lambda d: float(d.name))
    return [d.name for d in tiempos[-n:]]


def ultimo_tiempo(caso):
    """Devuelve el nombre del último directorio de tiempo del caso.

    Parámetros: caso (Path del caso). Los tiempos son directorios con
    nombre numérico que contienen un fichero U. Devuelve el mayor.
    """
    return ultimos_tiempos(caso, 1)[0]


def muestrear_plano(centros, velocidades):
    """Proyecta (Ux, Uy) en la rejilla regular XS x YS.

    Parámetros: centros (n, 3) en metros, velocidades (n, 3) en m/s.
    Devuelve U (len(YS), len(XS), 2) en m/s y N (len(YS), len(XS)) con
    el número de celdas promediadas por nodo. Los nodos sin celdas
    cerca quedan a cero (sólido); RADIO_LEJOS cubre la celda gruesa
    de fondo (0,05 m), así que fuera del sólido no quedan ceros.
    """
    xy = centros[:, :2]
    arbol = cKDTree(xy)
    gx, gy = np.meshgrid(XS, YS)
    nodos = np.column_stack([gx.ravel(), gy.ravel()])
    U = np.zeros((len(YS), len(XS), 2))
    N = np.zeros((len(YS), len(XS)), dtype=int)
    vecinos = arbol.query_ball_point(nodos, RADIO_CAJA)
    for k, idx in enumerate(vecinos):
        j, i = divmod(k, len(XS))
        if idx:
            N[j, i] = len(idx)
            U[j, i] = velocidades[idx][:, :2].mean(axis=0)
        else:
            dist, cerca = arbol.query(nodos[k])
            if dist <= RADIO_LEJOS:
                N[j, i] = 1
                U[j, i] = velocidades[cerca][:2]
    return U, N


def muestrear_caso(caso):
    """Muestrea un caso y devuelve {"media": U} en la rejilla.

    Parámetros: caso (Path del caso). Promedia el campo U de los
    últimos N_INSTANTES_MEDIA instantes escritos (la misma ventana
    que el promedio de fuerzas) antes de proyectarlo en la rejilla:
    con estela oscilante, un solo instante no representa el campo
    medio. Devuelve un dict con la única clave «media».
    """
    instantes = ultimos_tiempos(caso)
    centros = centros_celda(caso)
    campos = [muestrear_plano(
        centros, leer_campo_vectorial(caso / t / "U"))[0]
        for t in instantes]
    media = sum(campos) / len(campos)
    return {"media": media}


def main():
    """Muestrea las cuatro orientaciones y escribe resultados/campos.npz."""
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("runs")
    salida = (Path(sys.argv[2]) if len(sys.argv) > 2
              else Path("resultados"))
    salida.mkdir(parents=True, exist_ok=True)
    datos = {"xs": XS, "ys": YS}
    lineas = ["Campos muestreados (rejilla x [-0,6, 1,4] m, y [-0,3, 0,3] m,",
              "paso 0,01 m; rapidez máxima por instante en m/s)", ""]
    for clave in ORIENTACIONES_ORDEN:
        campos = muestrear_caso(raiz / clave)
        for instante, U in campos.items():
            datos["%s_%s" % (clave, instante)] = U
            rapidez = np.linalg.norm(U, axis=2)
            lineas.append("%-15s t=%-5s |U|max = %5.2f m/s, media = %5.2f"
                          % (clave, instante, rapidez.max(),
                             rapidez.mean()))
            print(lineas[-1])
    np.savez_compressed(salida / "campos.npz", **datos)
    (salida / "campos.txt").write_text("\n".join(lineas) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
