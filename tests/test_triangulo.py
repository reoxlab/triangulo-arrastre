"""Tests de la geometría del triángulo (openfoam/triangulo.py)."""

import math

import numpy as np

from triangulo import (ALTURA, ENVERGADURA, LADO, ORIENTACIONES,
                       area_referencia, fuerza_desde_cd, girar_puntos,
                       poligono_cerrado, punto_en_poligono, reynolds,
                       triangulo_orientado, vertices_base)


def test_reynolds_en_rango_declarado():
    """El Reynolds con U=10 m/s y L=0,1 m cae en 1e4-1e5 (~6,6e4)."""
    re = reynolds()
    assert 1e4 < re < 1e5
    assert abs(re - 10.0 * 0.1 / 1.516e-5) < 1.0


def test_lado_y_altura_del_triangulo():
    """Lado 0,1 m y altura L*sqrt(3)/2 ~ 0,0866 m."""
    assert LADO == 0.1
    assert abs(ALTURA - 0.1 * math.sqrt(3.0) / 2.0) < 1e-12
    assert abs(ALTURA - 0.08660254037844386) < 1e-12


def test_vertices_base_centroide_en_origen():
    """Punta-arriba: vértice superior en (0, 2h/3), centroide en (0,0)."""
    verts = vertices_base()
    assert verts.shape == (3, 2)
    assert np.allclose(verts[0], [0.0, 2.0 * ALTURA / 3.0])
    assert np.allclose(verts[1], [0.05, -ALTURA / 3.0])
    assert np.allclose(verts[2], [-0.05, -ALTURA / 3.0])
    assert np.allclose(verts.mean(axis=0), [0.0, 0.0], atol=1e-12)
    # Los tres lados miden 0,1 m.
    for i in range(3):
        lado = np.linalg.norm(verts[i] - verts[(i + 1) % 3])
        assert abs(lado - 0.1) < 1e-12


def test_las_cuatro_orientaciones_existen():
    """El catálogo tiene 4 orientaciones, numeradas 1-4."""
    assert len(ORIENTACIONES) == 4
    assert sorted(p["numero"] for p in ORIENTACIONES.values()) == [1, 2, 3, 4]
    assert set(ORIENTACIONES) == {"punta-arriba", "base-frente",
                                  "punta-abajo", "vertice-frente"}


def test_orientaciones_alturas_frontales():
    """Punta-arriba/abajo presentan la altura; base/vértice, el lado."""
    for clave in ("punta-arriba", "punta-abajo"):
        pol = triangulo_orientado(clave)
        assert abs(pol[:, 1].max() - pol[:, 1].min() - ALTURA) < 1e-12
    for clave in ("base-frente", "vertice-frente"):
        pol = triangulo_orientado(clave)
        assert abs(pol[:, 1].max() - pol[:, 1].min() - LADO) < 1e-12


def test_base_frente_y_vertice_frente_son_opuestas():
    """Base-frente: base vertical en x=-h/3, vértice en +2h/3.

    Vértice-frente es la misma figura girada 180°: base en +h/3 y
    vértice en -2h/3. Ambas presentan el lado como altura frontal.
    """
    base = triangulo_orientado("base-frente")
    assert np.allclose(sorted(base[:, 0]), [-ALTURA / 3.0,
                                            -ALTURA / 3.0, 2.0 * ALTURA / 3.0])
    assert np.allclose(sorted(base[:, 1]), [-0.05, 0.0, 0.05])
    vertice = triangulo_orientado("vertice-frente")
    assert np.allclose(sorted(vertice[:, 0]),
                       [-2.0 * ALTURA / 3.0, ALTURA / 3.0, ALTURA / 3.0])
    assert np.allclose(sorted(vertice[:, 1]), [-0.05, 0.0, 0.05])


def test_punta_arriba_y_abajo_son_espejos():
    """Punta-abajo es punta-arriba reflejada en y (misma fuerza)."""
    arriba = triangulo_orientado("punta-arriba")
    abajo = triangulo_orientado("punta-abajo")
    assert np.allclose(sorted(map(tuple, arriba)),
                       sorted((x, -y) for x, y in abajo))


def test_area_referencia_por_orientacion():
    """A_ref = altura frontal x 0,1 m de envergadura."""
    assert abs(area_referencia("punta-arriba") - ALTURA * 0.1) < 1e-12
    assert abs(area_referencia("punta-abajo") - ALTURA * 0.1) < 1e-12
    assert abs(area_referencia("base-frente") - 0.1 * 0.1) < 1e-12
    assert abs(area_referencia("vertice-frente") - 0.1 * 0.1) < 1e-12
    assert area_referencia("base-frente") > area_referencia("punta-arriba")


def test_fuerza_desde_cd():
    """F = Cd * 0,5 * rho * U^2 * A_ref; con Cd=1 da 0,5227 N en punta."""
    f = fuerza_desde_cd(1.0, "punta-arriba")
    assert abs(f - 0.5 * 1.204 * 100.0 * ALTURA * 0.1) < 1e-9
    assert abs(f - 0.521347) < 1e-5
    f_base = fuerza_desde_cd(1.0, "base-frente")
    assert abs(f_base - 0.602) < 1e-9
    # A igual Cd, la base-frente empuja más por su mayor A_ref.
    assert f_base > f


def test_giro_conserva_lados_y_centroide():
    """Girar 90° conserva las distancias y deja el centroide en (0,0)."""
    girados = girar_puntos(vertices_base(), 90.0)
    assert np.allclose(girados.mean(axis=0), [0.0, 0.0], atol=1e-12)
    for i in range(3):
        lado = np.linalg.norm(girados[i] - girados[(i + 1) % 3])
        assert abs(lado - 0.1) < 1e-12


def test_poligono_contiene_el_centroide_y_excluye_fuera():
    """El polígono contiene el centroide y no un punto exterior."""
    pol = triangulo_orientado("punta-arriba")
    dentro = punto_en_poligono(np.array([0.0]), np.array([0.0]), pol)
    assert bool(dentro[0])
    fuera = punto_en_poligono(np.array([0.0]), np.array([0.5]), pol)
    assert not bool(fuera[0])
    assert len(pol) == 3


def test_poligono_cerrado_rechaza_menos_de_tres_vertices():
    """Menos de 3 vértices no es un polígono: ValueError."""
    import pytest
    with pytest.raises(ValueError):
        poligono_cerrado(np.array([[0.0, 0.0], [1.0, 0.0]]))


def test_envergadura_unitaria_en_z():
    """La losa 2D tiene 0,1 m de envergadura (documentado en modelo.md)."""
    assert ENVERGADURA == 0.1
