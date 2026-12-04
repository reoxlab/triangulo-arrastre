"""Tests del render (render/video_pygame.py): escalas y anchos de estela."""

import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render"))
from video_pygame import (ANCHO, ALTO, CLAVES, COLUMNAS_TABLA, DURACION,
                          NOMBRES, T_PANELES, T_TABLA, T_TITULO, T_ZOOM,
                          V_MAX, ancho_estela, color_rapidez, coma_decimal,
                          texto)


def test_duracion_y_segmentos_suman_49():
    """El vídeo dura 49 s: 3 título + 30 paneles + 6 zoom + 7 tabla + 3 suscripción."""
    assert DURACION == 49
    assert T_TITULO + T_PANELES + T_ZOOM + T_TABLA + 3 == DURACION


def test_coma_decimal_espanola():
    """La coma decimal española: 0,55 y 1,234."""
    assert coma_decimal(0.55) == "0,55"
    assert coma_decimal(1.234, 3) == "1,234"
    assert coma_decimal(10.0, 0) == "10"


def test_color_rapidez_extremos_de_la_rampa():
    """Rapidez 0 -> azul oscuro; 15 m/s -> rojo; 7,5 -> zona amarilla."""
    assert tuple(color_rapidez(np.array([0.0]))[0]) == (28, 70, 170)
    assert tuple(color_rapidez(np.array([15.0]))[0]) == (195, 40, 35)
    medio = color_rapidez(np.array([7.5]))[0]
    assert 200 < int(medio[0]) < 250 and 150 < int(medio[1]) < 210


def test_color_rapidez_recorta_por_encima_de_vmax():
    """Por encima de 15 m/s el color se queda en el rojo final."""
    assert np.array_equal(color_rapidez(np.array([99.0])),
                          color_rapidez(np.array([15.0])))
    assert V_MAX == 15.0


def test_ancho_estela_campo_uniforme_es_cero():
    """Sin déficit de velocidad no hay estela (ancho 0)."""
    xs = np.arange(-0.6, 1.41, 0.01)
    ys = np.arange(-0.3, 0.31, 0.01)
    U = np.zeros((len(ys), len(xs), 2))
    U[:, :, 0] = 10.0
    assert ancho_estela(xs, ys, U) == 0.0


def test_ancho_estela_franja_lenta():
    """Una franja lenta de 0,2 m de ancho en x=0,3 se mide como 0,2 m."""
    xs = np.arange(-0.6, 1.41, 0.01)
    ys = np.arange(-0.3, 0.31, 0.01)
    U = np.zeros((len(ys), len(xs), 2))
    U[:, :, 0] = 10.0
    j = int(np.argmin(np.abs(xs - 0.3)))
    U[np.abs(ys) <= 0.1, j, 0] = 2.0
    assert abs(ancho_estela(xs, ys, U) - 0.2) < 0.02


def test_cuatro_claves_en_orden():
    """El vídeo muestra las 4 orientaciones en el orden del catálogo."""
    assert CLAVES == ["punta-arriba", "base-frente", "punta-abajo",
                      "vertice-frente"]


def test_tabla_columnas_sin_solapamiento():
    """Las columnas de la tabla no se solapan (regresión 2026-12-04).

    El nombre «Base plana de frente» en negrita a 44 pt mide 442 px
    desde x=150 y se comía la columna A_ref (antes en x=430): en el
    vídeo se leía el nombre encima de «0,01000». Se mide con la
    fuente real en negrita, como la dibuja texto().
    """
    import pygame

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.font.init()
    lienzo = pygame.Surface((ANCHO, ALTO))
    fuentes = {}
    col = COLUMNAS_TABLA
    ancho_nombre = max(texto(lienzo, fuentes, n, 0, 0, 44)
                       for n in NOMBRES.values())
    assert col["nombre"] + ancho_nombre < col["a_ref"]
    ancho_aref = max(texto(lienzo, fuentes, s, 0, 0, 40)
                     for s in ("0,00866", "0,01000"))
    assert col["a_ref"] + ancho_aref < col["cd"]
    ancho_cd = max(texto(lienzo, fuentes, s, 0, 0, 40)
                   for s in ("1,932", "1,691", "1,687", "1,058"))
    assert col["cd"] + ancho_cd < col["f"]
    ancho_f = max(texto(lienzo, fuentes, s, 0, 0, 40)
                  for s in ("1,16", "0,88", "0,64"))
    assert col["f"] + ancho_f <= 1016
