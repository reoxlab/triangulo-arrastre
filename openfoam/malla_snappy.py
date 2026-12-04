"""Malla snappyHexMesh 2D para las cuatro orientaciones del triángulo.

    snappyHexMesh corta el triángulo de una malla cartesiana de fondo:
    las celdas son hexágonos ortogonales por construcción y el
    triángulo queda como parche `walls`.

    El flujo por orientación es: blockMesh (fondo) -> surfaceFeatures
    (aristas vivas, utilidad OF13 que sustituye a surfaceFeatureExtract)
    -> snappyHexMesh (castellated + snap + capas prismáticas sobre
    `walls`; funciones de pared de Spalding) -> convertir
    delante/detrás a `empty` (la malla tiene una celda en z).

    Uso: python3 openfoam/malla_snappy.py [--salida runs]
         [--nivel fina|gruesa]

    Supuestos y límites:
    - La malla de fondo es un rectángulo x [-1, 2], y [-1, 1],
      z [0, 0,1] con 60x40x1 celdas (0,05 m). El triángulo (L = 0,1 m)
      queda a 1 m (10 L) de la entrada, a 2 m (20 L) de la salida y a
      1 m de los laterales: el bloqueo es bajo (altura frontal máxima
      0,1 m frente a 2 m de alto: 5 %).
    - Dos niveles de malla (sensibilidad, véase docs/modelo.md §7):
      fina (superficie 4-5, estela 3, 8 capas) y
      gruesa (superficie 3-4, estela 2, 6 capas).
      La fina deja celdas de ~0,0016 m junto al triángulo (unas 60
      celdas por lado). No hay caja de esquinas: el refinamiento de
      superficie ya resuelve las esquinas, y una caja de nivel 6
      disparaba el conteo (el refinamiento snappy es isotrópico y
      multiplica también en z) y dejaba 1.059 celdas de volumen
      negativo en el primer intento.
    - El STL es la extrusión del polígono del triángulo (convexo: la
      triangulación de las tapas es un abanico) de z = -1 a z = 2, más
      allá del dominio z [0, 0,1], para que las tapas no contaminen los
      planos delantero/trasero (véase la nota sobre STL_Z_MIN/Z_MAX).
    - El punto locationInMesh (-0,5, 0, 0,05) está en el fluido, aguas
      arriba del triángulo.
    - Envergadura (luz en z) de 0,1 m: snappy refina isotrópicamente y
      una luz de 1 m multiplicaba por 10 las celdas sin aportar nada
      al flujo 2D. Aref = altura frontal x 0,1 m (los coeficientes no
      dependen de la luz: la fuerza escala con ella).
    - Las capas prismáticas terminan en las esquinas vivas de 60°
      (featureAngle 60): ahí snappy no crece capas y la pared queda
      con la celda cortada; el arrastre del triángulo es de presión
      por separación forzada en esas esquinas, así que el efecto es
      menor (véase docs/modelo.md §8).
"""

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from triangulo import ORIENTACIONES, triangulo_orientado

# Malla de fondo (metros y celdas).
X_MIN, X_MAX = -1.0, 2.0
Y_MIN, Y_MAX = -1.0, 1.0
Z_MIN, Z_MAX = 0.0, 0.1
NX, NY = 60, 40

# Extrusión del STL: más allá del dominio en z para que las tapas
# queden fuera de la malla de fondo. Si las tapas cayeran en z = 0 y
# z = 0,1, snappy las convertiría en caras `walls` sobre los planos
# delantero/trasero y checkMesh fallaría el chequeo 2D («faces on
# empty patches is not divisible by the number of cells»).
STL_Z_MIN, STL_Z_MAX = -1.0, 2.0

# Refinamiento snappy por nivel de malla.
NIVELES = {
    # (superficie mín, superficie máx, estela, capas)
    "fina": (4, 5, 3, 8),
    "gruesa": (3, 4, 2, 6),
}
CAJA_ESTELA = ((0.0, -0.25, -0.5), (1.2, 0.25, 0.6))

CABECERA = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /     A nd           | Version:  13
     \\\\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
"""


def escribir_stl(poligono, ruta):
    """Escribe el STL ascii de la extrusión del polígono dado.

    Parámetros: poligono (array (n, 2) en metros, cerrado o abierto,
    convexo), ruta (Path del .stl). El sólido se llama `walls` para que
    snappyHexMesh cree el parche con ese nombre. Devuelve el número de
    triángulos escritos. Las tapas se triangulan en abanico desde el
    primer vértice (válido porque el triángulo es convexo).
    """
    pol = np.asarray(poligono, dtype=float)
    if np.allclose(pol[0], pol[-1]):
        pol = pol[:-1]
    n = len(pol)
    # El polígono de triangulo.py es horario; el STL necesita antihorario
    # para que las normales laterales apunten hacia fuera del sólido.
    x, y = pol[:, 0], pol[:, 1]
    area_firmada = 0.5 * float(np.dot(x, np.roll(y, -1))
                               - np.dot(y, np.roll(x, -1)))
    if area_firmada < 0:
        pol = pol[::-1].copy()
    triangulos = []

    def tri(a, b, c):
        """Añade un triángulo (3 puntos 3D) a la lista."""
        triangulos.append((tuple(a), tuple(b), tuple(c)))

    def normal(a, b, c):
        """Devuelve la normal unitaria del triángulo (a, b, c)."""
        v1 = np.asarray(b) - np.asarray(a)
        v2 = np.asarray(c) - np.asarray(a)
        nrm = np.cross(v1, v2)
        norma = np.linalg.norm(nrm)
        return tuple(nrm / norma) if norma > 0 else (0.0, 0.0, 0.0)

    for i in range(n):
        j = (i + 1) % n
        p0 = (pol[i][0], pol[i][1], STL_Z_MIN)
        p1 = (pol[j][0], pol[j][1], STL_Z_MIN)
        p2 = (pol[j][0], pol[j][1], STL_Z_MAX)
        p3 = (pol[i][0], pol[i][1], STL_Z_MAX)
        # Cara lateral: el exterior queda a la derecha al recorrer el
        # polígono en sentido antihorario, así que el orden es p0,p1,p2.
        tri(p0, p1, p2)
        tri(p0, p2, p3)
    for i in range(1, n - 1):
        # Tapa inferior (z = STL_Z_MIN, normal -z) y superior (+z).
        abajo = ((pol[0][0], pol[0][1], STL_Z_MIN),
                 (pol[i + 1][0], pol[i + 1][1], STL_Z_MIN),
                 (pol[i][0], pol[i][1], STL_Z_MIN))
        arriba = ((pol[0][0], pol[0][1], STL_Z_MAX),
                  (pol[i][0], pol[i][1], STL_Z_MAX),
                  (pol[i + 1][0], pol[i + 1][1], STL_Z_MAX))
        tri(*abajo)
        tri(*arriba)
    lineas = ["solid walls"]
    for t in triangulos:
        nx, ny, nz = normal(*t)
        lineas.append("  facet normal %.6g %.6g %.6g" % (nx, ny, nz))
        lineas.append("    outer loop")
        for p in t:
            lineas.append("      vertex %.6f %.6f %.6f" % p)
        lineas.append("    endloop")
        lineas.append("  endfacet")
    lineas.append("endsolid walls")
    Path(ruta).write_text("\n".join(lineas) + "\n")
    return len(triangulos)


def area_poligono(poligono):
    """Devuelve el área del polígono por la fórmula de la lazada.

    Parámetros: poligono (array (n, 2) en metros). Devuelve el área en
    m2 (positiva). Se usa en los tests para validar el STL.
    """
    pol = np.asarray(poligono, dtype=float)
    x, y = pol[:, 0], pol[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1))
                           - np.dot(y, np.roll(x, -1))))


def texto_block_mesh_fondo():
    """Devuelve el blockMeshDict de la malla cartesiana de fondo.

    Caja x [-1, 2], y [-1, 1], z [0, 0,1] con 60x40x1 celdas
    (0,05 m). Parches: inlet (oeste + arriba + abajo), outlet (este) y
    frontAndBack (z). Devuelve el texto completo.
    """
    return (CABECERA + """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      blockMeshDict;
}

convertToMeters 1;

vertices
(
    (%(xmin)g %(ymin)g %(zmin)g)
    (%(xmax)g %(ymin)g %(zmin)g)
    (%(xmax)g %(ymax)g %(zmin)g)
    (%(xmin)g %(ymax)g %(zmin)g)
    (%(xmin)g %(ymin)g %(zmax)g)
    (%(xmax)g %(ymin)g %(zmax)g)
    (%(xmax)g %(ymax)g %(zmax)g)
    (%(xmin)g %(ymax)g %(zmax)g)
);

blocks
(
    hex (0 1 2 3 4 5 6 7) (%(nx)d %(ny)d 1) simpleGrading (1 1 1)
);

boundary
(
    inlet
    {
        type patch;
        faces ( (0 3) (0 0) (0 2) );
    }
    outlet
    {
        type patch;
        faces ( (0 1) );
    }
    frontAndBack
    {
        type patch;
        faces ( (0 4) (0 5) );
    }
);

// ************************************************************************* //
""" % {"xmin": X_MIN, "xmax": X_MAX, "ymin": Y_MIN, "ymax": Y_MAX,
       "zmin": Z_MIN, "zmax": Z_MAX, "nx": NX, "ny": NY})


def texto_snappy_hex_mesh_dict(nivel="fina"):
    """Devuelve el system/snappyHexMeshDict del caso.

    Parámetros: nivel («fina» o «gruesa», véase NIVELES). Refinamiento
    de superficie, caja de estela, snap activado y capas prismáticas
    sobre `walls` (funciones de pared de Spalding). La geometría usa el
    formato OF13: `walls { type triSurface; file "walls.stl"; }`.
    Devuelve el texto.
    """
    smin, smax, estela, capas = NIVELES[nivel]
    return (CABECERA + """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      snappyHexMeshDict;
}

castellatedMesh true;
snap            true;
addLayers       true;

geometry
{
    walls
    {
        type        triSurface;
        file        "walls.stl";
    }

    cajaEstela
    {
        type        searchableBox;
        min         (%(exmin)g %(eymin)g %(ezmin)g);
        max         (%(exmax)g %(eymax)g %(ezmax)g);
    }
}

castellatedMeshControls
{
    maxLocalCells 300000;
    maxGlobalCells 600000;
    minRefinementCells 10;
    maxLoadUnbalance 0.10;
    nCellsBetweenLevels 2;

    features
    (
        {
            file "walls.eMesh";
            level 3;
        }
    );

    refinementSurfaces
    {
        walls
        {
            level (%(smin)d %(smax)d);
        }
    }

    resolveFeatureAngle 30;

    refinementRegions
    {
        cajaEstela
        {
            mode inside;
            levels ((1.0 %(wake)d));
        }
    }

    locationInMesh (-0.5 0 0.05);
    allowFreeStandingZoneFaces true;
}

snapControls
{
    nSmoothPatch 3;
    tolerance 2.0;
    nSolveIter 30;
    nRelaxIter 5;
}

addLayersControls
{
    // Grosores relativos al tamaño de la celda sin refinar junto al
    // muro (celda de nivel 4-5: 0,0031-0,0016 m). Con 8 capas y
    // expansión 1,25 la primera capa queda en ~0,0002 m (y+ ~10) y el
    // espesor total cubre la capa límite del triángulo; la función de
    // pared nutUSpaldingWallFunction es válida en todo el rango de y+.
    relativeSizes true;

    layers
    {
        walls
        {
            nSurfaceLayers %(capas)d;
        }
    }

    expansionRatio 1.25;
    finalLayerThickness 0.7;
    minThickness 0.05;
    nGrow 0;
    featureAngle 60;
    slipFeatureAngle 30;
    nRelaxIter 3;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    minMedianAxisAngle 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
    nRelaxedIter 20;
}

meshQualityControls
{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol -1e30;
    minTetQuality -1;
    minTwist 0.01;
    minDeterminant 0.001;
    minFaceWeight 0.05;
    minVolRatio 0.01;
    nSmoothScale 4;
    errorReduction 0.75;
    relaxed
    {
        maxNonOrtho 75;
    }
}

mergeTolerance 1e-6;

// ************************************************************************* //
""" % {"exmin": CAJA_ESTELA[0][0], "eymin": CAJA_ESTELA[0][1],
       "ezmin": CAJA_ESTELA[0][2], "exmax": CAJA_ESTELA[1][0],
       "eymax": CAJA_ESTELA[1][1], "ezmax": CAJA_ESTELA[1][2],
       "smin": smin, "smax": smax, "wake": estela,
       "capas": capas})


def texto_surface_features_dict():
    """Devuelve system/surfaceFeaturesDict (utilidad surfaceFeatures).

    En OpenFOAM 13 surfaceFeatureExtract está obsoleta y la sustituye
    surfaceFeatures, con este dict (surfaces + includedAngle). Escribe
    walls.eMesh, que snappyHexMesh lee para refinar los bordes vivos.
    """
    return (CABECERA + """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      surfaceFeaturesDict;
}

surfaces
(
    "walls.stl"
);

// Extrae un borde vivo cuando el ángulo entre caras < includedAngle
includedAngle   150;

trimFeatures
{
    minElem         10;
}

writeObj        yes;

// ************************************************************************* //
""")


def generar_malla(clave, raiz, nivel="fina", carpeta=None):
    """Genera la malla snappy de la orientación bajo raiz/<carpeta>/.

    Parámetros: clave (una de ORIENTACIONES), raiz (Path del directorio
    de casos), nivel («fina» o «gruesa»), carpeta (nombre de la carpeta
    de destino; por defecto <clave>). Escribe
    constant/triSurface/walls.stl, system/blockMeshDict,
    system/snappyHexMeshDict y system/surfaceFeaturesDict.
    Devuelve (caso, n_triángulos). No ejecuta OpenFOAM (eso lo hace
    Allrun). La carpeta se recibe como parámetro para que la malla
    gruesa se escriba directamente en runs/gruesa-<clave> sin pasar
    por runs/<clave>: moverla después trasplantaría un caso fino ya
    resuelto (malla, tiempos y post-proceso) a la carpeta gruesa.
    """
    pol = triangulo_orientado(clave)
    caso = Path(raiz) / (carpeta or clave)
    (caso / "constant" / "triSurface").mkdir(parents=True, exist_ok=True)
    (caso / "system").mkdir(parents=True, exist_ok=True)
    n_tri = escribir_stl(pol, caso / "constant" / "triSurface" / "walls.stl")
    (caso / "system" / "blockMeshDict").write_text(texto_block_mesh_fondo())
    (caso / "system" / "snappyHexMeshDict").write_text(
        texto_snappy_hex_mesh_dict(nivel))
    (caso / "system" / "surfaceFeaturesDict").write_text(
        texto_surface_features_dict())
    return caso, n_tri


def main():
    """Genera las mallas de las cuatro orientaciones y resume triángulos.

    Parámetros: --salida (directorio de casos, por defecto runs junto
    a este archivo), --nivel (fina o gruesa). Devuelve 0 si todo se
    escribió bien.
    """
    parser = argparse.ArgumentParser(description="Genera las mallas snappy")
    parser.add_argument("--salida", type=Path, default=None)
    parser.add_argument("--nivel", choices=tuple(NIVELES), default="fina")
    args = parser.parse_args()
    raiz_proyecto = Path(__file__).resolve().parents[1]
    salida = args.salida or (raiz_proyecto / "runs")
    for clave in ORIENTACIONES:
        # La gruesa va directa a su carpeta (ver generar_malla): si se
        # escribiera en runs/<clave> pisaría los diccionarios finos.
        carpeta = ("gruesa-%s" % clave) if args.nivel == "gruesa" else None
        caso, n_tri = generar_malla(clave, salida, args.nivel,
                                    carpeta=carpeta)
        print("malla %s (%s): %s (%d triángulos)"
              % (clave, args.nivel, caso, n_tri))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
