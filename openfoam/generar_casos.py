"""Genera los cuatro casos OpenFOAM 13 de triangulo-arrastre.

    Para cada orientación de openfoam/triangulo.py escribe un caso
    completo en runs/<clave>/ con:

    - Malla snappyHexMesh 2D (openfoam/malla_snappy.py): fondo
      cartesiano 60x40x1 (0,05 m), STL del triángulo extruido,
      refinamiento de superficie nivel 4-5, caja de estela nivel 3,
      8 capas prismáticas.
    - 0/{U,p,k,omega,nut}, constant/{momentumTransport,physicalProperties},
      system/{controlDict,fvSchemes,fvSolution}: solver incompressibleFluid
      de OpenFOAM 13 lanzado con foamRun; k-omega SST en las cuatro
      orientaciones (MISMO modelo, MISMA velocidad, MISMO dominio y
      MISMA densidad de malla en las cuatro); funciones forceCoeffs y
      forces (rhoInf 1,204, Aref por orientación, lRef 0,1 m).
    - SIMPLE estacionario, 1200 iteraciones, escritura cada 100. La
      estela del triángulo desprende vórtices y el estacionario puede
      no converger del todo: las fuerzas se promedian en las últimas
      200 iteraciones y la oscilación se documenta (véase
      scripts/extraer_fuerzas.py y docs/modelo.md §6).

    Uso: python3 openfoam/generar_casos.py [--salida runs]
         [--nivel fina|gruesa] [--solo CLAVE]

    Supuestos y límites:
    - Con 8 capas prismáticas (primera capa ~0,0002 m, y+ ~10) y
      nutUSpaldingWallFunction (ley de Spalding, válida en todo el
      rango de y+).
    - La relajación de U y (k|omega) es 0,5 (no 0,7): las esquinas
      vivas de 60° del triángulo hacen el SIMPLE más delicado que en
      los perfiles NACA; con 0,7 el arranque era más brusco.
    - El nivel «gruesa» escribe los casos en runs/gruesa-<clave>/ para
      la sensibilidad de malla (el caso fino vive en runs/<clave>/).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from malla_snappy import generar_malla
from triangulo import (K_INICIAL, LADO, NUT_INICIAL, OMEGA_INICIAL,
                       ORIENTACIONES, RHO, U_INF, area_referencia,
                       direcciones_fuerza)

N_ITERACIONES = 1200  # iteraciones SIMPLE por caso
VENTANA_PROMEDIO = 200  # últimas iteraciones para promediar fuerzas

CABECERA = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\\\    /   O peration     | Website:  https://openfoam.org
    \\\\  /     A nd           | Version:  13
     \\\\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
"""


def _dict_cabecera(clase, objeto, ubicacion):
    """Devuelve la cabecera FoamFile de un diccionario OpenFOAM.

    Parámetros: clase (p. ej. 'volVectorField'), objeto (nombre del
    archivo) y ubicacion ('0', 'constant' o 'system').
    Devuelve la cadena de cabecera con el formato estándar.
    """
    return (CABECERA + "FoamFile\n{\n    format      ascii;\n"
            "    class       %s;\n    location    \"%s\";\n"
            "    object      %s;\n}\n// * * * * * * * * * * * * * * * * * * * "
            "* * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * "
            "* * * * * * * * * //\n\n" % (clase, ubicacion, objeto))


def _campo(nombre, clase, dimensiones, interno, bordes):
    """Devuelve el texto de un campo inicial 0/<nombre>.

    Parámetros: nombre, clase, dimensiones (cadena de 7 enteros),
    interno (valor del internalField) y bordes (dict parche -> texto de
    la condición de contorno). Devuelve el contenido completo.
    """
    texto = _dict_cabecera(clase, nombre, "0")
    texto += "dimensions      %s;\n\n" % dimensiones
    texto += "internalField   uniform %s;\n\n" % interno
    texto += "boundaryField\n{\n"
    for parche, condicion in bordes.items():
        texto += "    %s\n    {\n%s    }\n\n" % (parche, condicion)
    texto += "}\n\n// ************************************************************************* //\n"
    return texto


def texto_campo_u():
    """Devuelve el texto de 0/U (corriente libre 10 m/s en +x)."""
    cond = ("        type            freestreamVelocity;\n"
            "        freestreamValue $internalField;\n")
    bordes = {
        "inlet": cond,
        "outlet": cond,
        "walls": "        type            noSlip;\n",
        "frontAndBack": "        type            empty;\n",
    }
    return _campo("U", "volVectorField", "[0 1 -1 0 0 0 0]",
                  "(%.6f 0 0)" % U_INF, bordes)


def texto_campo_p():
    """Devuelve el texto de 0/p (presión cinemática, uniforme 0)."""
    cond = ("        type            freestreamPressure;\n"
            "        freestreamValue $internalField;\n")
    bordes = {
        "inlet": cond,
        "outlet": cond,
        "walls": "        type            zeroGradient;\n",
        "frontAndBack": "        type            empty;\n",
    }
    return _campo("p", "volScalarField", "[0 2 -2 0 0 0 0]", "0", bordes)


def texto_campo_k():
    """Devuelve el texto de 0/k (k-omega SST, k de entrada 0,00375)."""
    bordes = {
        "inlet": "        type            fixedValue;\n        value           $internalField;\n",
        "outlet": ("        type            inletOutlet;\n"
                   "        inletValue      $internalField;\n"
                   "        value           $internalField;\n"),
        "walls": ("        type            kqRWallFunction;\n"
                  "        value           uniform 1e-10;\n"),
        "frontAndBack": "        type            empty;\n",
    }
    return _campo("k", "volScalarField", "[0 2 -2 0 0 0 0]",
                  "%.6g" % K_INICIAL, bordes)


def texto_campo_omega():
    """Devuelve el texto de 0/omega (omega de entrada 16,3 1/s)."""
    bordes = {
        "inlet": "        type            fixedValue;\n        value           $internalField;\n",
        "outlet": ("        type            inletOutlet;\n"
                   "        inletValue      $internalField;\n"
                   "        value           $internalField;\n"),
        "walls": ("        type            omegaWallFunction;\n"
                  "        value           $internalField;\n"),
        "frontAndBack": "        type            empty;\n",
    }
    return _campo("omega", "volScalarField", "[0 0 -1 0 0 0 0]",
                  "%.6g" % OMEGA_INICIAL, bordes)


def texto_campo_nut():
    """Devuelve el texto de 0/nut (nut de entrada 0,00023 m2/s)."""
    bordes = {
        "inlet": "        type            fixedValue;\n        value           $internalField;\n",
        "outlet": ("        type            inletOutlet;\n"
                   "        inletValue      $internalField;\n"
                   "        value           $internalField;\n"),
        "walls": ("        type            nutUSpaldingWallFunction;\n"
                  "        value           uniform 0;\n"),
        "frontAndBack": "        type            empty;\n",
    }
    return _campo("nut", "volScalarField", "[0 2 -1 0 0 0 0]",
                  "%.6g" % NUT_INICIAL, bordes)


def texto_momentum_transport():
    """Devuelve constant/momentumTransport (RAS k-omega SST)."""
    texto = _dict_cabecera("dictionary", "momentumTransport", "constant")
    texto += ("simulationType RAS;\n\nRAS\n{\n"
              "    model           kOmegaSST;\n\n"
              "    turbulence      on;\n\n"
              "    printCoeffs     on;\n}\n\n"
              "// ************************************************************************* //\n")
    return texto


def texto_physical_properties():
    """Devuelve constant/physicalProperties (rho 1,204, nu 1,516e-5)."""
    texto = _dict_cabecera("dictionary", "physicalProperties", "constant")
    texto += ("viscosityModel  constant;\n\n"
              "rho             [1 -3 0 0 0 0 0] %.6g;\n\n"
              "nu              [0 2 -1 0 0 0 0] %.6g;\n\n"
              "// ************************************************************************* //\n"
              % (RHO, 1.516e-5))
    return texto


def texto_functions(clave):
    """Devuelve el bloque functions (forces + forceCoeffs) del controlDict.

    Parámetros: clave (una de ORIENTACIONES). Usa rhoInf 1,204 kg/m3,
    Aref de esa orientación (área frontal proyectada por envergadura),
    lRef 0,1 m, CofR en el centroide (0, 0, 0) y las direcciones de
    sustentación/resistencia del flujo horizontal.
    Devuelve la cadena del subdiccionario.
    """
    lift, drag = direcciones_fuerza()
    fmt = lambda d: "(%.7f %.7f %.7f)" % d
    return ("""functions
{
    forces
    {
        type            forces;
        libs            ("libforces.so");
        patches         (walls);
        rho             rhoInf;
        rhoInf          %.6g;
        CofR            (0 0 0);
    }

    forceCoeffs
    {
        type            forceCoeffs;
        libs            ("libforces.so");
        patches         (walls);
        rho             rhoInf;
        rhoInf          %.6g;
        CofR            (0 0 0);
        liftDir         %s;
        dragDir         %s;
        pitchAxis       (0 0 1);
        magUInf         %.6g;
        lRef            %.6g;
        Aref            %.6g;
    }
}
""" % (RHO, RHO, fmt(lift), fmt(drag), U_INF, LADO,
       area_referencia(clave)))


def texto_control_dict(clave):
    """Devuelve system/controlDict (SIMPLE, 1200 iteraciones).

    Parámetros: clave (una de ORIENTACIONES, para su Aref en
    forceCoeffs). SIMPLE estacionario, escritura cada 100
    iteraciones. Devuelve el texto.
    """
    texto = _dict_cabecera("dictionary", "controlDict", "system")
    texto += ("solver          incompressibleFluid;\n\n"
              "startFrom       startTime;\n\nstartTime       0;\n\n"
              "stopAt          endTime;\n\nendTime         %d;\n\n"
              "deltaT          1;\n\n"
              "writeControl    timeStep;\n\nwriteInterval   100;\n\n"
              "purgeWrite      0;\n\nwriteFormat     ascii;\n\n"
              "writePrecision  6;\n\nwriteCompression off;\n\n"
              "timeFormat      general;\n\ntimePrecision   6;\n\n"
              "runTimeModifiable true;\n\n" % N_ITERACIONES)
    texto += texto_functions(clave)
    texto += "\n// ************************************************************************* //\n"
    return texto


def texto_fv_schemes():
    """Devuelve system/fvSchemes (steadyState).

    Esquemas de segundo orden (linearUpwind + corrected), válidos con
    la malla snappy ortogonal. Incluye div(div(phi,U)) para poder
    inicializar con potentialFoam.
    """
    texto = _dict_cabecera("dictionary", "fvSchemes", "system")
    texto += """ddtSchemes
{
    default         steadyState;
}

gradSchemes
{
    default         Gauss linear;
}

divSchemes
{
    default         none;
    div(phi,U)      bounded Gauss linearUpwind grad(U);
    div(phi,k)      bounded Gauss upwind;
    div(phi,omega)  bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
    div(div(phi,U)) Gauss linear;
}

laplacianSchemes
{
    default         Gauss linear corrected;
}

interpolationSchemes
{
    default         linear;
}

snGradSchemes
{
    default         corrected;
}

wallDist
{
    method          meshWave;
}

// ************************************************************************* //
"""
    return texto


def texto_fv_solution():
    """Devuelve system/fvSolution (SIMPLE con control de residuos 1e-5).

    Incluye el solver Phi para potentialFoam y pFinal (SIMPLE lo
    ignora). La relajación de U y (k|omega) es 0,5: las esquinas vivas
    de 60° hacen el SIMPLE más delicado que en los perfiles NACA.
    """
    texto = _dict_cabecera("dictionary", "fvSolution", "system")
    texto += """solvers
{
    p
    {
        solver          GAMG;
        tolerance       1e-06;
        relTol          0.1;
        smoother        GaussSeidel;
    }

    Phi
    {
        solver          GAMG;
        tolerance       1e-06;
        relTol          0.1;
        smoother        GaussSeidel;
    }

    pFinal
    {
        $p;
        relTol          0;
    }

    U
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         2;
        tolerance       1e-08;
        relTol          0.1;
    }

    UFinal
    {
        $U;
        relTol          0;
    }

    k
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         2;
        tolerance       1e-08;
        relTol          0.1;
    }

    kFinal
    {
        $k;
        relTol          0;
    }

    omega
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         2;
        tolerance       1e-08;
        relTol          0.1;
    }

    omegaFinal
    {
        $omega;
        relTol          0;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 1;
    pRefCell        0;
    pRefValue       0;

    residualControl
    {
        p               1e-5;
        U               1e-5;
        "(k|omega)"     1e-5;
    }
}

relaxationFactors
{
    fields
    {
        p               0.3;
    }
    equations
    {
        U               0.5;
        "(k|omega)"     0.5;
    }
}

"""
    texto += "\n// ************************************************************************* //\n"
    return texto


def generar_caso(clave, raiz, nivel="fina"):
    """Genera el caso completo de una orientación bajo raiz/<carpeta>/.

    Parámetros: clave (una de ORIENTACIONES), raiz (Path del directorio
    de casos), nivel («fina»: carpeta <clave>; «gruesa»: carpeta
    «gruesa-<clave>»). Devuelve el Path del caso creado. Escribe la
    malla snappy (STL + diccionarios) y los diccionarios
    0/constant/system. Sobrescribe los diccionarios si ya existen; no
    borra directorios de tiempo ni la malla generada.
    """
    carpeta = clave if nivel == "fina" else "gruesa-%s" % clave
    # La gruesa se genera directamente en su carpeta: la versión
    # anterior la generaba en runs/<clave> y la movía, y ese traslado
    # se llevaba también la malla, los tiempos y el post-proceso de un
    # caso fino ya resuelto (2026-12-04: la «gruesa» de base-frente
    # resultó ser la malla fina trasplantada, 147.696 celdas).
    caso, n_tri = generar_malla(clave, raiz, nivel, carpeta=carpeta)
    (caso / "0").mkdir(parents=True, exist_ok=True)
    (caso / "constant").mkdir(parents=True, exist_ok=True)
    (caso / "0" / "U").write_text(texto_campo_u())
    (caso / "0" / "p").write_text(texto_campo_p())
    (caso / "0" / "k").write_text(texto_campo_k())
    (caso / "0" / "omega").write_text(texto_campo_omega())
    (caso / "0" / "nut").write_text(texto_campo_nut())
    (caso / "constant" / "momentumTransport").write_text(
        texto_momentum_transport())
    (caso / "constant" / "physicalProperties").write_text(
        texto_physical_properties())
    (caso / "system" / "controlDict").write_text(
        texto_control_dict(clave))
    (caso / "system" / "fvSchemes").write_text(texto_fv_schemes())
    (caso / "system" / "fvSolution").write_text(texto_fv_solution())
    return caso, n_tri


def main():
    """Genera los cuatro casos y resume el tipo de solver en stdout.

    Parámetros: --salida (directorio de casos, por defecto runs junto
    a este archivo), --nivel (fina o gruesa), --solo (una orientación).
    Devuelve 0 si todo se escribió bien.
    """
    parser = argparse.ArgumentParser(description="Genera los casos OpenFOAM")
    parser.add_argument("--salida", type=Path, default=None)
    parser.add_argument("--nivel", choices=("fina", "gruesa"), default="fina")
    parser.add_argument("--solo", choices=tuple(ORIENTACIONES), default=None)
    args = parser.parse_args()
    raiz_proyecto = Path(__file__).resolve().parents[1]
    salida = args.salida or (raiz_proyecto / "runs")
    claves = [args.solo] if args.solo else list(ORIENTACIONES)
    for clave in claves:
        caso, n_tri = generar_caso(clave, salida, args.nivel)
        info = ORIENTACIONES[clave]
        print("caso %s (%s, %s): %s [SIMPLE, %d triángulos STL, "
              "Aref=%.6g m2]" % (clave, info["nombre"], args.nivel, caso,
                                 n_tri, area_referencia(clave)))
    print("Re = %.4g (U=%.6g m/s, L=%.6g m, nu=%.6g m2/s)"
          % (U_INF * LADO / 1.516e-5, U_INF, LADO, 1.516e-5))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
