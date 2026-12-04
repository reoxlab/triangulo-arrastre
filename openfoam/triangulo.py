"""Geometría de las cuatro orientaciones del triángulo equilátero.

    El mismo triángulo equilátero de lado L = 0,1 m, con el centroide
    en el origen, en cuatro orientaciones con el flujo de izquierda a
    derecha (+x):

    1. punta-arriba: un vértice arriba (+y), base horizontal abajo.
    2. base-frente: base plana vertical enfrentando el flujo (oeste),
       vértice apuntando aguas abajo (+x).
    3. punta-abajo: un vértice abajo (-y), base horizontal arriba.
    4. vertice-frente: un vértice apuntando aguas arriba (-x),
       enfrentando el flujo; base vertical aguas abajo.

    Las orientaciones 1 y 3 son imágenes especulares respecto al eje
    x: con flujo horizontal deben dar la misma fuerza (simetría). Se
    simulan las dos para verificarlo, no se supone.

    Condiciones de flujo comunes (véase docs/modelo.md): aire a 20 °C,
    rho = 1,204 kg/m3, nu = 1,516e-5 m2/s, U = 10 m/s, Re = U*L/nu
    ~ 6,6e4 con L = 0,1 m. Luz de la losa 2D en z: 0,1 m.

    Supuestos y límites:
    - El área frontal proyectada A_ref depende de la orientación:
      punta-arriba y punta-abajo presentan la altura del triángulo
      (h = L*sqrt(3)/2 = 0,0866 m); base-frente y vertice-frente
      presentan el lado (0,1 m). Por eso el Cd NO se compara a ciegas:
      el ranking de «cuál frena más» es por fuerza F en N.
    - El triángulo es un polígono de 3 vértices: el STL es la
      extrusión del polígono (véase malla_snappy.escribir_stl).
"""

import math

import numpy as np

# ---------------------------------------------------------------------------
# Condiciones comunes (unidades SI)
# ---------------------------------------------------------------------------
LADO = 0.1              # lado del triángulo equilátero, en metros
ALTURA = LADO * math.sqrt(3.0) / 2.0  # altura del triángulo, en metros
ENVERGADURA = 0.1       # luz de la losa 2D en z, en metros (0,1 m en
                        # vez de 1 m: snappy refina isotrópicamente y
                        # una luz de 1 m multiplicaba por 10 las
                        # celdas sin aportar nada al flujo 2D; la
                        # fuerza escala con la luz, el Cd no)
U_INF = 10.0            # velocidad de la corriente libre, en m/s
RHO = 1.204             # densidad del aire a 20 °C, en kg/m3
NU = 1.516e-5           # viscosidad cinemática del aire a 20 °C, en m2/s

# Turbulencia de entrada (intensidad 0,5 %, escala 0,007 m = 7 % de L;
# véase docs/modelo.md §3): k = 1,5*(U*Tu)^2, omega = sqrt(k)/(Cmu^1/4*l).
K_INICIAL = 0.00375     # energía cinética turbulenta, en m2/s2
OMEGA_INICIAL = 16.3    # disipación específica, en 1/s
NUT_INICIAL = 0.00023   # viscosidad turbulenta de entrada, en m2/s


def reynolds():
    """Devuelve el número de Reynolds Re = U*L/nu (adimensional).

    Parámetros: ninguno (usa las constantes del módulo).
    Devuelve un flotante. Con los valores elegidos da ~6,6e4.
    """
    return U_INF * LADO / NU


def altura_frontal(clave):
    """Devuelve la altura frontal proyectada (m) de la orientación dada.

    Parámetros: clave (una de ORIENTACIONES). Punta-arriba y
    punta-abajo presentan la altura del triángulo (0,0866 m);
    base-frente y vertice-frente presentan el lado (0,1 m).
    Devuelve un flotante en metros.
    """
    return ALTURA if clave in ("punta-arriba", "punta-abajo") else LADO


def area_referencia(clave):
    """Devuelve el área de referencia A_ref (m2) de la orientación dada.

    Parámetros: clave (una de ORIENTACIONES). A_ref es el área frontal
    proyectada: altura frontal por envergadura (0,1 m). Es el área que
    usa la función forceCoeffs de OpenFOAM para ese caso.
    Devuelve un flotante en m2.
    """
    return altura_frontal(clave) * ENVERGADURA


def fuerza_desde_cd(cd, clave):
    """Devuelve la fuerza de arrastre F (N) para un Cd dado.

    Parámetros: cd (coeficiente de arrastre, adimensional), clave (una
    de ORIENTACIONES, para su A_ref). F = Cd * 0,5 * rho * U^2 * A_ref,
    con rho = 1,204 kg/m3 y U = 10 m/s. Es la fuerza sobre la losa
    simulada (envergadura 0,1 m); por metro de envergadura es F/0,1.
    Devuelve un flotante en N.
    """
    return cd * 0.5 * RHO * U_INF ** 2 * area_referencia(clave)


def vertices_base():
    """Devuelve los 3 vértices del triángulo en punta-arriba (m).

    Parámetros: ninguno. El centroide queda en el origen: vértice
    superior en (0, +2h/3) y base en y = -h/3, x = +/-L/2.
    Devuelve un array (3, 2) en metros, en sentido horario.
    """
    h = ALTURA
    return np.array([[0.0, 2.0 * h / 3.0],
                     [LADO / 2.0, -h / 3.0],
                     [-LADO / 2.0, -h / 3.0]])


def girar_puntos(puntos, grados, centro=(0.0, 0.0)):
    """Gira puntos (n, 2) un ángulo en grados alrededor de centro.

    Parámetros: puntos (array (n, 2) en metros), grados (ángulo
    positivo = antihorario, en grados), centro ((x, y) en metros).
    Devuelve un array (n, 2) en metros con los puntos girados.
    """
    ang = math.radians(grados)
    cos_a, sin_a = math.cos(ang), math.sin(ang)
    rot = np.array([[cos_a, -sin_a], [sin_a, cos_a]])
    centro = np.asarray(centro, dtype=float)
    return np.asarray(puntos, dtype=float) @ rot.T + centro - centro @ rot.T


def poligono_cerrado(puntos):
    """Devuelve el polígono cerrado sin duplicar el primer vértice.

    Parámetros: puntos (array (n, 2) en metros). Devuelve el mismo
    array como (n, 2) en metros (el STL lo cierra solo). Lanza
    ValueError si hay menos de 3 vértices.
    """
    pol = np.asarray(puntos, dtype=float)
    if len(pol) < 3:
        raise ValueError("se necesitan al menos 3 vértices")
    if np.allclose(pol[0], pol[-1]):
        pol = pol[:-1]
    return pol


def punto_en_poligono(px, py, poligono):
    """Decide si puntos (px, py) caen dentro del polígono (ray casting).

    Parámetros: px, py (arrays de coordenadas en metros), poligono
    (array (m, 2) en metros). Devuelve un array booleano con la misma
    forma que px. Los puntos exactamente sobre el borde se consideran
    dentro. Caso límite: polígono con menos de 3 vértices da todo False.
    """
    px = np.asarray(px, dtype=float)
    py = np.asarray(py, dtype=float)
    dentro = np.zeros(px.shape, dtype=bool)
    if len(poligono) < 3:
        return dentro
    x, y = poligono[:, 0], poligono[:, 1]
    n = len(poligono)
    for i in range(n):
        x1, y1 = x[i], y[i]
        x2, y2 = x[(i + 1) % n], y[(i + 1) % n]
        cruza = ((y1 > py) != (y2 > py)) & (
            px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-300) + x1)
        dentro ^= cruza
    return dentro


# ---------------------------------------------------------------------------
# Catálogo de orientaciones (clave -> descripción y giro desde punta-arriba)
# ---------------------------------------------------------------------------
# Punta-arriba es la referencia (0°). Base-frente es punta-arriba
# girada -90° (el vértice superior pasa a apuntar aguas abajo, +x);
# punta-abajo es 180°; vertice-frente es +90° (el vértice superior
# pasa a apuntar aguas arriba, -x). El giro es alrededor del centroide
# (origen), así que el centroide no se mueve.
ORIENTACIONES = {
    "punta-arriba": {
        "numero": 1,
        "nombre": "Punta arriba",
        "titulo": "Vértice arriba, base abajo",
        "giro": 0.0,
    },
    "base-frente": {
        "numero": 2,
        "nombre": "Base plana de frente",
        "titulo": "Base plana enfrentando el flujo",
        "giro": -90.0,
    },
    "punta-abajo": {
        "numero": 3,
        "nombre": "Punta abajo",
        "titulo": "Vértice abajo, base arriba",
        "giro": 180.0,
    },
    "vertice-frente": {
        "numero": 4,
        "nombre": "Vértice de frente",
        "titulo": "Vértice apuntando aguas arriba",
        "giro": 90.0,
    },
}


def triangulo_orientado(clave):
    """Devuelve el polígono (3, 2) del triángulo en la orientación dada.

    Parámetros: clave (una de ORIENTACIONES). Devuelve un array (3, 2)
    en metros con el centroide en el origen. Lanza KeyError si la
    clave no existe.
    """
    info = ORIENTACIONES[clave]
    return poligono_cerrado(girar_puntos(vertices_base(), info["giro"]))


def direcciones_fuerza():
    """Devuelve (lift_dir, drag_dir) unitarios en el marco global.

    Parámetros: ninguno. La sustentación es perpendicular a la
    corriente libre (0, 1, 0) y la resistencia va con la corriente
    (1, 0, 0). El flujo es horizontal, sin ángulo de ataque.
    Devuelve dos tuplas de 3 flotantes.
    """
    return (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)
