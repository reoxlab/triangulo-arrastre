"""Tests del post-proceso (leer_openfoam, extraer_fuerzas, muestrear_campo, streamlines)."""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render"))
from extraer_fuerzas import (ULTIMAS_SIMPLE, extraer_caso,
                             leer_convergencia, leer_force_coeffs,
                             resumir_serie)
from leer_openfoam import (centros_celda, leer_campo_escalar,
                           leer_campo_vectorial)
from muestrear_campo import XS, YS, muestrear_caso, muestrear_plano, ultimos_tiempos
from streamlines import integrar_linea, trazar_campo, velocidad_bilineal


def _escribir(ruta, texto):
    """Escribe texto en ruta (creando los padres) y devuelve la ruta."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto)
    return ruta


def test_leer_campo_vectorial_uniforme_y_nouniforme(tmp_path):
    """Lee un campo uniforme y uno no uniforme con cierre `)` + `;`."""
    ruta = _escribir(tmp_path / "U", "internalField   uniform (10 0 0);\n")
    u = leer_campo_vectorial(ruta)
    assert u.shape == (1, 3) and u[0, 0] == 10.0
    texto = ("internalField   nonuniform List<vector> \n3\n(\n"
             "(1 2 3)\n(4 5 6)\n(7 8 9)\n)\n;\n")
    ruta = _escribir(tmp_path / "U2", texto)
    u = leer_campo_vectorial(ruta)
    assert u.shape == (3, 3)
    assert np.allclose(u[2], [7, 8, 9])


def test_leer_campo_escalar(tmp_path):
    """Lee un campo escalar uniforme y uno no uniforme."""
    ruta = _escribir(tmp_path / "p", "internalField   uniform 0;\n")
    assert leer_campo_escalar(ruta)[0] == 0.0
    texto = ("internalField   nonuniform List<scalar> \n2\n(\n1.5\n-2.5\n"
             ")\n;\n")
    ruta = _escribir(tmp_path / "p2", texto)
    assert np.allclose(leer_campo_escalar(ruta), [1.5, -2.5])


def test_centros_celda_malla_dos_cubos(tmp_path):
    """Dos cubos unidad pegados dan centros (0.5,0.5,0.5) y (1.5,0.5,0.5)."""
    poly = tmp_path / "constant" / "polyMesh"
    poly.mkdir(parents=True)
    puntos = [(x, y, z) for x in (0, 1, 2) for y in (0, 1) for z in (0, 1)]
    # Vértices: 12 puntos; caras de los dos cubos (6 por cubo, 2 internas
    # compartidas contadas una vez en owner: 10 caras en total).
    texto_p = ("FoamFile { object points; }\n12\n(\n"
               + "\n".join("(%.1f %.1f %.1f)" % p for p in puntos)
               + "\n)\n;\n")
    (poly / "points").write_text(texto_p)
    # Caras: la interna (x=1) va PRIMERO (orden OpenFOAM: internas
    # primero) y su vecina es el cubo 1; el resto son de frontera.
    caras = [
        [4, 5, 7, 6],  # cara interna x=1 (owner 0, neighbour 1)
        [0, 2, 3, 1], [0, 1, 5, 4], [2, 6, 7, 3],  # x=0, y=0, y=1
        [0, 4, 6, 2], [1, 3, 7, 5],  # z=0, z=1 del cubo 0
        [8, 10, 11, 9],  # x=2 (cubo 1)
        [4, 8, 9, 5], [6, 10, 11, 7],  # y=0, y=1 del cubo 1
        [4, 8, 10, 6], [5, 9, 11, 7],  # z=0, z=1 del cubo 1
    ]
    texto_f = ("FoamFile { object faces; }\n%d\n(\n" % len(caras)
               + "\n".join("%d(%s)" % (len(c), " ".join(map(str, c)))
                           for c in caras) + "\n)\n;\n")
    (poly / "faces").write_text(texto_f)
    owner = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1]
    texto_o = ("FoamFile { object owner; }\n%d\n(\n" % len(owner)
               + "\n".join(map(str, owner)) + "\n)\n;\n")
    (poly / "owner").write_text(texto_o)
    texto_n = "FoamFile { object neighbour; }\n1\n(\n1\n)\n;\n"
    (poly / "neighbour").write_text(texto_n)
    centros = centros_celda(tmp_path)
    assert centros.shape == (2, 3)
    assert np.allclose(centros[0], [0.5, 0.5, 0.5], atol=0.05)
    assert np.allclose(centros[1], [1.5, 0.5, 0.5], atol=0.05)


def test_leer_force_coeffs_cabecera(tmp_path):
    """El .dat se lee por nombres de columna, no por posición."""
    texto = ("# Time Cl Cd Cm\n"
             "1 0.50 0.010 0.02\n2 0.52 0.011 0.03\n3 0.51 0.012 0.02\n")
    ruta = _escribir(tmp_path / "forceCoeffs.dat", texto)
    t, col = leer_force_coeffs(ruta)
    assert list(t) == [1, 2, 3]
    assert np.allclose(col["Cd"], [0.01, 0.011, 0.012])
    resumen = resumir_serie(t, col["Cl"])
    assert abs(resumen["media"] - 0.51) < 1e-9


def test_leer_force_coeffs_con_metadatos(tmp_path):
    """El .dat real trae metadatos `#` antes de la cabecera Time."""
    texto = ("# Force coefficients\n"
             "# liftDir     : (0 1 0)\n"
             "# magUInf     : 10\n"
             "# Aref        : 0.01\n"
             "# Time        \tCm            \tCd            \tCl            \tCl(f)         \tCl(r)         \n"
             "1 0.02 0.010 0.50 0.30 0.20\n"
             "2 0.03 0.011 0.52 0.31 0.21\n")
    ruta = _escribir(tmp_path / "forceCoeffs.dat", texto)
    t, col = leer_force_coeffs(ruta)
    assert list(t) == [1, 2]
    assert np.allclose(col["Cl"], [0.5, 0.52])
    assert np.allclose(col["Cd"], [0.01, 0.011])


def _caso_sintetico(tmp_path, clave, cd_media, n_iter=1200,
                    convergio=True):
    """Crea un caso sintético con forceCoeffs.dat y log.foamRun.

    Parámetros: tmp_path, clave (orientación), cd_media (Cd constante
    de la serie), n_iter (filas), convergio (si el log dice que el
    SIMPLE convergió). Devuelve el Path del caso.
    """
    caso = tmp_path / clave
    ruta = caso / "postProcessing" / "forceCoeffs" / "0"
    ruta.mkdir(parents=True)
    filas = "\n".join("%d 0.0 %.4f 0.0" % (i, cd_media)
                      for i in range(1, n_iter + 1))
    (ruta / "forceCoeffs.dat").write_text(
        "# Time Cl Cd Cm\n" + filas + "\n")
    log = ("SIMPLE solution converged in 900 iterations\n"
           if convergio else "iteración 1200 sin converger\n")
    (caso / "log.foamRun").write_text(log)
    return caso


def test_extraer_caso_calcula_f_con_aref_propia(tmp_path):
    """extraer_caso: Cd medio, F con el A_ref de la orientación, convergió."""
    caso = _caso_sintetico(tmp_path, "base-frente", 1.5)
    r = extraer_caso(caso, "base-frente")
    assert abs(r["Cd"]["media"] - 1.5) < 1e-9
    assert abs(r["A_ref_m2"] - 0.01) < 1e-12
    assert abs(r["F_N"] - 1.5 * 0.5 * 1.204 * 100.0 * 0.01) < 1e-9
    assert abs(r["F_por_metro_N_m"] - r["F_N"] / 0.1) < 1e-9
    assert r["convergio"] is True
    assert r["estela_oscilante"] is False
    assert r["n_muestras"] == ULTIMAS_SIMPLE


def test_extraer_caso_marca_estela_oscilante(tmp_path):
    """Si el Cd oscila más del 5 % en la ventana, marca estela oscilante."""
    caso = _caso_sintetico(tmp_path, "punta-arriba", 1.0)
    ruta = (caso / "postProcessing" / "forceCoeffs" / "0"
            / "forceCoeffs.dat")
    filas = "\n".join("%d 0.0 %.4f 0.0" % (i, 1.0 + 0.2 * (i % 2))
                      for i in range(1, 1201))
    ruta.write_text("# Time Cl Cd Cm\n" + filas + "\n")
    r = extraer_caso(caso, "punta-arriba")
    assert r["estela_oscilante"] is True
    assert r["Cd"]["desv"] > 0.05 * r["Cd"]["media"]


def test_leer_convergencia_sin_log(tmp_path):
    """Sin log.foamRun no hay convergencia ni residuo (no inventa nada)."""
    convergio, residuo = leer_convergencia(tmp_path / "inexistente")
    assert convergio is False
    assert residuo is None


def test_muestrear_plano_campo_uniforme():
    """Un campo uniforme (10, 0) muestrea (10, 0) en toda la rejilla."""
    gx, gy = np.meshgrid(XS, YS)
    centros = np.column_stack([gx.ravel(), gy.ravel(),
                               np.full(gx.size, 0.05)])
    vel = np.tile([10.0, 0.0, 0.0], (len(centros), 1))
    U, N = muestrear_plano(centros, vel)
    assert U.shape == (len(YS), len(XS), 2)
    assert U.shape == (61, 201, 2)


def test_muestrear_plano_sin_ceros_con_malla_gruesa():
    """Con celdas de 0,05 m (fondo) ningún nodo queda a cero."""
    gx, gy = np.meshgrid(np.arange(-0.6, 1.41, 0.05),
                         np.arange(-0.3, 0.31, 0.05))
    centros = np.column_stack([gx.ravel(), gy.ravel(),
                               np.full(gx.size, 0.05)])
    vel = np.tile([10.0, 0.0, 0.0], (len(centros), 1))
    U, N = muestrear_plano(centros, vel)
    rapidez = np.linalg.norm(U, axis=2)
    assert np.all(rapidez > 9.9)
    assert np.allclose(U[:, :, 0], 10.0, atol=1e-9)
    assert np.allclose(U[:, :, 1], 0.0, atol=1e-9)
    assert (N > 0).all()


def test_velocidad_bilineal_y_linea_uniforme():
    """En un campo uniforme la línea va recta aguas abajo hasta el borde."""
    xs = np.arange(-0.6, 1.41, 0.01)
    ys = np.arange(-0.3, 0.31, 0.01)
    U = np.zeros((len(ys), len(xs), 2))
    U[:, :, 0] = 10.0
    ux, uy = velocidad_bilineal(xs, ys, U, 0.0, 0.0)
    assert (ux, uy) == (10.0, 0.0)
    linea = integrar_linea(xs, ys, U, -0.55, 0.0)
    assert len(linea) > 100
    assert abs(linea[-1, 0] - 1.4) < 0.05
    assert np.allclose(linea[:, 1], 0.0, atol=1e-9)


def test_linea_se_detiene_en_campo_nulo():
    """En un campo a cero no hay líneas (aire parado)."""
    xs = np.arange(-0.6, 1.41, 0.01)
    ys = np.arange(-0.3, 0.31, 0.01)
    U = np.zeros((len(ys), len(xs), 2))
    assert len(trazar_campo(xs, ys, U)) == 0


def test_rejilla_cubre_dominio_y_resolucion():
    """La rejilla es x [-0,6, 1,4], y [-0,3, 0,3], paso 0,01 m."""
    assert XS[0] == -0.6 and XS[-1] == 1.4
    assert YS[0] == -0.3 and YS[-1] == 0.3
    assert abs(XS[1] - XS[0] - 0.01) < 1e-9
    assert abs(YS[1] - YS[0] - 0.01) < 1e-9


def test_ultimos_tiempos_excluye_cero_y_toma_tres(tmp_path):
    """ultimos_tiempos toma los 3 últimos y excluye el «0» inicial."""
    caso = tmp_path / "caso"
    for t in ("0", "100", "200", "1000", "1100", "1200"):
        _escribir(caso / t / "U", "x")
    assert ultimos_tiempos(caso) == ["1000", "1100", "1200"]
    assert ultimos_tiempos(caso, 1) == ["1200"]
    _escribir(caso / "1300" / "U", "x")
    assert ultimos_tiempos(caso) == ["1100", "1200", "1300"]


def test_muestrear_caso_promedia_ultimos_tres_instantes(tmp_path, monkeypatch):
    """muestrear_caso promedia los 3 últimos instantes, no solo el último.

    Regresión del 2026-12-04: con un solo instante, el ancho de estela
    a x = 0,3 m salía 0,000 m en las cuatro orientaciones porque la
    estela oscila. El campo guardado debe ser la media temporal.
    """
    import muestrear_campo as mc

    caso = tmp_path / "caso"
    for t in ("1000", "1100", "1200"):
        (caso / t).mkdir(parents=True)
        (caso / t / "U").write_text("x")
    gx, gy = np.meshgrid(mc.XS, mc.YS)
    centros = np.column_stack([gx.ravel(), gy.ravel(),
                               np.full(gx.size, 0.05)])
    monkeypatch.setattr(mc, "centros_celda", lambda _caso: centros)
    valores = {"1000": 6.0, "1100": 9.0, "1200": 12.0}

    def leer_falso(ruta):
        """Devuelve un campo uniforme distinto por instante."""
        vel = np.tile([valores[ruta.parent.name], 0.0, 0.0],
                      (len(centros), 1))
        return vel

    monkeypatch.setattr(mc, "leer_campo_vectorial", leer_falso)
    campos = mc.muestrear_caso(caso)
    assert list(campos) == ["media"]
    assert np.allclose(campos["media"][:, :, 0], 9.0)
    assert np.allclose(campos["media"][:, :, 1], 0.0)
