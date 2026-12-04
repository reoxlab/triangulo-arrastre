"""Extrae Cd y F de las cuatro orientaciones a partir de forceCoeffs.dat.

    Lee runs/<clave>/postProcessing/forceCoeffs/0/forceCoeffs.dat
    (función forceCoeffs de OpenFOAM, Aref por orientación, lRef 0,1 m,
    rhoInf 1,204 kg/m3) y promedia las últimas 200 iteraciones SIMPLE.

    Criterio de convergencia: el SIMPLE se detiene por residuos
    (1e-5) o al llegar a las 1200 iteraciones. La estela del triángulo
    desprende vórtices y el estacionario puede no converger del todo:
    si el log dice que no convergió, o la desviación típica del Cd en
    la ventana supera el 5 % de la media, el valor se reporta como
    PROMEDIO DE VENTANA (estela oscilante), no como convergido. La
    fuerza F se calcula como Cd * 0,5 * rho * U^2 * A_ref con el A_ref
    de cada orientación; el ranking de «cuál frena más» es por F, no
    por Cd (las A_ref difieren: 0,00866 m2 en punta-arriba/abajo y
    0,01 m2 en base-frente/vértice-frente).

    Uso: python3 scripts/extraer_fuerzas.py [runs] [resultados]

    Escribe resultados/fuerzas.json y resultados/fuerzas.txt (tabla en
    español, unidades SI) e imprime la tabla por stdout.

    Supuestos y límites:
    - Las columnas se leen de la cabecera `# Time Cl Cd Cm ...` del
      .dat, no de posiciones fijas (el formato varía con la versión).
    - La sensibilidad de malla compara runs/base-frente (fina) con
      runs/gruesa-base-frente (gruesa) si existe; si no existe, se
      reporta como pendiente.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "openfoam"))
from triangulo import (ENVERGADURA, ORIENTACIONES, RHO, U_INF,  # noqa: E402
                       area_referencia, fuerza_desde_cd)

ORIENTACIONES_ORDEN = ["punta-arriba", "base-frente", "punta-abajo",
                       "vertice-frente"]
ULTIMAS_SIMPLE = 200  # iteraciones finales para promediar en SIMPLE
UMBRAL_OSCILACION = 0.05  # desv/media del Cd que marca estela oscilante


def leer_force_coeffs(ruta):
    """Devuelve (tiempos, columnas) del forceCoeffs.dat dado.

    Parámetros: ruta (Path al .dat). Lee la cabecera `# ...` para los
    nombres de columna y las filas numéricas. Devuelve (t, dict
    nombre -> array). Las filas con `#` se ignoran.
    """
    lineas = Path(ruta).read_text().splitlines()
    cabecera = None
    filas = []
    for linea in lineas:
        if linea.startswith("#"):
            # La cabecera de columnas es la línea `# Time Cm Cd Cl ...`
            # (la última línea `#` antes de los datos); las primeras
            # líneas `#` son metadatos (liftDir, magUInf, Aref...).
            tokens = linea.lstrip("#").split()
            if tokens and tokens[0] == "Time":
                cabecera = tokens
        elif linea.strip():
            filas.append([float(v) for v in linea.split()])
    datos = np.array(filas)
    columnas = {nombre: datos[:, k]
                for k, nombre in enumerate(cabecera)}
    return datos[:, 0], columnas


def resumir_serie(tiempo, valores):
    """Devuelve media, desviación típica, mínimo y máximo de una serie.

    Parámetros: tiempo (array, ignorado salvo para documentar),
    valores (array). Devuelve un dict con media, desv, min y max.
    """
    return {"media": float(np.mean(valores)),
            "desv": float(np.std(valores)),
            "min": float(np.min(valores)),
            "max": float(np.max(valores)),
            "n": int(len(valores))}


def leer_convergencia(caso):
    """Devuelve (convergio, residuo_final_p) del log.foamRun del caso.

    Parámetros: caso (Path del caso). Busca «SIMPLE solution converged
    in N iterations» en log.foamRun; si no aparece, el SIMPLE llegó a
    las 1200 iteraciones sin cumplir el control de residuos. Devuelve
    (bool, flotante o None): el residuo final de p es el último
    «Solving for p» del log, si se encuentra.
    """
    log = caso / "log.foamRun"
    convergio = False
    residuo_p = None
    if not log.exists():
        return convergio, residuo_p
    texto = log.read_text(errors="ignore")
    if re.search(r"SIMPLE solution converged in \d+ iterations", texto):
        convergio = True
    valores = re.findall(r"Solving for p, Initial residual = ([0-9.e+-]+)",
                         texto)
    if valores:
        residuo_p = float(valores[-1])
    return convergio, residuo_p


def extraer_caso(caso, clave):
    """Extrae el resumen de Cl/Cd/F de un caso.

    Parámetros: caso (Path del caso), clave (orientación, para su
    A_ref). Devuelve un dict con clave, tiempo final, Cl y Cd
    resumidos en las últimas 200 iteraciones, F en N (losa de 0,1 m
    y por metro de envergadura), convergencia y si la ventana es un
    promedio por estela oscilante. Lanza FileNotFoundError si no hay
    forceCoeffs.dat.
    """
    ruta = (caso / "postProcessing" / "forceCoeffs" / "0"
            / "forceCoeffs.dat")
    tiempo, col = leer_force_coeffs(ruta)
    mascara = np.zeros(len(tiempo), dtype=bool)
    mascara[-ULTIMAS_SIMPLE:] = True
    ventana = "últimas %d iteraciones" % ULTIMAS_SIMPLE
    cd = resumir_serie(tiempo[mascara], col["Cd"][mascara])
    cl = resumir_serie(tiempo[mascara], col["Cl"][mascara])
    convergio, residuo_p = leer_convergencia(caso)
    oscilante = (cd["desv"] > UMBRAL_OSCILACION * abs(cd["media"])
                 if cd["media"] != 0 else False)
    f_media = fuerza_desde_cd(cd["media"], clave)
    return {"orientacion": clave,
            "nombre": ORIENTACIONES[clave]["nombre"],
            "A_ref_m2": area_referencia(clave),
            "transitorio": False,
            "tiempo_final": float(tiempo[-1]),
            "n_muestras": int(mascara.sum()),
            "ventana": ventana,
            "convergio": bool(convergio),
            "residuo_final_p": residuo_p,
            "estela_oscilante": bool(oscilante),
            "Cl": cl,
            "Cd": cd,
            "F_N": f_media,
            "F_por_metro_N_m": f_media / ENVERGADURA}


def main():
    """Extrae las cuatro orientaciones, ordena por F y escribe los resultados.

    El ranking es por fuerza F (mayor = frena más): el Cd no se
    compara a ciegas porque las A_ref difieren entre orientaciones.
    La sensibilidad de malla compara base-frente fina y gruesa.
    """
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("runs")
    salida = (Path(sys.argv[2]) if len(sys.argv) > 2
              else Path("resultados"))
    salida.mkdir(parents=True, exist_ok=True)
    resumenes = {}
    for clave in ORIENTACIONES_ORDEN:
        resumenes[clave] = extraer_caso(raiz / clave, clave)
    ranking = sorted(ORIENTACIONES_ORDEN,
                     key=lambda c: resumenes[c]["F_N"], reverse=True)
    resultado = {"orientaciones": resumenes,
                 "ranking_por_F": ranking,
                 "ranking_por_Cd": sorted(
                     ORIENTACIONES_ORDEN,
                     key=lambda c: resumenes[c]["Cd"]["media"],
                     reverse=True)}
    # Sensibilidad de malla (base-frente fina frente a gruesa).
    gruesa = raiz / "gruesa-base-frente"
    if (gruesa / "postProcessing" / "forceCoeffs" / "0"
            / "forceCoeffs.dat").exists():
        g = extraer_caso(gruesa, "base-frente")
        resultado["sensibilidad_malla"] = {
            "orientacion": "base-frente",
            "Cd_fina": resumenes["base-frente"]["Cd"]["media"],
            "Cd_gruesa": g["Cd"]["media"],
            "variacion_Cd_pct": 100.0 * (g["Cd"]["media"]
                                         - resumenes["base-frente"]["Cd"]["media"])
            / resumenes["base-frente"]["Cd"]["media"],
            "F_fina_N": resumenes["base-frente"]["F_N"],
            "F_gruesa_N": g["F_N"],
            "variacion_F_pct": 100.0 * (g["F_N"]
                                        - resumenes["base-frente"]["F_N"])
            / resumenes["base-frente"]["F_N"],
        }
    else:
        resultado["sensibilidad_malla"] = None
    (salida / "fuerzas.json").write_text(
        json.dumps(resultado, indent=2, ensure_ascii=False))
    lineas = ["Cd y F (OpenFOAM 13, k-omega SST, U = 10 m/s, Re = 6,6e4,",
              "losa de 0,1 m de envergadura; F por metro = F / 0,1 m)",
              "",
              "%-15s %8s %8s %8s %8s %8s %s"
              % ("orientación", "A_ref", "Cd", "Cd desv", "F (N)",
                 "F/m (N/m)", "ventana")]
    for clave in ORIENTACIONES_ORDEN:
        r = resumenes[clave]
        marca = "" if r["convergio"] and not r["estela_oscilante"] \
            else " (promedio de ventana)"
        lineas.append("%-15s %8.5f %8.4f %8.4f %8.4f %8.3f %s%s"
                      % (clave, r["A_ref_m2"], r["Cd"]["media"],
                         r["Cd"]["desv"], r["F_N"], r["F_por_metro_N_m"],
                         r["ventana"], marca))
    lineas += ["",
               "Ranking por fuerza F (mayor = frena más): "
               + " > ".join(ranking),
               "Ranking por Cd (no comparable a ciegas: A_ref difiere): "
               + " > ".join(resultado["ranking_por_Cd"])]
    if resultado["sensibilidad_malla"]:
        s = resultado["sensibilidad_malla"]
        lineas.append("Sensibilidad de malla (base-frente): Cd fina %.4f, "
                      "gruesa %.4f (variación %+.1f %%); F fina %.4f N, "
                      "gruesa %.4f N (variación %+.1f %%)"
                      % (s["Cd_fina"], s["Cd_gruesa"],
                         s["variacion_Cd_pct"], s["F_fina_N"],
                         s["F_gruesa_N"], s["variacion_F_pct"]))
    else:
        lineas.append("Sensibilidad de malla: pendiente (falta la "
                      "corrida gruesa de base-frente).")
    texto = "\n".join(lineas) + "\n"
    (salida / "fuerzas.txt").write_text(texto)
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
