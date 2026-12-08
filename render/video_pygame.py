"""Renderiza el vídeo vertical v1.1.0 del triángulo de arrastre (45,0 s).

    Vídeo 1080x1920, 30 fps, 45,0 s exactos, H.264 + AAC (música CC0
    propia en assets/heroic-age.mp3), renderizado con pygame + ffmpeg a
    partir de los campos y fuerzas ya medidos en resultados/. No vuelve a
    correr OpenFOAM.

    Esqueleto maestro (guía de marca §2.3):
    - Capas fijas (0–42 s): logo v2 en cabecera junto a REOX LAB y
      pastilla «Simulado con OpenFOAM» bajo la cabecera (y ≈ 130–200),
      con zonas seguras libres.
    1. 0–3 s   Gancho: 4 campos animados desde el fotograma 0 y pregunta
       en grande en una línea («¿Cuál frena más el aire?»). Sin portada.
    2. 3–10 s  Referencia: mismo triángulo, U = 10 m/s, 4 orientaciones;
       se señala la estela detrás del triángulo y la orientación que
       se va a variar.
    3. 10–20 s Cambio: rotación por las 4 orientaciones con el mismo
       encuadre y la misma escala de color (0–15 m/s) más perfil de
       rapidez en x = 0,3 m para ver cómo cambia la estela.
    4. 20–24 s Núcleo técnico: sobre la simulación y la malla snappyHexMesh
       visible, fragmento fijo de 6 líneas reales de los diccionarios
       OpenFOAM y malla fina de 147.696 celdas en base-frente.
    5. 24–36 s Contraste: las 4 orientaciones con la misma escala de color;
       se señala dónde divergen (estela más ancha 0,120 m y Cd más alto
       1,932 en base plana de frente).
    6. 36–42 s Veredicto: números medidos (tabla por orientación),
       base plana de frente frena más (F = 1,16 N, +83 % vs vértice de
       frente 0,64 N) y aviso sobre A_ref distinto por orientación.
    7. 42–45 s Tarjeta final (3 s, diseño único): fondo vino #80001E,
       logo v2, «¡Suscríbete!» en dorado, «Ciencia y tecnología sin humo»
       en blanco y @reoxlab en dorado.

    Uso: /home/rixuko/venvs/reoxlab-render/bin/python render/video_pygame.py
"""

import argparse
import json
import os
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "openfoam"))
from triangulo import ORIENTACIONES, triangulo_orientado  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
FONT_SANS = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
FONT_MONO = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")
MUSICA = RAIZ / "assets/heroic-age.mp3"
LOGO = RAIZ / "assets/logo-v2.png"
SALIDA_DEFECTO = RAIZ / "out/triangulo-arrastre-9x16-v110.mp4"

ANCHO, ALTO, FPS = 1080, 1920, 30
DURACION = 45  # segundos exactos

# Paleta de marca Reox Lab
CARBON = "#131315"
PANEL_BG = "#202025"
BORDE_SUAVE = "#3A3943"
VINO = "#80001E"
DORADO = "#CCA757"
CLARO = "#F7F2EA"
GRIS_SUAVE = "#BCB7BD"
BLANCO = "#FFFFFF"
NEGRO = (0, 0, 0)

# Rampa de rapidez 0–15 m/s: azul -> verde -> amarillo -> naranja -> rojo.
RAMPAS = np.array([[28, 70, 170], [18, 150, 90], [245, 205, 60],
                   [235, 115, 30], [195, 40, 35]])
V_MAX = 15.0  # m/s, tope de la escala de color

# Geometría de paneles apilados dentro de las zonas seguras (y = 300..1671).
X_PANEL, W_PANEL, H_PANEL = 32, 1016, 305
H_ETIQUETA = 34
PASO_PANEL = H_ETIQUETA + H_PANEL + 5  # 344 px por panel
Y_INICIO_PANELES = 300
X_MIN, X_MAX = -0.6, 1.4  # rejilla de muestreo, en metros
Y_MIN, Y_MAX = -0.3, 0.3

# Nombres en español para la pantalla.
NOMBRES = {
    "punta-arriba": "Punta arriba",
    "base-frente": "Base plana de frente",
    "punta-abajo": "Punta abajo",
    "vertice-frente": "Vértice de frente",
}
NOMBRES_CORTOS = {
    "punta-arriba": "Punta arriba",
    "base-frente": "Base frente",
    "punta-abajo": "Punta abajo",
    "vertice-frente": "Vértice frente",
}

# Columnas de la tabla de veredicto (x en px), verificadas en DejaVuSans-Bold
# (36 pt para nombre y 34 pt para valores, sin solapamiento).
COLUMNAS_TABLA = {"nombre": 132, "a_ref": 584, "cd": 772, "f": 912}
CLAVES = ["punta-arriba", "base-frente", "punta-abajo", "vertice-frente"]

# Fronteras temporales del esqueleto maestro (en segundos, suma = 45 s).
T_GANCHO = 3.0
T_REFERENCIA = 10.0
T_CAMBIO = 20.0
T_NUCLEO = 24.0
T_CONTRASTE = 36.0
T_VEREDICTO = 42.0
SEGMENTOS = (3, 7, 10, 4, 12, 6, 3)


def _cargar_fuente(fuentes, puntos, estilo="bold"):
    """Devuelve una Font de pygame en caché para tamaño y estilo dados.

    Parámetros: fuentes (dict caché), puntos (tamaño en px), estilo
    ('bold', 'regular' o 'mono').
    """
    clave = (estilo, puntos)
    if clave not in fuentes:
        rutas = {"bold": FONT_BOLD, "regular": FONT_SANS, "mono": FONT_MONO}
        ruta = rutas.get(estilo, FONT_BOLD)
        fuentes[clave] = pygame.font.Font(str(ruta), puntos)
    return fuentes[clave]


def texto(lienzo, fuentes, mensaje, x, y, puntos, color=CLARO,
          centro=False, derecha=False, estilo="bold"):
    """Dibuja mensaje en (x, y) en píxeles sobre el lienzo.

    Parámetros: lienzo, fuentes (caché de fuentes), mensaje, x, y,
    puntos (tamaño), color; centro centra horizontalmente en x, derecha
    alinea el borde derecho en x; estilo elige 'bold', 'regular' o 'mono'.
    Devuelve el ancho del texto dibujado en píxeles.
    """
    fuente = _cargar_fuente(fuentes, puntos, estilo=estilo)
    rotulo = fuente.render(str(mensaje), True, color)
    if centro:
        x -= rotulo.get_width() // 2
    elif derecha:
        x -= rotulo.get_width()
    lienzo.blit(rotulo, (round(x), round(y)))
    return rotulo.get_width()


def ancho_texto(fuentes, mensaje, puntos, estilo="bold"):
    """Mide el ancho en píxeles de mensaje con la fuente dada sin dibujarlo."""
    return _cargar_fuente(fuentes, puntos, estilo=estilo).size(str(mensaje))[0]


def coma_decimal(valor, decimales=2):
    """Formatea un número con coma decimal española y decimales indicados."""
    return ("%.*f" % (decimales, valor)).replace(".", ",")


def color_rapidez(rapidez):
    """Devuelve el color RGB de la rapidez (m/s) por la rampa 0–15 m/s.

    Parámetros: rapidez (array en m/s). Devuelve array uint8 (..., 3)
    interpolando linealmente entre las 5 anclas.
    """
    niveles = np.clip(rapidez / V_MAX * 4, 0, 4)
    inferior = np.minimum(niveles.astype(np.intp), 3)
    fraccion = (niveles - inferior)[..., None]
    return (RAMPAS[inferior]
            + fraccion * (RAMPAS[inferior + 1] - RAMPAS[inferior])
            ).astype(np.uint8)


def a_pixeles(x_m, y_m, x_panel=X_PANEL, w_panel=W_PANEL, h_panel=H_PANEL):
    """Convierte coordenadas físicas (m) a píxeles relativos al panel.

    Parámetros: x_m en [-0,6, 1,4] m, y_m en [-0,3, 0,3] m, geometría del
    panel. Devuelve (px, py) con origen arriba a la izquierda del panel.
    """
    px = x_panel + (x_m - X_MIN) / (X_MAX - X_MIN) * w_panel
    py = (Y_MAX - y_m) / (Y_MAX - Y_MIN) * h_panel
    return px, py


def superficie_campo(xs, ys, U, ancho=W_PANEL, alto=H_PANEL):
    """Genera la Surface escalada del campo de rapidez |U| en m/s.

    Parámetros: xs, ys (nodos en m), U (ny, nx, 2) en m/s, dimensiones
    de salida ancho x alto. Devuelve Surface RGB.
    """
    rapidez = np.linalg.norm(U, axis=2)
    pixeles = pygame.surfarray.make_surface(
        color_rapidez(rapidez[::-1, :]).swapaxes(0, 1))
    return pygame.transform.smoothscale(pixeles, (ancho, alto))


def polilinea_pixeles(linea):
    """Convierte una línea de corriente (m) a píxeles del panel estándar."""
    return [a_pixeles(float(x), float(y)) for x, y in linea]


def longitudes_acumuladas(linea):
    """Devuelve las longitudes acumuladas en píxeles de una polilínea."""
    puntos = np.array(linea, dtype=float)
    pasos = np.linalg.norm(np.diff(puntos, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(pasos)])


def punto_en_linea(linea, acumulado, distancia):
    """Interpola (px, py) sobre una polilínea a la distancia dada (px)."""
    total = acumulado[-1]
    d = distancia % total if total > 0 else 0.0
    i = int(np.clip(np.searchsorted(acumulado, d) - 1, 0, len(linea) - 2))
    tramo = acumulado[i + 1] - acumulado[i]
    f = 0.0 if tramo == 0 else (d - acumulado[i]) / tramo
    x = linea[i][0] + f * (linea[i + 1][0] - linea[i][0])
    y = linea[i][1] + f * (linea[i + 1][1] - linea[i][1])
    return x, y


def intervalo_estela(xs, ys, U, x_corte=0.3):
    """Devuelve (y_min, y_max) en metros de la franja lenta (|U| < 5 m/s).

    Parámetros: xs, ys (m), U (ny, nx, 2) en m/s, x_corte (m). Devuelve
    (None, None) si no hay déficit por debajo de la mitad de U_inf.
    """
    j = int(np.argmin(np.abs(xs - x_corte)))
    rapidez = np.linalg.norm(U, axis=2)[:, j]
    dentro = ys[rapidez < 0.5 * 10.0]
    if len(dentro) == 0:
        return None, None
    return float(dentro.min()), float(dentro.max())


def ancho_estela(xs, ys, U, x_corte=0.3):
    """Devuelve el ancho de la estela (m) en el corte x_corte dado.

    La estela se define como la franja donde la rapidez cae por debajo de
    la mitad de la corriente libre (5 m/s). Devuelve 0,0 si no hay déficit.
    """
    ymin, ymax = intervalo_estela(xs, ys, U, x_corte=x_corte)
    if ymin is None:
        return 0.0
    return float(ymax - ymin)


@lru_cache(maxsize=4)
def cargar_logo_v2(tamano):
    """Carga assets/logo-v2.png, recorta el emblema R y limpia su fondo a alfa.

    Parámetros: tamano (lado cuadrado de salida en px). Devuelve una
    Surface RGBA lista para pegar sobre fondos oscuros o vino.
    """
    crudo = pygame.image.load(str(LOGO))
    arr = pygame.surfarray.array3d(crudo).swapaxes(0, 1)  # (alto, ancho, 3)
    recorte = arr[260:1340, 275:1355]
    sup_recorte = pygame.surfarray.make_surface(recorte.swapaxes(0, 1))
    escalada = pygame.transform.smoothscale(sup_recorte, (tamano, tamano))
    pix = pygame.surfarray.array3d(escalada).swapaxes(0, 1).astype(np.float32)
    # El fondo del logotipo es vino oscuro; extraemos el canal dorado por verde.
    alfa = np.clip((pix[:, :, 1] - 24.0) / 52.0, 0.0, 1.0)
    fondo = np.array([34.0, 12.0, 24.0], dtype=np.float32)
    fg = np.where(
        alfa[:, :, None] > 0.02,
        np.clip((pix - fondo * (1.0 - alfa[:, :, None]))
                / np.maximum(alfa[:, :, None], 0.02), 0.0, 255.0),
        0.0,
    ).astype(np.uint8)
    superficie = pygame.Surface((tamano, tamano), pygame.SRCALPHA)
    pygame.surfarray.pixels3d(superficie)[:] = fg.swapaxes(0, 1)
    pygame.surfarray.pixels_alpha(superficie)[:] = (
        alfa * 255.0).astype(np.uint8).swapaxes(0, 1)
    return superficie


def crear_cabecera_fija(fuentes):
    """Construye la capa fija superior con logo v2, REOX LAB y pastilla OpenFOAM.

    Se muestra en los fotogramas 0–42 s dentro de la zona segura superior:
    emblema gráfico logo v2 (y = 44..112), texto «REOX LAB» y pastilla
    «Simulado con OpenFOAM» bajo la cabecera (y = 128..178).
    """
    capa = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    pygame.draw.rect(capa, (36, 8, 18, 255), (44, 44, 68, 68), border_radius=16)
    pygame.draw.rect(capa, DORADO, (44, 44, 68, 68), width=2, border_radius=16)
    capa.blit(cargar_logo_v2(54), (51, 51))
    texto(capa, fuentes, "REOX LAB", 130, 56, 34, DORADO, estilo="bold")
    texto(capa, fuentes, "/  TRIÁNGULO DE ARRASTRE", 336, 62, 23,
          GRIS_SUAVE, estilo="mono")
    # Pastilla bajo cabecera (y = 128..178, dentro de y ≈ 130–200).
    pygame.draw.rect(capa, (32, 27, 34, 245), (44, 128, 390, 50),
                     border_radius=25)
    pygame.draw.rect(capa, DORADO, (44, 128, 390, 50), width=2,
                     border_radius=25)
    texto(capa, fuentes, "Simulado con OpenFOAM", 239, 139, 22, CLARO,
          centro=True, estilo="regular")
    return capa


def barra_color(lienzo, fuentes, y):
    """Dibuja la barra horizontal de rapidez (0–15 m/s) en la posición y."""
    texto(lienzo, fuentes, "Rapidez (m/s)", 32, y + 6, 26, CLARO)
    x0, ancho = 280, 700
    for px in range(ancho):
        color = tuple(int(v) for v in color_rapidez(
            np.array([px / (ancho - 1) * V_MAX]))[0])
        pygame.draw.line(lienzo, color, (x0 + px, y + 10), (x0 + px, y + 32))
    pygame.draw.rect(lienzo, BORDE_SUAVE, (x0, y + 10, ancho, 22), 1)
    for valor in (0, 5, 10, 15):
        px = x0 + round(valor / V_MAX * (ancho - 1))
        pygame.draw.line(lienzo, CLARO, (px, y + 34), (px, y + 43), 2)
        texto(lienzo, fuentes, str(valor), px, y + 45, 22, CLARO, centro=True)


def _dibujar_lineas_animadas(lienzo, lineas_con_long, y_campo, fase,
                             x_panel=X_PANEL, w_panel=W_PANEL, h_panel=H_PANEL):
    """Dibuja las líneas de corriente y puntos viajeros animados sobre el panel.

    Parámetros: lienzo, lineas_con_long (lista de (polilínea, acumulado)),
    y_campo (y superior del campo en px), fase (segundos), geometría del panel.
    """
    escala_x = w_panel / W_PANEL
    escala_y = h_panel / H_PANEL
    for linea, acumulado in lineas_con_long:
        desplazada = [
            (x_panel + (px - X_PANEL) * escala_x, y_campo + py * escala_y)
            for px, py in linea
        ]
        pygame.draw.lines(lienzo, (235, 240, 235), False, desplazada, 1)
        total = acumulado[-1]
        if total > 40:
            for k in range(int(total // 90)):
                px, py = punto_en_linea(linea, acumulado, fase * 60 + k * 90)
                sx = x_panel + (px - X_PANEL) * escala_x
                sy = y_campo + py * escala_y
                pygame.draw.circle(lienzo, (255, 255, 255),
                                   (round(sx), round(sy)), 3)


def dibujar_panel_campo(lienzo, fuentes, superficie, lineas_con_long, poligono,
                        etiqueta_izq, etiqueta_der, y_panel, fase,
                        color_izq=DORADO, color_der=CLARO,
                        color_borde=CLARO, grosor_borde=2,
                        h_panel=H_PANEL):
    """Dibuja un panel completo de campo CFD con triángulo, líneas y cabecera."""
    texto(lienzo, fuentes, etiqueta_izq, X_PANEL, y_panel, 28, color_izq)
    if etiqueta_der:
        texto(lienzo, fuentes, etiqueta_der, X_PANEL + W_PANEL, y_panel, 28,
              color_der, derecha=True)
    y_campo = y_panel + H_ETIQUETA
    if superficie.get_height() != h_panel:
        sup = pygame.transform.smoothscale(superficie, (W_PANEL, h_panel))
    else:
        sup = superficie
    lienzo.blit(sup, (X_PANEL, y_campo))
    silueta = [a_pixeles(float(x), float(y), X_PANEL, W_PANEL, h_panel)
               for x, y in poligono]
    silueta = [(px, y_campo + py) for px, py in silueta]
    pygame.draw.polygon(lienzo, NEGRO, silueta)
    pygame.draw.polygon(lienzo, DORADO, silueta, 2)
    _dibujar_lineas_animadas(lienzo, lineas_con_long, y_campo, fase,
                             X_PANEL, W_PANEL, h_panel)
    pygame.draw.rect(lienzo, color_borde, (X_PANEL, y_campo, W_PANEL, h_panel),
                     grosor_borde)
    return y_campo


def _recta_punteada(lienzo, color, p0, p1, trazo=12, hueco=8, grosor=2):
    """Dibuja un segmento punteado entre p0 y p1 para anotaciones físicas."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = float(np.hypot(dx, dy))
    if dist < 1:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        fin = min(dist, pos + trazo)
        pygame.draw.line(lienzo, color,
                         (round(x0 + ux * pos), round(y0 + uy * pos)),
                         (round(x0 + ux * fin), round(y0 + uy * fin)), grosor)
        pos += trazo + hueco


def _flecha_flujo(lienzo, color, x0, x1, y, grosor=3):
    """Dibuja una flecha horizontal de dirección del flujo de x0 a x1."""
    pygame.draw.line(lienzo, color, (x0, y), (x1, y), grosor)
    pygame.draw.polygon(lienzo, color, [
        (x1, y), (x1 - 12, y - 7), (x1 - 12, y + 7)])


def escena_gancho(lienzo, fuentes, datos, t):
    """Escena 1 (0–3 s): simulación activa desde t=0 y pregunta en 1 línea."""
    texto(lienzo, fuentes, "¿Cuál frena más el aire?", ANCHO // 2, 206, 58,
          CLARO, centro=True)
    for numero, clave in enumerate(CLAVES, start=1):
        sup, lineas = datos["superficies"][clave]
        dibujar_panel_campo(
            lienzo, fuentes, sup, lineas, datos["poligonos"][clave],
            "%d · %s" % (numero, NOMBRES[clave]), "",
            Y_INICIO_PANELES + (numero - 1) * PASO_PANEL, t)
    barra_color(lienzo, fuentes, 1686)


def escena_referencia(lienzo, fuentes, datos, t):
    """Escena 2 (3–10 s): mismo triángulo, U = 10 m/s y foco en la estela."""
    texto(lienzo, fuentes, "Mismo triángulo · U = 10 m/s", 44, 198, 44, CLARO)
    texto(lienzo, fuentes, "Solo cambia la orientación · foco en la estela",
          44, 252, 26, DORADO)
    for numero, clave in enumerate(CLAVES, start=1):
        sup, lineas = datos["superficies"][clave]
        y_campo = dibujar_panel_campo(
            lienzo, fuentes, sup, lineas, datos["poligonos"][clave],
            "%d · %s" % (numero, NOMBRES[clave]), "",
            Y_INICIO_PANELES + (numero - 1) * PASO_PANEL, t)
        # Flecha de flujo entrante a la izquierda de cada triángulo.
        x_in0, y_mid = a_pixeles(-0.54, 0.0)
        x_in1, _ = a_pixeles(-0.22, 0.0)
        _flecha_flujo(lienzo, CLARO, round(x_in0), round(x_in1),
                      round(y_campo + y_mid), grosor=3)
        # Recuadro punteado señalando la región de interés: la estela.
        wx0, wy0 = a_pixeles(0.08, 0.21)
        wx1, wy1 = a_pixeles(1.25, -0.21)
        p_a = (wx0, y_campo + wy0)
        p_b = (wx1, y_campo + wy0)
        p_c = (wx1, y_campo + wy1)
        p_d = (wx0, y_campo + wy1)
        for a, b in ((p_a, p_b), (p_b, p_c), (p_c, p_d), (p_d, p_a)):
            _recta_punteada(lienzo, DORADO, a, b, trazo=10, hueco=7, grosor=2)
        if numero == 1:
            pygame.draw.rect(lienzo, (19, 19, 21),
                             (round(wx0 + 12), round(y_campo + wy0 + 8),
                              248, 30), border_radius=8)
            texto(lienzo, fuentes, "Estela (región clave)",
                  wx0 + 22, y_campo + wy0 + 11, 20, DORADO)
    barra_color(lienzo, fuentes, 1686)


def _dibujar_perfil_estela(lienzo, fuentes, xs, ys, U, ancho_medido,
                           y_tarjeta=806, h_tarjeta=620):
    """Dibuja el perfil de rapidez |U|(y) medido en x = 0,3 m y su ancho de estela."""
    pygame.draw.rect(lienzo, PANEL_BG, (32, y_tarjeta, W_PANEL, h_tarjeta),
                     border_radius=22)
    pygame.draw.rect(lienzo, BORDE_SUAVE, (32, y_tarjeta, W_PANEL, h_tarjeta),
                     width=2, border_radius=22)
    texto(lienzo, fuentes, "Perfil en la estela (x = 0,3 m)", 64,
          y_tarjeta + 24, 30, CLARO)
    texto(lienzo, fuentes, "Ancho: %s m" % coma_decimal(ancho_medido, 3),
          1016, y_tarjeta + 22, 34, DORADO, derecha=True)

    gx0, gy0, gx1, gy1 = 132, y_tarjeta + 98, 984, y_tarjeta + h_tarjeta - 78
    gw, gh = gx1 - gx0, gy1 - gy0
    # Rejilla horizontal de rapidez (0, 5, 10, 15 m/s).
    for v in (0, 5, 10, 15):
        py = gy1 - v / V_MAX * gh
        color = DORADO if v == 5 else "#34333D"
        if v == 5:
            _recta_punteada(lienzo, color, (gx0, py), (gx1, py), trazo=10,
                            hueco=8, grosor=2)
        else:
            pygame.draw.line(lienzo, color, (gx0, round(py)), (gx1, round(py)),
                             1)
        texto(lienzo, fuentes, "%d" % v, gx0 - 16, py - 12, 22,
              DORADO if v == 5 else GRIS_SUAVE, derecha=True)
    texto(lienzo, fuentes, "m/s", gx0 - 16, gy0 - 32, 20, GRIS_SUAVE,
          derecha=True)

    j = int(np.argmin(np.abs(xs - 0.3)))
    rapidez = np.linalg.norm(U, axis=2)[:, j]
    ymin, ymax = intervalo_estela(xs, ys, U, x_corte=0.3)
    if ymin is not None:
        bx0 = gx0 + (ymin - Y_MIN) / (Y_MAX - Y_MIN) * gw
        bx1 = gx0 + (ymax - Y_MIN) / (Y_MAX - Y_MIN) * gw
        sombra = pygame.Surface((max(2, round(bx1 - bx0)), gh), pygame.SRCALPHA)
        sombra.fill((128, 0, 30, 115))
        lienzo.blit(sombra, (round(bx0), gy0))
        pygame.draw.line(lienzo, DORADO, (round(bx0), gy0), (round(bx0), gy1), 2)
        pygame.draw.line(lienzo, DORADO, (round(bx1), gy0), (round(bx1), gy1), 2)
        py_umbral = gy1 - 5.0 / V_MAX * gh
        pygame.draw.line(lienzo, DORADO, (round(bx0), round(py_umbral + 30)),
                         (round(bx1), round(py_umbral + 30)), 3)

    puntos = []
    for k, y_m in enumerate(ys):
        px = gx0 + (float(y_m) - Y_MIN) / (Y_MAX - Y_MIN) * gw
        py = gy1 - float(np.clip(rapidez[k], 0.0, V_MAX)) / V_MAX * gh
        puntos.append((round(px), round(py)))
    pygame.draw.lines(lienzo, CLARO, False, puntos, 4)

    for y_m in (-0.3, -0.15, 0.0, 0.15, 0.3):
        px = gx0 + (y_m - Y_MIN) / (Y_MAX - Y_MIN) * gw
        texto(lienzo, fuentes, "%s m" % coma_decimal(y_m, 2), px, gy1 + 14, 21,
              GRIS_SUAVE, centro=True)
    texto(lienzo, fuentes, "Umbral de estela: |U| < 5 m/s", 64,
          y_tarjeta + h_tarjeta - 38, 22, DORADO, estilo="regular")


def _tira_orientaciones(lienzo, fuentes, datos, indice_activo, y_tira=1456):
    """Dibuja 4 tarjetas miniatura con la geometría real y resalta la activa."""
    ancho_card = 242
    paso = 258
    for idx, clave in enumerate(CLAVES):
        x0 = 32 + idx * paso
        activa = idx == indice_activo
        fondo = (52, 16, 28) if activa else PANEL_BG
        borde = DORADO if activa else BORDE_SUAVE
        pygame.draw.rect(lienzo, fondo, (x0, y_tira, ancho_card, 240),
                         border_radius=18)
        pygame.draw.rect(lienzo, borde, (x0, y_tira, ancho_card, 240),
                         width=3 if activa else 2, border_radius=18)
        pol = datos["poligonos"][clave]
        cx, cy = x0 + ancho_card // 2, y_tira + 96
        escala = 1150.0  # px por metro para que L = 0,1 m mida 115 px
        pts = [(cx + float(px) * escala, cy - float(py) * escala)
               for px, py in pol]
        pygame.draw.polygon(lienzo, DORADO if activa else CLARO, pts)
        pygame.draw.polygon(lienzo, NEGRO, pts, 2)
        texto(lienzo, fuentes, "%d · %s" % (idx + 1, NOMBRES_CORTOS[clave]),
              cx, y_tira + 190, 22, DORADO if activa else CLARO, centro=True)


def escena_cambio(lienzo, fuentes, datos, t):
    """Escena 3 (10–20 s): cambia de orientación con mismo encuadre y escala."""
    indice = min(3, max(0, int((t - T_REFERENCIA) / 2.5)))
    clave = CLAVES[indice]
    texto(lienzo, fuentes, "Cambia la orientación", 44, 198, 44, CLARO)
    texto(lienzo, fuentes, "%d / 4 · %s" % (indice + 1, NOMBRES[clave]),
          44, 252, 28, DORADO)

    sup, lineas = datos["superficies"][clave]
    h_campo = 380
    y_campo = dibujar_panel_campo(
        lienzo, fuentes, sup, lineas, datos["poligonos"][clave],
        "Mismo encuadre · escala 0–15 m/s", "", 306, t,
        color_izq=GRIS_SUAVE, h_panel=h_campo)
    # Línea punteada en el corte de muestreo x = 0,3 m (3 L).
    xc, _ = a_pixeles(0.3, 0.0, X_PANEL, W_PANEL, h_campo)
    _recta_punteada(lienzo, DORADO, (xc, y_campo + 6),
                    (xc, y_campo + h_campo - 6), trazo=10, hueco=7, grosor=2)
    pygame.draw.rect(lienzo, (19, 19, 21),
                     (round(xc + 8), round(y_campo + 8), 124, 32),
                     border_radius=8)
    texto(lienzo, fuentes, "x = 0,3 m", xc + 16, y_campo + 11, 21, DORADO)

    barra_color(lienzo, fuentes, 732)
    _dibujar_perfil_estela(lienzo, fuentes, datos["xs"], datos["ys"],
                           datos["campos_u"][clave], datos["anchos"][clave])
    _tira_orientaciones(lienzo, fuentes, datos, indice)


def _dibujar_malla_snappy(lienzo, fuentes, datos, t):
    """Dibuja el campo de base-frente con la malla snappyHexMesh superpuesta."""
    clave = "base-frente"
    sup, lineas = datos["superficies"][clave]
    h_campo = 420
    y_campo = dibujar_panel_campo(
        lienzo, fuentes, sup, lineas, datos["poligonos"][clave],
        "Malla snappyHexMesh · base plana de frente",
        "147.696 celdas", 304, t,
        color_izq=CLARO, color_der=DORADO, h_panel=h_campo)

    # Superposición de la malla: fondo 0,05 m, caja de estela nivel 3 y
    # anillos de refinamiento superficial (nivel 4-5 + 8 capas).
    malla = pygame.Surface((W_PANEL, h_campo), pygame.SRCALPHA)
    x_malla = np.arange(-0.6, 1.401, 0.05)
    y_malla = np.arange(-0.3, 0.301, 0.05)
    for xm in x_malla:
        px = (xm - X_MIN) / (X_MAX - X_MIN) * W_PANEL
        pygame.draw.line(malla, (255, 255, 255, 55), (round(px), 0),
                         (round(px), h_campo), 1)
    for ym in y_malla:
        py = (Y_MAX - ym) / (Y_MAX - Y_MIN) * h_campo
        pygame.draw.line(malla, (255, 255, 255, 55), (0, round(py)),
                         (W_PANEL, round(py)), 1)

    # Caja de estela x [0, 1,2], y [-0,25, 0,25] nivel 3 (subdivisión 0,0125 m).
    bx0, by0 = a_pixeles(0.0, 0.25, 0, W_PANEL, h_campo)
    bx1, by1 = a_pixeles(1.2, -0.25, 0, W_PANEL, h_campo)
    for xm in np.arange(0.0, 1.201, 0.0125):
        px = (xm - X_MIN) / (X_MAX - X_MIN) * W_PANEL
        pygame.draw.line(malla, (255, 240, 180, 40), (round(px), round(by0)),
                         (round(px), round(by1)), 1)
    for ym in np.arange(-0.25, 0.251, 0.0125):
        py = (Y_MAX - ym) / (Y_MAX - Y_MIN) * h_campo
        pygame.draw.line(malla, (255, 240, 180, 40), (round(bx0), round(py)),
                         (round(bx1), round(py)), 1)
    pygame.draw.rect(malla, (204, 167, 87, 175),
                     (round(bx0), round(by0), round(bx1 - bx0),
                      round(by1 - by0)), 2)

    # Refinamiento de superficie nivel 4-5 + 8 capas alrededor del triángulo.
    pol = datos["poligonos"][clave]
    for escala in (1.06, 1.13, 1.22, 1.34, 1.50):
        pts = [a_pixeles(float(x * escala), float(y * escala), 0, W_PANEL,
                         h_campo) for x, y in pol]
        pygame.draw.polygon(malla, (255, 255, 255, 145), pts, 1)

    lienzo.blit(malla, (X_PANEL, y_campo))
    etiqueta_malla = "Caja estela nivel 3 · superficie 4-5 + 8 capas"
    w_etq = ancho_texto(fuentes, etiqueta_malla, 20)
    pygame.draw.rect(lienzo, (19, 19, 21),
                     (X_PANEL + 10, y_campo + h_campo - 38, w_etq + 20, 30),
                     border_radius=8)
    texto(lienzo, fuentes, etiqueta_malla,
          X_PANEL + 20, y_campo + h_campo - 35, 20, CLARO)
    return y_campo + h_campo


def escena_nucleo(lienzo, fuentes, datos, t):
    """Escena 4 (20–24 s): malla real y fragmento fijo de 6 líneas OpenFOAM."""
    texto(lienzo, fuentes, "Núcleo CFD · malla y solver", 44, 198, 44, CLARO)
    texto(lienzo, fuentes, "Caso base-frente · parámetros reales OpenFOAM 13",
          44, 252, 26, DORADO)

    y_fin_malla = _dibujar_malla_snappy(lienzo, fuentes, datos, t)

    # Fondo animado debajo para mantener la simulación a cuadro completo.
    sup_v, lin_v = datos["superficies"]["vertice-frente"]
    dibujar_panel_campo(
        lienzo, fuentes, sup_v, lin_v, datos["poligonos"]["vertice-frente"],
        "Contraste visual: 4 · Vértice de frente", "", 1350, t,
        color_izq=GRIS_SUAVE, h_panel=270)

    # Tarjeta fija translúcida con 6 líneas reales de los diccionarios OpenFOAM.
    cx0, cy0, cw, ch = 44, y_fin_malla + 28, 992, 505
    tarjeta = pygame.Surface((cw, ch), pygame.SRCALPHA)
    pygame.draw.rect(tarjeta, (22, 22, 26, 240), (0, 0, cw, ch),
                     border_radius=24)
    pygame.draw.rect(tarjeta, (56, 36, 43, 245), (0, 0, cw, 64),
                     border_top_left_radius=24, border_top_right_radius=24)
    pygame.draw.rect(tarjeta, (204, 167, 87, 235), (0, 0, cw, ch), width=3,
                     border_radius=24)
    lienzo.blit(tarjeta, (cx0, cy0))

    texto(lienzo, fuentes, "controlDict · momentumTransport · snappyHexMeshDict",
          cx0 + 28, cy0 + 20, 21, DORADO, estilo="mono")

    # 6 líneas clave reales tomadas de openfoam/generar_casos.py y malla_snappy.py.
    lineas_codigo = [
        [("solver          ", "#F7F2EA"), ("incompressibleFluid;", "#66D9EF")],
        [("model           ", "#F7F2EA"), ("kOmegaSST;", "#66D9EF")],
        [("internalField   ", "#F7F2EA"), ("uniform (10.000000 0 0);", "#A6E22E")],
        [("walls           ", "#F7F2EA"), ("{ level (4 5); nSurfaceLayers 8; }", "#CCA757")],
        [("cajaEstela      ", "#F7F2EA"), ("{ mode inside; levels ((1.0 3)); }", "#CCA757")],
        [("Aref ", "#F7F2EA"), ("0.01;  ", "#AE81FF"),
         ("lRef ", "#F7F2EA"), ("0.1;  ", "#AE81FF"),
         ("rhoInf ", "#F7F2EA"), ("1.204;", "#AE81FF")],
    ]
    for fila, tokens in enumerate(lineas_codigo):
        y_lin = cy0 + 96 + fila * 54
        x_lin = cx0 + 28
        for trozo, color in tokens:
            w = texto(lienzo, fuentes, trozo, x_lin, y_lin, 24, color,
                      estilo="mono")
            x_lin += w

    pygame.draw.line(lienzo, "#4B4146", (cx0 + 28, cy0 + 432),
                     (cx0 + cw - 28, cy0 + 432), 2)
    texto(lienzo, fuentes,
          "Archivo completo en el repo (openfoam/) · enlace en la descripción",
          ANCHO // 2, cy0 + 454, 22, GRIS_SUAVE, centro=True, estilo="regular")


def escena_contraste(lienzo, fuentes, datos, t):
    """Escena 5 (24–36 s): 4 orientaciones con misma escala y foco en base-frente."""
    segunda_parte = t >= 30.0
    if not segunda_parte:
        texto(lienzo, fuentes, "Misma escala · estela en x = 0,3 m",
              44, 198, 42, CLARO)
        texto(lienzo, fuentes,
              "Base plana de frente abre la estela más ancha",
              44, 252, 26, DORADO)
    else:
        texto(lienzo, fuentes, "Dónde divergen · arrastre", 44, 198, 44, CLARO)
        texto(lienzo, fuentes,
              "Base plana de frente alcanza el Cd más alto",
              44, 252, 26, DORADO)

    for numero, clave in enumerate(CLAVES, start=1):
        es_max = clave == "base-frente"
        if not segunda_parte:
            der = ("Estela 0,120 m (máxima)" if es_max else "")
        else:
            der = ("Cd = 1,932 (máximo)" if es_max else "")
        y_campo = dibujar_panel_campo(
            lienzo, fuentes,
            datos["superficies"][clave][0],
            datos["superficies"][clave][1],
            datos["poligonos"][clave],
            "%d · %s" % (numero, NOMBRES[clave]), der,
            Y_INICIO_PANELES + (numero - 1) * PASO_PANEL, t,
            color_izq=DORADO if es_max else CLARO,
            color_der=DORADO,
            color_borde=DORADO if es_max else BORDE_SUAVE,
            grosor_borde=4 if es_max else 2)
        # Señalización del corte x = 0,3 m y de la franja de estela medida.
        xc, _ = a_pixeles(0.3, 0.0)
        _recta_punteada(lienzo, DORADO if es_max else CLARO,
                        (xc, y_campo + 4), (xc, y_campo + H_PANEL - 4),
                        trazo=8, hueco=6, grosor=2)
        ymin, ymax = intervalo_estela(datos["xs"], datos["ys"],
                                      datos["campos_u"][clave])
        if ymin is not None:
            _, py_top = a_pixeles(0.3, ymax)
            _, py_bot = a_pixeles(0.3, ymin)
            col_br = DORADO if es_max else CLARO
            pygame.draw.line(lienzo, col_br, (round(xc + 8), round(y_campo + py_top)),
                             (round(xc + 8), round(y_campo + py_bot)), 4)
            pygame.draw.line(lienzo, col_br, (round(xc), round(y_campo + py_top)),
                             (round(xc + 16), round(y_campo + py_top)), 3)
            pygame.draw.line(lienzo, col_br, (round(xc), round(y_campo + py_bot)),
                             (round(xc + 16), round(y_campo + py_bot)), 3)

    barra_color(lienzo, fuentes, 1686)


def tarjeta_tabla(lienzo, fuentes, fuerzas, anchos):
    """Escena 6 (36–42 s): veredicto con los números medidos y tabla por A_ref."""
    orientaciones = fuerzas["orientaciones"]
    primero = fuerzas["ranking_por_F"][0]
    ultimo = fuerzas["ranking_por_F"][-1]
    f_max = orientaciones[primero]["F_N"]
    f_min = orientaciones[ultimo]["F_N"]
    pct = 100.0 * (f_max / f_min - 1.0)

    texto(lienzo, fuentes, "Base plana de frente frena más", 44, 198, 46,
          DORADO)
    texto(lienzo, fuentes,
          "F = %s N · +%s %% frente a vértice (%s N)"
          % (coma_decimal(f_max, 2), coma_decimal(pct, 0),
             coma_decimal(f_min, 2)),
          44, 260, 32, CLARO)

    # Tarjeta de la tabla medida.
    pygame.draw.rect(lienzo, PANEL_BG, (32, 330, W_PANEL, 646),
                     border_radius=22)
    pygame.draw.rect(lienzo, BORDE_SUAVE, (32, 330, W_PANEL, 646),
                     width=2, border_radius=22)

    texto(lienzo, fuentes, "Orientación", 64, 356, 26, DORADO)
    texto(lienzo, fuentes, "A_ref (m²)", COLUMNAS_TABLA["a_ref"], 356, 26,
          DORADO)
    texto(lienzo, fuentes, "Cd", COLUMNAS_TABLA["cd"], 356, 26, DORADO)
    texto(lienzo, fuentes, "F (N)", COLUMNAS_TABLA["f"], 356, 26, DORADO)

    for puesto, clave in enumerate(fuerzas["ranking_por_F"], start=1):
        y = 418 + (puesto - 1) * 134
        pygame.draw.line(lienzo, "#473C3D", (64, y - 16), (1016, y - 16), 2)
        destacada = puesto == 1
        texto(lienzo, fuentes, "%d." % puesto, 64, y, 44, DORADO)
        texto(lienzo, fuentes, NOMBRES[clave],
              COLUMNAS_TABLA["nombre"], y + 4, 36,
              DORADO if destacada else CLARO)
        r = orientaciones[clave]
        texto(lienzo, fuentes, coma_decimal(r["A_ref_m2"], 5),
              COLUMNAS_TABLA["a_ref"], y + 5, 34, CLARO)
        texto(lienzo, fuentes, coma_decimal(r["Cd"]["media"], 3),
              COLUMNAS_TABLA["cd"], y + 5, 34, CLARO)
        texto(lienzo, fuentes, coma_decimal(r["F_N"], 2),
              COLUMNAS_TABLA["f"], y + 5, 34,
              DORADO if destacada else CLARO)
        texto(lienzo, fuentes,
              "estela %s m" % coma_decimal(anchos[clave], 3),
              COLUMNAS_TABLA["nombre"], y + 54, 24, GRIS_SUAVE,
              estilo="regular")
        # Barra proporcional de fuerza F.
        ancho_barra = round(380 * (r["F_N"] / f_max))
        pygame.draw.rect(lienzo, DORADO if destacada else "#6F6A74",
                         (COLUMNAS_TABLA["a_ref"], y + 60, ancho_barra, 12),
                         border_radius=6)

    # Tarjeta de explicación y condiciones (dentro de zona segura, y <= 1480).
    pygame.draw.rect(lienzo, "#201B22", (32, 1006, W_PANEL, 444),
                     border_radius=22)
    pygame.draw.rect(lienzo, VINO, (32, 1006, W_PANEL, 444), width=3,
                     border_radius=22)
    texto(lienzo, fuentes,
          "Ranking por fuerza F (losa 0,1 m · U = 10 m/s)",
          64, 1036, 28, DORADO)
    texto(lienzo, fuentes,
          "La base plana de frente frena más: F = %s N."
          % coma_decimal(f_max, 2),
          64, 1094, 33, CLARO)
    texto(lienzo, fuentes,
          "Un %s %% más que el vértice de frente (%s N)."
          % (coma_decimal(pct, 0), coma_decimal(f_min, 2)),
          64, 1148, 33, CLARO)
    texto(lienzo, fuentes,
          "El Cd no se compara a ciegas: cada orientación",
          64, 1226, 28, DORADO)
    texto(lienzo, fuentes,
          "tiene su propia área frontal (A_ref).",
          64, 1266, 28, DORADO)
    texto(lienzo, fuentes,
          "Simetría espejo (1 vs 3): Cd coincide al 0,24 % · Re ≈ 6,6×10⁴",
          64, 1344, 24, GRIS_SUAVE, estilo="regular")
    texto(lienzo, fuentes,
          "OpenFOAM 13 · k-omega SST · media últimas 200 iter. SIMPLE",
          64, 1386, 22, GRIS_SUAVE, estilo="regular")


def tarjeta_final(lienzo, fuentes):
    """Escena 7 (42–45 s): tarjeta final única sobre fondo vino #80001E."""
    lienzo.fill(VINO)
    pygame.draw.rect(lienzo, DORADO, (52, 260, 976, 1280), width=4,
                     border_radius=46)
    marca = cargar_logo_v2(220)
    lienzo.blit(marca, ((ANCHO - marca.get_width()) // 2, 360))
    texto(lienzo, fuentes, "¡Suscríbete!", ANCHO // 2, 680, 68, DORADO,
          centro=True)
    texto(lienzo, fuentes, "Ciencia y tecnología", ANCHO // 2, 860, 62, BLANCO,
          centro=True)
    texto(lienzo, fuentes, "sin humo", ANCHO // 2, 956, 68, BLANCO,
          centro=True)
    texto(lienzo, fuentes, "@reoxlab", ANCHO // 2, 1180, 52, DORADO,
          centro=True)


def cargar():
    """Carga campos, líneas de corriente y fuerzas medidas de resultados/."""
    campos = np.load(RAIZ / "resultados/campos.npz")
    lineas = np.load(RAIZ / "resultados/streamlines.npz", allow_pickle=True)
    fuerzas = json.loads((RAIZ / "resultados/fuerzas.json").read_text())
    return campos, lineas, fuerzas


def preparar_datos(campos, lineas, fuerzas):
    """Prepara las Surfaces, líneas con longitudes acumuladas, campos y anchos."""
    xs, ys = campos["xs"], campos["ys"]
    superficies = {}
    campos_u = {}
    anchos = {}
    for clave in CLAVES:
        nombres = sorted(k for k in campos.files if k.startswith(clave + "_"))
        nombre = nombres[0]
        U = campos[nombre]
        sup = superficie_campo(xs, ys, U)
        polilineas = []
        for l in lineas[nombre]:
            pix = polilinea_pixeles(l)
            polilineas.append((pix, longitudes_acumuladas(pix)))
        superficies[clave] = (sup, polilineas)
        campos_u[clave] = U
        anchos[clave] = ancho_estela(xs, ys, U)
    poligonos = {clave: triangulo_orientado(clave) for clave in CLAVES}
    return {
        "xs": xs,
        "ys": ys,
        "superficies": superficies,
        "campos_u": campos_u,
        "anchos": anchos,
        "poligonos": poligonos,
        "fuerzas": fuerzas,
    }


def dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos, segundo):
    """Dibuja un fotograma completo correspondiente al instante segundo (0–45 s)."""
    if segundo >= T_VEREDICTO:
        tarjeta_final(lienzo, fuentes)
        return
    lienzo.fill(CARBON)
    if segundo < T_GANCHO:
        escena_gancho(lienzo, fuentes, datos, segundo)
    elif segundo < T_REFERENCIA:
        escena_referencia(lienzo, fuentes, datos, segundo)
    elif segundo < T_CAMBIO:
        escena_cambio(lienzo, fuentes, datos, segundo)
    elif segundo < T_NUCLEO:
        escena_nucleo(lienzo, fuentes, datos, segundo)
    elif segundo < T_CONTRASTE:
        escena_contraste(lienzo, fuentes, datos, segundo)
    else:
        tarjeta_tabla(lienzo, fuentes, datos["fuerzas"], datos["anchos"])
    lienzo.blit(cabecera_fija, (0, 0))


def renderizar(salida=SALIDA_DEFECTO):
    """Genera el vídeo 1080x1920 a 30 fps (45,0 s exactos) con música CC0.

    Lee los campos y fuerzas ya simulados en resultados/, compone los
    1350 fotogramas por tubería hacia ffmpeg (libx264) y mezcla la pista
    de audio assets/heroic-age.mp3 con fundido de salida en los últimos 3 s.
    """
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.font.init()
    campos, lineas, fuerzas = cargar()
    datos = preparar_datos(campos, lineas, fuerzas)
    lienzo = pygame.Surface((ANCHO, ALTO))
    fuentes = {}
    cabecera_fija = crear_cabecera_fija(fuentes)

    salida = Path(salida)
    temporal = salida.with_suffix(".tmp.mp4")
    salida.parent.mkdir(parents=True, exist_ok=True)
    comando = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", "%dx%d" % (ANCHO, ALTO),
        "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(temporal),
    ]
    total_cuadros = DURACION * FPS
    with subprocess.Popen(comando, stdin=subprocess.PIPE) as proceso:
        cuadro_estatico = None
        fase_estatica = None
        for i in range(total_cuadros):
            segundo = i / FPS
            clave_estatica = (
                "veredicto" if T_CONTRASTE <= segundo < T_VEREDICTO
                else "final" if segundo >= T_VEREDICTO
                else None
            )
            if clave_estatica is None or clave_estatica != fase_estatica:
                dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos,
                                  segundo)
                cuadro_estatico = pygame.image.tobytes(lienzo, "RGB")
                fase_estatica = clave_estatica
            proceso.stdin.write(cuadro_estatico)
        proceso.stdin.close()
        if proceso.wait():
            raise RuntimeError("ffmpeg terminó con error")

    # Mezcla de la música CC0 propia con fundido de salida en los últimos 3 s.
    final = salida.with_suffix(".musica.mp4")
    mezcla = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(temporal), "-i", str(MUSICA),
        "-map", "0:v", "-map", "1:a",
        "-t", str(DURACION),
        "-af", "afade=t=out:st=%d:d=3" % (DURACION - 3),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(final),
    ]
    subprocess.run(mezcla, check=True)
    final.replace(salida)
    temporal.unlink(missing_ok=True)
    print("vídeo: %s" % salida)
    return salida


def main():
    """Punto de entrada CLI para renderizar el vídeo v1.1.0."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    args = parser.parse_args()
    renderizar(args.salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
