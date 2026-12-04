"""Renderiza las cuatro orientaciones del triángulo en un vídeo vertical.

    Vídeo 1080x1920, 30 fps, 49 s, con música, renderizado EN MAGI
    (pygame headless + ffmpeg). Estructura como el reel de referencia
    (4 paneles apilados, flujo de izquierda a derecha, líneas de
    corriente), con diseño Reox Lab: cabecera con marca y lema, cada
    panel rotulado con nombre y número, escala de color con leyenda y
    unidades (m/s), valores de Cd y F por orientación, zoom comparativo
    de la estela más ancha frente a la más estrecha, tarjeta con la
    tabla de Cd/F y el ranking por fuerza, y tarjeta de suscripción al
    final (lema + @reoxlab, solo al final, sin voz). TODO el texto en
    español y todas las unidades en sistema métrico (m/s, m, N); el
    crédito «Simulado con OpenFOAM» aparece en la cabecera, en la
    tarjeta de título y en la tarjeta final. Música: «Heroic Age» de
    Kevin MacLeod (CC-BY 3.0), acreditada en la tarjeta final y en
    docs/texto-publicacion.md.

    Entradas (resultados/): campos.npz (rejilla + U por orientación),
    streamlines.npz (líneas RK4 por orientación) y fuerzas.json
    (Cd/F y ranking). Las cuatro orientaciones son estacionarias
    (un instante cada una).

    Uso: python3 render/video_pygame.py
"""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import numpy as np
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "openfoam"))
from triangulo import ORIENTACIONES, triangulo_orientado  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
FONT = Path("/home/rixuko/.fonts/Montserrat-Variable.ttf")
MUSICA = Path("/home/rixuko/volumen-cilindricas/assets/heroic-age.mp3")
ANCHO, ALTO, FPS = 1080, 1920, 30
DURACION = 49  # segundos
CARBON, VINO, DORADO, CLARO = "#131315", "#80001E", "#CCA757", "#F7F2EA"
NEGRO = (0, 0, 0)
# Rampa de rapidez 0-15 m/s: azul -> verde -> amarillo -> naranja -> rojo.
RAMPAS = np.array([[28, 70, 170], [18, 150, 90], [245, 205, 60],
                   [235, 115, 30], [195, 40, 35]])
V_MAX = 15.0  # m/s, tope de la escala de color
X_PANEL, W_PANEL, H_PANEL = 32, 1016, 380
Y_CABECERA = 140  # altura de la cabecera, en px
H_ETIQUETA = 36  # altura de la fila de etiqueta de cada panel, en px
PASO_PANEL = H_ETIQUETA + H_PANEL  # 416 px por panel
X_MIN, X_MAX = -0.6, 1.4  # rejilla de muestreo, en metros
Y_MIN, Y_MAX = -0.3, 0.3
# Nombres en español para la pantalla (el catálogo trae el nombre).
NOMBRES = {"punta-arriba": "Punta arriba",
           "base-frente": "Base plana de frente",
           "punta-abajo": "Punta abajo",
           "vertice-frente": "Vértice de frente"}
# Columnas de la tarjeta de tabla (x en px). El nombre más largo
# («Base plana de frente», 442 px en negrita a 44 pt desde x=150)
# termina en 592; cada columna empieza al menos 20 px después de que
# acabe el contenido más ancho de la anterior (2026-12-04: la A_ref
# estaba en x=430 y el nombre la tapaba).
COLUMNAS_TABLA = {"nombre": 150, "a_ref": 615, "cd": 800, "f": 915}
CLAVES = ["punta-arriba", "base-frente", "punta-abajo", "vertice-frente"]
# Segmentos del vídeo, en segundos.
T_TITULO, T_PANELES, T_ZOOM, T_TABLA = 3, 30, 6, 7


def texto(lienzo, fuentes, mensaje, x, y, puntos, color=CLARO,
          centro=False, derecha=False):
    """Dibuja mensaje en (x, y) en píxeles.

    Parámetros: lienzo, fuentes (caché de fuentes), mensaje, x, y,
    puntos (tamaño en puntos), color; centro centra el texto en x y
    derecha alinea su borde derecho en x (ambos no a la vez). Devuelve
    el ancho del texto dibujado, en píxeles.
    """
    if puntos not in fuentes:
        fuentes[puntos] = pygame.font.Font(str(FONT), puntos)
        fuentes[puntos].set_bold(True)
    rotulo = fuentes[puntos].render(mensaje, True, color)
    if centro:
        x -= rotulo.get_width() // 2
    elif derecha:
        x -= rotulo.get_width()
    lienzo.blit(rotulo, (x, y))
    return rotulo.get_width()


def coma_decimal(valor, decimales=2):
    """Formatea un número con coma decimal (español) y decimales dados.

    Parámetros: valor (flotante), decimales. Devuelve la cadena, p. ej.
    «0,55». Las unidades van fuera, en el texto que llama.
    """
    return ("%.*f" % (decimales, valor)).replace(".", ",")


def color_rapidez(rapidez):
    """Devuelve el color RGB de la rapidez (m/s) por la rampa 0-15.

    Parámetros: rapidez (array en m/s). Devuelve un array uint8
    (..., 3) interpolando linealmente entre las 5 anclas.
    """
    niveles = np.clip(rapidez / V_MAX * 4, 0, 4)
    inferior = np.minimum(niveles.astype(np.intp), 3)
    fraccion = (niveles - inferior)[..., None]
    return (RAMPAS[inferior]
            + fraccion * (RAMPAS[inferior + 1] - RAMPAS[inferior])
            ).astype(np.uint8)


def a_pixeles(x_m, y_m):
    """Convierte coordenadas de la rejilla (m) a píxeles del panel.

    Parámetros: x_m en [-0,6, 1,4] m, y_m en [-0,3, 0,3] m. Devuelve
    (px, py) con el origen arriba a la izquierda del panel.
    """
    px = X_PANEL + (x_m - X_MIN) / (X_MAX - X_MIN) * W_PANEL
    py = (Y_MAX - y_m) / (Y_MAX - Y_MIN) * H_PANEL
    return px, py


def superficie_campo(xs, ys, U):
    """Devuelve la Surface del campo de rapidez de un instante.

    Parámetros: xs, ys (nodos en metros), U (ny, nx, 2) en m/s.
    Devuelve una Surface de W_PANEL x H_PANEL con la rapidez
    coloreada (la fila y=0,3 queda arriba).
    """
    rapidez = np.linalg.norm(U, axis=2)
    pixeles = pygame.surfarray.make_surface(
        color_rapidez(rapidez[::-1, :]).swapaxes(0, 1))
    return pygame.transform.smoothscale(pixeles, (W_PANEL, H_PANEL))


def polilinea_pixeles(linea):
    """Convierte una línea de corriente (m) a píxeles del panel.

    Parámetros: linea (m, 2) en metros. Devuelve una lista de
    (px, py) en píxeles relativos al panel.
    """
    return [a_pixeles(float(x), float(y)) for x, y in linea]


def longitudes_acumuladas(linea):
    """Devuelve las longitudes acumuladas (m) de una línea en píxeles.

    Parámetros: linea (lista de (px, py)). Devuelve un array (m,) con
    la longitud acumulada en píxeles desde el inicio.
    """
    puntos = np.array(linea, dtype=float)
    pasos = np.linalg.norm(np.diff(puntos, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(pasos)])


def punto_en_linea(linea, acumulado, distancia):
    """Interpola el punto de una línea a la distancia dada (px).

    Parámetros: linea (lista de (px, py)), acumulado (longitudes
    acumuladas en px), distancia (px desde el inicio, con módulo sobre
    la longitud total). Devuelve (px, py).
    """
    total = acumulado[-1]
    d = distancia % total if total > 0 else 0.0
    i = int(np.clip(np.searchsorted(acumulado, d) - 1, 0, len(linea) - 2))
    tramo = acumulado[i + 1] - acumulado[i]
    f = 0.0 if tramo == 0 else (d - acumulado[i]) / tramo
    x = linea[i][0] + f * (linea[i + 1][0] - linea[i][0])
    y = linea[i][1] + f * (linea[i + 1][1] - linea[i][1])
    return x, y


def ancho_estela(xs, ys, U, x_corte=0.3):
    """Devuelve el ancho de la estela (m) en el corte x dado.

    Parámetros: xs, ys (nodos en metros), U (ny, nx, 2) en m/s,
    x_corte (posición aguas abajo del centroide, en metros; 0,3 m son
    3 L). La estela es la franja donde la rapidez cae por debajo de la
    mitad de la corriente libre (5 m/s). Devuelve el ancho en metros
    (0 si no hay déficit en ese corte).
    """
    j = int(np.argmin(np.abs(xs - x_corte)))
    rapidez = np.linalg.norm(U, axis=2)[:, j]
    dentro = ys[rapidez < 0.5 * 10.0]
    if len(dentro) == 0:
        return 0.0
    return float(dentro.max() - dentro.min())


def dibujar_panel(lienzo, fuentes, superficie, lineas, poligono, numero,
                  nombre, cd, fuerza, y_panel, fase):
    """Dibuja un panel: campo, triángulo, líneas de corriente y etiqueta.

    Parámetros: lienzo, fuentes, superficie (campo), lineas (lista de
    polilíneas en px relativos al panel), poligono (vértices del
    triángulo en metros), numero (1-4), nombre, cd, fuerza (N),
    y_panel (y del panel en px), fase (segundos: anima los puntos que
    viajan por las líneas).
    """
    texto(lienzo, fuentes, "%d · %s" % (numero, nombre), X_PANEL,
          y_panel, 30, DORADO)
    texto(lienzo, fuentes,
          "Cd %s · F %s N" % (coma_decimal(cd, 3),
                              coma_decimal(fuerza, 2)),
          X_PANEL + W_PANEL, y_panel, 30, CLARO, derecha=True)
    y_campo = y_panel + H_ETIQUETA
    lienzo.blit(superficie, (X_PANEL, y_campo))
    silueta = [a_pixeles(float(x), float(y)) for x, y in poligono]
    silueta = [(px, y_campo + py) for px, py in silueta]
    pygame.draw.polygon(lienzo, NEGRO, silueta)
    pygame.draw.polygon(lienzo, DORADO, silueta, 2)
    for linea in lineas:
        desplazada = [(px, y_campo + py) for px, py in linea]
        pygame.draw.lines(lienzo, (235, 240, 235), False, desplazada, 1)
        acumulado = longitudes_acumuladas(linea)
        total = acumulado[-1]
        if total > 40:
            # Puntos brillantes que viajan aguas abajo (~60 px/s).
            for k in range(int(total // 90)):
                px, py = punto_en_linea(
                    linea, acumulado, fase * 60 + k * 90)
                pygame.draw.circle(lienzo, (255, 255, 255),
                                   (round(px), round(y_campo + py)), 3)
    pygame.draw.rect(lienzo, CLARO, (X_PANEL, y_campo, W_PANEL, H_PANEL),
                     2)


def dibujar_zoom(lienzo, fuentes, superficie, lineas, poligono, titulo,
                 subtitulo, x_panel, y_panel, w_panel, h_panel, fase):
    """Dibuja un panel de zoom sobre la estela (x de 0 a 1,0 m).

    Parámetros: lienzo, fuentes, superficie (campo completo del panel),
    lineas (polilíneas en px del panel completo), poligono (vértices
    en metros), titulo, subtitulo, x_panel, y_panel, w_panel, h_panel
    (geometría del panel de zoom en px), fase (segundos, para los
    puntos animados). El recorte x [0, 1,0] m es el 30-80 % del ancho
    del campo completo; se reescala al panel de zoom sin deformar
    (misma proporción 508:380).
    """
    texto(lienzo, fuentes, titulo, x_panel, y_panel, 30, DORADO)
    texto(lienzo, fuentes, subtitulo, x_panel, y_panel + 40, 26, CLARO)
    y_campo = y_panel + 78
    # Recorte del campo completo: x [0, 1,0] m -> 30-80 % del ancho.
    x0 = int(0.30 * W_PANEL)
    recorte = superficie.subsurface((x0, 0, int(0.50 * W_PANEL), H_PANEL))
    lienzo.blit(pygame.transform.smoothscale(recorte, (w_panel, h_panel)),
                (x_panel, y_campo))
    # El triángulo queda fuera del recorte (está en x < 0): se dibuja
    # solo la estela; las líneas se recortan a x >= 0 m.
    escala_x = w_panel / (0.50 * W_PANEL)
    escala_y = h_panel / H_PANEL
    for linea in lineas:
        recortada = [(x_panel + (px - X_PANEL - x0) * escala_x,
                      y_campo + py * escala_y)
                     for px, py in linea
                     if X_PANEL + x0 <= px <= X_PANEL + x0 + 0.50 * W_PANEL]
        if len(recortada) > 1:
            pygame.draw.lines(lienzo, (235, 240, 235), False,
                              recortada, 1)
    pygame.draw.rect(lienzo, CLARO,
                     (x_panel, y_campo, w_panel, h_panel), 2)


def cabecera(lienzo, fuentes):
    """Dibuja la cabecera Reox Lab con lema, condiciones y crédito."""
    pygame.draw.rect(lienzo, VINO, (0, 0, ANCHO, Y_CABECERA))
    texto(lienzo, fuentes, "REOX LAB", 32, 18, 52, CLARO)
    texto(lienzo, fuentes, "Ciencia y tecnología sin humo", 32, 78, 28,
          DORADO)
    texto(lienzo, fuentes, "Simulado con OpenFOAM", ANCHO - 32, 22, 30,
          CLARO, derecha=True)
    texto(lienzo, fuentes, "U = 10 m/s · Re = 6,6×10⁴ · L = 0,1 m",
          ANCHO - 32, 62, 26, DORADO, derecha=True)


def barra_color(lienzo, fuentes, y):
    """Dibuja la escala de color horizontal con leyenda y unidades.

    Parámetros: lienzo, fuentes, y (posición vertical en px). La barra
    va de 0 a 15 m/s con marcas cada 5 m/s y el rótulo «Rapidez (m/s)».
    """
    texto(lienzo, fuentes, "Rapidez (m/s)", 32, y + 8, 28, CLARO)
    x0, ancho = 300, 560
    for px in range(ancho):
        color = tuple(int(v) for v in color_rapidez(
            np.array([px / (ancho - 1) * V_MAX]))[0])
        pygame.draw.line(lienzo, color, (x0 + px, y + 10),
                         (x0 + px, y + 34))
    for valor in (0, 5, 10, 15):
        px = x0 + round(valor / V_MAX * (ancho - 1))
        pygame.draw.line(lienzo, CLARO, (px, y + 36), (px, y + 46), 2)
        texto(lienzo, fuentes, str(valor), px, y + 50, 24, centro=True)


def tarjeta_titulo(lienzo, fuentes):
    """Dibuja la tarjeta de título (primeros 3 s)."""
    lienzo.fill(CARBON)
    pygame.draw.rect(lienzo, VINO, (64, 700, 12, 365))
    texto(lienzo, fuentes, "EL MISMO", 105, 720, 78)
    texto(lienzo, fuentes, "TRIÁNGULO,", 105, 810, 78, DORADO)
    texto(lienzo, fuentes, "4 FORMAS", 105, 900, 78)
    texto(lienzo, fuentes, "DE FRENAR EL AIRE", 105, 990, 78, DORADO)
    texto(lienzo, fuentes, "¿Cuál frena más el aire?", 105, 1120, 42)
    texto(lienzo, fuentes, "Misma velocidad, mismo triángulo,", 105, 1210,
          34, DORADO)
    texto(lienzo, fuentes, "cuatro orientaciones", 105, 1258, 34, DORADO)
    texto(lienzo, fuentes, "Simulado con OpenFOAM", 105, 1370, 36, CLARO)
    texto(lienzo, fuentes, "Reox Lab", 105, 1460, 44, DORADO)


def tarjeta_zoom(lienzo, fuentes, superficies, lineas_panel, anchos):
    """Dibuja el zoom comparativo de las dos estelas extremas.

    Parámetros: lienzo, fuentes, superficies (dict (clave, instante)
    -> (superficie, [polilíneas])), lineas_panel (alias de lo mismo,
    sin uso directo), anchos (dict clave -> ancho de estela en m a
    x = 0,3 m). Muestra lado a lado la estela más ancha y la más
    estrecha, con su ancho medido en el campo.
    """
    lienzo.fill(CARBON)
    texto(lienzo, fuentes, "LA ESTELA LO DICE", 64, 120, 72)
    texto(lienzo, fuentes, "Zoom a 3 L aguas abajo del triángulo (x = 0,3 m)",
          64, 210, 34, DORADO)
    claves_orden = sorted(anchos, key=lambda c: anchos[c], reverse=True)
    ancha, estrecha = claves_orden[0], claves_orden[-1]
    poligonos = {clave: triangulo_orientado(clave) for clave in CLAVES}
    for k, clave in enumerate((ancha, estrecha)):
        x_panel = 32 + k * 516
        superficie, lineas = superficies[(clave, _instante_unico(clave))]
        titulo = ("ESTELA MÁS ANCHA" if k == 0 else "ESTELA MÁS ESTRECHA")
        dibujar_zoom(lienzo, fuentes, superficie, lineas,
                     poligonos[clave], titulo,
                     "%s · ancho %s m" % (NOMBRES[clave],
                                          coma_decimal(anchos[clave], 3)),
                     x_panel, 300, 500, 374, 0)
    texto(lienzo, fuentes, "Más ancha = más aire frenado detrás del cuerpo.",
          64, 800, 36)
    texto(lienzo, fuentes, "Simulado con OpenFOAM · OpenFOAM 13",
          64, 1823, 32, DORADO)


def _instante_unico(clave):
    """Devuelve el instante guardado para la orientación dada.

    Parámetros: clave (una de CLAVES). Las cuatro orientaciones son
    estacionarias: hay un solo instante por clave en campos.npz; esta
    función se resuelve en preparar_superficies y aquí solo existe
    para que tarjeta_zoom pueda pedir la superficie por clave. Se
    sustituye por el instante real en renderizar (véase _INSTANTES).
    """
    return _INSTANTES[clave]


_INSTANTES = {}


def tarjeta_tabla(lienzo, fuentes, fuerzas, anchos):
    """Dibuja la tarjeta con la tabla de Cd/F, el ranking y la respuesta.

    Parámetros: lienzo, fuentes, fuerzas (dict de fuerzas.json con
    «orientaciones» y «ranking_por_F»), anchos (dict clave -> ancho de
    estela en m). El ranking es por fuerza F (mayor = frena más); el Cd
    se muestra con su A_ref porque no se compara a ciegas.
    """
    lienzo.fill(CARBON)
    texto(lienzo, fuentes, "LOS NÚMEROS", 64, 120, 72)
    texto(lienzo, fuentes, "Cd y fuerza de arrastre por orientación "
          "(losa de 0,1 m)", 64, 210, 34, DORADO)
    texto(lienzo, fuentes, "Orientación", 64, 300, 32, DORADO)
    texto(lienzo, fuentes, "A_ref (m²)", COLUMNAS_TABLA["a_ref"], 300, 32,
          DORADO)
    texto(lienzo, fuentes, "Cd", COLUMNAS_TABLA["cd"], 300, 32, DORADO)
    texto(lienzo, fuentes, "F (N)", COLUMNAS_TABLA["f"], 300, 32, DORADO)
    orientaciones = fuerzas["orientaciones"]
    for puesto, clave in enumerate(fuerzas["ranking_por_F"], start=1):
        y = 370 + (puesto - 1) * 130
        pygame.draw.line(lienzo, "#473C3D", (64, y - 18), (1016, y - 18), 2)
        texto(lienzo, fuentes, "%d." % puesto, 64, y, 54, DORADO)
        texto(lienzo, fuentes, NOMBRES[clave],
              COLUMNAS_TABLA["nombre"], y, 44)
        r = orientaciones[clave]
        texto(lienzo, fuentes, coma_decimal(r["A_ref_m2"], 5),
              COLUMNAS_TABLA["a_ref"], y, 40)
        texto(lienzo, fuentes, coma_decimal(r["Cd"]["media"], 3),
              COLUMNAS_TABLA["cd"], y, 40)
        texto(lienzo, fuentes, coma_decimal(r["F_N"], 2),
              COLUMNAS_TABLA["f"], y, 40)
        texto(lienzo, fuentes,
              "estela %s m" % coma_decimal(anchos[clave], 3),
              150, y + 58, 32, CLARO)
    primero = fuerzas["ranking_por_F"][0]
    ultimo = fuerzas["ranking_por_F"][-1]
    y = 370 + 4 * 130 + 40
    texto(lienzo, fuentes,
          "La %s frena más: F = %s N." % (NOMBRES[primero].lower(),
                                          coma_decimal(
                                              orientaciones[primero]["F_N"], 2)),
          64, y, 40)
    texto(lienzo, fuentes,
          "Un %s %% más que la %s." % (
              coma_decimal(100.0 * (orientaciones[primero]["F_N"]
                                    / orientaciones[ultimo]["F_N"] - 1.0), 0),
              NOMBRES[ultimo].lower()),
          64, y + 58, 40)
    texto(lienzo, fuentes, "El Cd no se compara a ciegas: cada orientación",
          64, y + 130, 32, DORADO)
    texto(lienzo, fuentes, "tiene su propia área frontal (A_ref).",
          64, y + 172, 32, DORADO)
    texto(lienzo, fuentes, "Simulado con OpenFOAM · OpenFOAM 13",
          64, y + 240, 32, DORADO)
    texto(lienzo, fuentes, "Reox Lab", 64, 1823, 35, DORADO)


def tarjeta_suscripcion(lienzo, fuentes):
    """Dibuja la tarjeta de suscripción (últimos 3 s, tras la tabla).

    Corta: lema «Ciencia y tecnología sin humo» y la cuenta @reoxlab.
    Solo al final del vídeo, nunca en medio de la explicación. Sin voz.
    Incluye el crédito de la música.
    """
    lienzo.fill(CARBON)
    pygame.draw.rect(lienzo, VINO, (64, 800, 12, 220))
    texto(lienzo, fuentes, "Ciencia y tecnología sin humo", 105, 820, 62)
    texto(lienzo, fuentes, "Suscríbete", 105, 920, 62, DORADO)
    texto(lienzo, fuentes, "@reoxlab", 105, 1060, 72, CLARO)
    texto(lienzo, fuentes, "Reox Lab", 105, 1200, 44, DORADO)
    texto(lienzo, fuentes, "Música: «Heroic Age» de Kevin MacLeod (CC-BY 3.0)",
          105, 1330, 30, DORADO)


def cargar():
    """Carga campos, líneas y fuerzas de resultados/.

    Devuelve (campos, lineas, fuerzas): campos es el npz con xs/ys/U
    por orientación, lineas el npz de streamlines y fuerzas el dict
    de fuerzas.json.
    """
    campos = np.load(RAIZ / "resultados/campos.npz")
    lineas = np.load(RAIZ / "resultados/streamlines.npz",
                     allow_pickle=True)
    fuerzas = json.loads((RAIZ / "resultados/fuerzas.json").read_text())
    return campos, lineas, fuerzas


def preparar_superficies(campos, lineas):
    """Prepara las Surfaces, polilíneas y anchos de estela por orientación.

    Parámetros: campos, lineas (npz cargados). Devuelve (superficies,
    instantes, anchos): superficies es un dict (clave, instante) ->
    (superficie, [polilíneas]), instantes un dict clave -> [instantes]
    y anchos un dict clave -> ancho de estela en m a x = 0,3 m.
    """
    xs, ys = campos["xs"], campos["ys"]
    superficies = {}
    instantes = {}
    anchos = {}
    for clave in CLAVES:
        nombres = sorted(k for k in campos.files
                         if k.startswith(clave + "_"))
        instantes[clave] = [k.split("_", 1)[1] for k in nombres]
        _INSTANTES[clave] = instantes[clave][0]
        for nombre in nombres:
            instante = nombre.split("_", 1)[1]
            superficies[(clave, instante)] = (
                superficie_campo(xs, ys, campos[nombre]),
                [polilinea_pixeles(l) for l in lineas[nombre]])
            anchos[clave] = ancho_estela(xs, ys, campos[nombre])
    return superficies, instantes, anchos


def renderizar():
    """Genera el vídeo 1080x1920 a 30 fps en Magi y entrega el archivo.

    Estructura: 3 s de título, 30 s de paneles, 6 s de zoom comparativo,
    7 s de tabla y ranking y 3 s de tarjeta de suscripción (lema +
    @reoxlab, solo al final). Escribe
    out/triangulo-arrastre-v010-9x16.mp4 (temporal .tmp.mp4) y luego
    mezcla la música «Heroic Age» (CC-BY 3.0) con fundido de salida.
    """
    if socket.gethostname().split(".")[0].lower() != "magi":
        raise SystemExit("El vídeo solo se renderiza en Magi")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.font.init()
    campos, lineas, fuerzas = cargar()
    superficies, instantes, anchos = preparar_superficies(campos, lineas)
    poligonos = {clave: triangulo_orientado(clave) for clave in CLAVES}
    lienzo = pygame.Surface((ANCHO, ALTO))
    fuentes = {}
    salida = RAIZ / "out/triangulo-arrastre-v010-9x16.mp4"
    temporal = salida.with_suffix(".tmp.mp4")
    salida.parent.mkdir(exist_ok=True)
    comando = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-s", "%dx%d" % (ANCHO, ALTO),
               "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
               "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(temporal)]
    with subprocess.Popen(comando, stdin=subprocess.PIPE) as proceso:
        cuadro = b""
        for i in range(DURACION * FPS):
            segundo = i / FPS
            marcas = (0, T_TITULO * FPS,
                      (T_TITULO + T_PANELES) * FPS,
                      (T_TITULO + T_PANELES + T_ZOOM) * FPS,
                      (T_TITULO + T_PANELES + T_ZOOM + T_TABLA) * FPS)
            if i in marcas or T_TITULO <= segundo < T_TITULO + T_PANELES:
                lienzo.fill(CARBON)
                if segundo < T_TITULO:
                    tarjeta_titulo(lienzo, fuentes)
                elif segundo < T_TITULO + T_PANELES:
                    cabecera(lienzo, fuentes)
                    for numero, clave in enumerate(CLAVES, start=1):
                        instante = instantes[clave][0]
                        superficie, lineas_panel = superficies[
                            (clave, instante)]
                        r = fuerzas["orientaciones"][clave]
                        dibujar_panel(
                            lienzo, fuentes, superficie, lineas_panel,
                            poligonos[clave], numero, NOMBRES[clave],
                            r["Cd"]["media"], r["F_N"],
                            Y_CABECERA + (numero - 1) * PASO_PANEL,
                            segundo)
                    barra_color(lienzo, fuentes, ALTO - 100)
                    texto(lienzo, fuentes, "Reox Lab", ANCHO - 32,
                          ALTO - 92, 28, DORADO, derecha=True)
                elif segundo < T_TITULO + T_PANELES + T_ZOOM:
                    tarjeta_zoom(lienzo, fuentes, superficies, None, anchos)
                elif segundo < T_TITULO + T_PANELES + T_ZOOM + T_TABLA:
                    tarjeta_tabla(lienzo, fuentes, fuerzas, anchos)
                else:
                    tarjeta_suscripcion(lienzo, fuentes)
                cuadro = pygame.image.tobytes(lienzo, "RGB")
            proceso.stdin.write(cuadro)
        proceso.stdin.close()
        if proceso.wait():
            raise RuntimeError("ffmpeg terminó con error")
    # Mezcla de la música con fundido de salida en los últimos 3 s.
    final = salida.with_suffix(".musica.mp4")
    mezcla = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(temporal),
              "-i", str(MUSICA), "-map", "0:v", "-map", "1:a",
              "-t", str(DURACION),
              "-af", "afade=t=out:st=%d:d=3" % (DURACION - 3),
              "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
              "-movflags", "+faststart", str(final)]
    subprocess.run(mezcla, check=True)
    final.replace(salida)
    temporal.unlink(missing_ok=True)
    print("vídeo: %s" % salida)


if __name__ == "__main__":
    renderizar()
