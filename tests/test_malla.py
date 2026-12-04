"""Tests de la malla snappy (openfoam/malla_snappy.py)."""

import re

import numpy as np

from generar_casos import (generar_caso, texto_campo_u, texto_control_dict,
                           texto_functions, texto_fv_solution,
                           texto_momentum_transport)
from malla_snappy import (area_poligono, escribir_stl,
                          texto_block_mesh_fondo,
                          texto_snappy_hex_mesh_dict)
from triangulo import ORIENTACIONES, triangulo_orientado


def test_stl_triangulos_y_solido_cerrado(tmp_path):
    """El STL tiene 2n laterales + 2(n-2) tapas y es un sólido cerrado.

    Cerrado = cada arista pertenece a exactamente 2 triángulos.
    """
    for clave in ORIENTACIONES:
        pol = triangulo_orientado(clave)
        ruta = tmp_path / ("%s.stl" % clave)
        n_tri = escribir_stl(pol, ruta)
        n = len(pol)
        assert n_tri == 2 * n + 2 * (n - 2)
        texto = ruta.read_text()
        assert texto.startswith("solid walls")
        assert texto.rstrip().endswith("endsolid walls")
        # Reconstruye los triángulos desde los vértices y cuenta aristas.
        aristas = {}
        verts = [(float(a), float(b), float(c)) for a, b, c in re.findall(
            r"vertex\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", texto)]
        assert len(verts) == 3 * n_tri
        for i in range(n_tri):
            t = [tuple(np.round(v, 6)) for v in verts[3 * i:3 * i + 3]]
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                clave_arista = tuple(sorted((a, b)))
                aristas[clave_arista] = aristas.get(clave_arista, 0) + 1
        assert all(v == 2 for v in aristas.values())


def test_stl_normales_laterales_hacia_fuera(tmp_path):
    """Las normales de las caras laterales apuntan fuera del triángulo."""
    for clave in ORIENTACIONES:
        pol = triangulo_orientado(clave)
        ruta = tmp_path / ("%s.stl" % clave)
        escribir_stl(pol, ruta)
        texto = ruta.read_text()
        facetas = re.findall(
            r"facet normal\s+([-\d.e+]+)\s+([-\d.e+]+)\s+([-\d.e+]+)\s+"
            r"outer loop\s+vertex\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)",
            texto)
        centro = pol.mean(axis=0)
        for nx, ny, nz, vx, vy, _ in facetas:
            if abs(float(nz)) < 0.5:  # solo caras laterales
                hacia_fuera = np.array([float(vx) - centro[0],
                                        float(vy) - centro[1]])
                normal = np.array([float(nx), float(ny)])
                assert float(normal @ hacia_fuera) > 0


def test_area_poligono_coherente_con_stl():
    """El área del triángulo es L*h/2 = 0,00433 m2 en las cuatro."""
    for clave in ORIENTACIONES:
        pol = triangulo_orientado(clave)
        assert abs(area_poligono(pol) - 0.1 * 0.08660254037844386 / 2.0) < 1e-9


def test_block_mesh_fondo_cartesiano():
    """El fondo es 60x40x1 con parches inlet/outlet/frontAndBack."""
    texto = texto_block_mesh_fondo()
    assert "hex (0 1 2 3 4 5 6 7) (60 40 1)" in texto
    assert "type patch" in texto
    assert "type empty" not in texto  # snappy no admite empty de fondo
    assert "inlet" in texto and "outlet" in texto
    assert "frontAndBack" in texto
    assert "(-1 -1 0)" in texto and "(2 1 0.1)" in texto


def test_surface_features_dict(tmp_path):
    """El dict surfaceFeatures lista walls.stl con includedAngle 150."""
    from malla_snappy import texto_surface_features_dict
    texto = texto_surface_features_dict()
    assert '"walls.stl"' in texto
    assert "includedAngle   150" in texto
    assert "object      surfaceFeaturesDict" in texto


def test_snappy_dict_niveles_y_punto():
    """Fina: superficie 4-5, estela 3, 8 capas; gruesa: 3-4/2/6."""
    fina = texto_snappy_hex_mesh_dict("fina")
    assert "level (4 5)" in fina
    assert "cajaEsquinas" not in fina
    assert "cajaEstela" in fina
    assert "levels ((1.0 3))" in fina
    assert "locationInMesh (-0.5 0 0.05)" in fina
    assert "addLayers       true" in fina
    assert "nSurfaceLayers 8" in fina
    assert 'file        "walls.stl"' in fina
    assert "type        triSurface;" in fina
    gruesa = texto_snappy_hex_mesh_dict("gruesa")
    assert "level (3 4)" in gruesa
    assert "levels ((1.0 2))" in gruesa
    assert "nSurfaceLayers 6" in gruesa


def test_functions_trae_aref_por_orientacion():
    """forceCoeffs usa dragDir (1,0,0), lRef 0,1 y Aref por orientación."""
    base = texto_functions("base-frente")
    assert "liftDir         (0.0000000 1.0000000 0.0000000)" in base
    assert "dragDir         (1.0000000 0.0000000 0.0000000)" in base
    assert "Aref            0.01" in base
    assert "lRef            0.1" in base
    assert "rhoInf          1.204" in base
    assert "magUInf         10" in base
    assert 'libs            ("libforces.so")' in base
    punta = texto_functions("punta-arriba")
    assert "Aref            0.00866025" in punta


def test_control_dict_simple_1200_iter():
    """Las cuatro usan SIMPLE estacionario, 1200 iteraciones."""
    texto = texto_control_dict("base-frente")
    assert "endTime         1200" in texto
    assert "deltaT          1" in texto
    assert "writeInterval   100" in texto
    assert "incompressibleFluid" in texto


def test_fv_solution_trae_p_final_y_relajacion():
    """fvSolution incluye pFinal y relajación U 0,5 (esquinas de 60°)."""
    texto = texto_fv_solution()
    assert "pFinal" in texto
    assert "UFinal" in texto
    assert "kFinal" in texto
    assert "omegaFinal" in texto
    assert "U               0.5" in texto
    assert '"(k|omega)"     0.5' in texto
    assert "p               0.3" in texto


def test_momentum_transport_sst_en_las_cuatro():
    """Las cuatro orientaciones usan RAS k-omega SST (mismo modelo)."""
    texto = texto_momentum_transport()
    assert "simulationType RAS" in texto
    assert "kOmegaSST" in texto


def test_campo_u_corriente_libre_diez():
    """0/U es corriente libre 10 m/s en +x con freestreamVelocity."""
    texto = texto_campo_u()
    assert "freestreamVelocity" in texto
    assert "(10.000000 0 0)" in texto
    assert "noSlip" in texto


def test_generar_caso_gruesa_no_toca_caso_fino(tmp_path):
    """Generar la gruesa no mueve ni borra el caso fino ya resuelto.

    Regresión del 2026-12-04: generar_caso con nivel gruesa generaba
    en runs/<clave> y movía la carpeta, trasplantando la malla, los
    tiempos y el post-proceso del caso fino a runs/gruesa-<clave>.
    La gruesa debe escribirse directamente en su carpeta y el fino
    debe quedar intacto.
    """
    raiz = tmp_path / "runs"
    fino = raiz / "base-frente"
    (fino / "constant" / "polyMesh").mkdir(parents=True)
    (fino / "constant" / "polyMesh" / "boundary").write_text("fino")
    (fino / "1200").mkdir(parents=True)
    (fino / "1200" / "U").write_text("fino")
    (fino / "postProcessing" / "forceCoeffs" / "0").mkdir(parents=True)
    (fino / "postProcessing" / "forceCoeffs" / "0"
     / "forceCoeffs.dat").write_text("fino")
    caso, _n_tri = generar_caso("base-frente", raiz, "gruesa")
    assert caso == raiz / "gruesa-base-frente"
    assert (fino / "constant" / "polyMesh" / "boundary").read_text() == "fino"
    assert (fino / "1200" / "U").read_text() == "fino"
    assert (fino / "postProcessing" / "forceCoeffs" / "0"
            / "forceCoeffs.dat").read_text() == "fino"
    assert (caso / "constant" / "triSurface" / "walls.stl").exists()
    assert "level (3 4);" in (caso / "system"
                              / "snappyHexMeshDict").read_text()
