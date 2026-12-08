"""Tests del render v1.1.0 (render/video_pygame.py): esqueleto maestro 45 s."""

import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render"))
from video_pygame import (ALTO, ANCHO, CARBON, CLAVES, COLUMNAS_TABLA,  # noqa: E402
                          DURACION, FPS, LOGO, MUSICA, NOMBRES,
                          SALIDA_DEFECTO, SEGMENTOS, T_CAMBIO, T_CONTRASTE,
                          T_GANCHO, T_NUCLEO, T_REFERENCIA, T_VEREDICTO,
                          VINO, V_MAX, ancho_estela, ancho_texto, cargar,
                          color_rapidez, coma_decimal, crear_cabecera_fija,
                          dibujar_fotograma, preparar_datos)


def test_duracion_y_esqueleto_maestro_45_s():
    """El vídeo dura 45,0 s exactos (1080x1920 a 30 fps) según el esqueleto."""
    assert DURACION == 45
    assert ANCHO == 1080 and ALTO == 1920
    assert FPS == 30
    assert SEGMENTOS == (3, 7, 10, 4, 12, 6, 3)
    assert sum(SEGMENTOS) == DURACION
    assert (T_GANCHO, T_REFERENCIA, T_CAMBIO, T_NUCLEO,
            T_CONTRASTE, T_VEREDICTO) == (3.0, 10.0, 20.0, 24.0, 36.0, 42.0)


def test_recursos_locales_musica_logo_y_salida():
    """Usa música CC0 y logo v2 propios del repositorio, sin rutas ajenas."""
    assert MUSICA.is_file()
    assert MUSICA.name == "heroic-age.mp3"
    assert "volumen-cilindricas" not in str(MUSICA)
    assert LOGO.is_file()
    assert LOGO.name == "logo-v2.png"
    assert SALIDA_DEFECTO.name == "triangulo-arrastre-9x16-v110.mp4"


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
    """Las columnas de la tabla no se solapan con la tipografía real."""
    import pygame

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.font.init()
    fuentes = {}
    col = COLUMNAS_TABLA
    w_nombre = max(ancho_texto(fuentes, n, 36) for n in NOMBRES.values())
    assert col["nombre"] + w_nombre < col["a_ref"]
    w_aref = max(ancho_texto(fuentes, s, 34) for s in ("0,00866", "0,01000"))
    assert col["a_ref"] + w_aref < col["cd"]
    w_cd = max(ancho_texto(fuentes, s, 34)
               for s in ("1,932", "1,691", "1,687", "1,058"))
    assert col["cd"] + w_cd < col["f"]
    w_f = max(ancho_texto(fuentes, s, 34) for s in ("1,16", "0,88", "0,64"))
    assert col["f"] + w_f <= 1016


def _lienzo_y_datos():
    """Inicializa pygame headless y prepara los datos reales de resultados/."""
    import pygame

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.font.init()
    campos, lineas, fuerzas = cargar()
    datos = preparar_datos(campos, lineas, fuerzas)
    lienzo = pygame.Surface((ANCHO, ALTO))
    fuentes = {}
    cabecera_fija = crear_cabecera_fija(fuentes)
    return lienzo, fuentes, cabecera_fija, datos


def test_primer_fotograma_simulacion_en_movimiento():
    """El fotograma 0 muestra la simulación activa en movimiento (sin portada)."""
    import pygame

    lienzo, fuentes, cabecera_fija, datos = _lienzo_y_datos()
    dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos, 0.0)
    f0 = pygame.surfarray.array3d(lienzo).copy()
    dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos, 0.5)
    f1 = pygame.surfarray.array3d(lienzo).copy()

    # El centro de los paneles contiene los colores del campo CFD (no fondo carbón).
    banda_paneles = f0[32:1048, 340:1650]
    assert np.mean(banda_paneles.max(axis=2) > 80) > 0.70
    # Las partículas de las líneas de corriente ya avanzan entre t=0 y t=0,5 s.
    assert not np.array_equal(f0, f1)


def test_tarjeta_final_solo_en_ultimos_3_segundos():
    """La tarjeta final vino #80001E aparece solo en [42, 45) s."""
    import pygame

    lienzo, fuentes, cabecera_fija, datos = _lienzo_y_datos()
    color_carbon = tuple(pygame.Color(CARBON)[:3])
    color_vino = tuple(pygame.Color(VINO)[:3])

    for instante in (0.0, 6.0, 14.0, 22.0, 30.0, 39.0, 41.9):
        dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos, instante)
        assert lienzo.get_at((0, 0))[:3] == color_carbon

    for instante in (42.0, 43.5, 44.9):
        dibujar_fotograma(lienzo, fuentes, cabecera_fija, datos, instante)
        assert lienzo.get_at((0, 0))[:3] == color_vino
