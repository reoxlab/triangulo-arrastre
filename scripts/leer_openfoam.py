"""Lectura mínima de mallas y campos OpenFOAM 13 (ascii) en Python.

    Lee constant/polyMesh/{points,faces,owner,neighbour} y los campos
    0/U, <tiempo>/U, <tiempo>/p en formato ascii, y calcula los centros
    de celda como el promedio de sus vértices. Lo usan
    scripts/muestrear_campo.py y scripts/extraer_fuerzas.py.

    Uso: from leer_openfoam import centros_celda, leer_campo_vectorial

    Supuestos y límites:
    - Solo formato ascii (writeFormat ascii en controlDict) y campos
      `nonuniform List<...>`; un campo `uniform` devuelve una sola fila.
    - Los centros son el promedio de los vértices de la celda (no el
      centroide volumétrico exacto): error del orden de media celda,
      suficiente para muestrear el campo en una rejilla regular.
    - Las listas OpenFOAM cierran con `)` en una línea y `;` en la
      siguiente; el lector busca el `)` a solas, no `);` en la misma
      línea (así escribe OpenFOAM 13 los campos no uniformes).
"""

import re
from pathlib import Path

import numpy as np


def _leer_lista_numeros(ruta, marca):
    """Devuelve el array de la lista numérica que sigue a `marca`.

    Parámetros: ruta (Path del archivo), marca (texto que precede a la
    lista, p. ej. 'internalField'). Busca `marca ... N (` y lee hasta
    la línea que es solo `)`. Devuelve un array 1D de flotantes.
    """
    lineas = Path(ruta).read_text().splitlines()
    ini = next(k for k, l in enumerate(lineas) if marca in l)
    abre = next(k for k in range(ini, len(lineas))
                if lineas[k].strip() == "(")
    cierra = next(k for k in range(abre, len(lineas))
                  if lineas[k].strip() == ")")
    texto = " ".join(lineas[abre + 1:cierra])
    return np.fromstring(re.sub(r"[()]", " ", texto), sep=" ")


def leer_campo_vectorial(ruta):
    """Devuelve el array (n, 3) del internalField de un campo vectorial.

    Parámetros: ruta (Path al archivo del campo). Soporta
    `nonuniform List<vector>` y `uniform (x y z)`. Devuelve None si no
    encuentra el campo.
    """
    texto = Path(ruta).read_text()
    if "nonuniform List<vector>" in texto:
        vals = _leer_lista_numeros(ruta, "internalField")
        return vals.reshape(-1, 3)
    m = re.search(r"internalField\s+uniform\s*\(([^)]*)\)", texto)
    if m:
        return np.fromstring(m.group(1), sep=" ").reshape(1, 3)
    return None


def leer_campo_escalar(ruta):
    """Devuelve el array (n,) del internalField de un campo escalar.

    Parámetros: ruta (Path al archivo del campo). Como
    leer_campo_vectorial pero para `List<scalar>` o escalar uniforme.
    """
    texto = Path(ruta).read_text()
    if "nonuniform List<scalar>" in texto:
        return _leer_lista_numeros(ruta, "internalField")
    m = re.search(r"internalField\s+uniform\s+([-\d.e+]+)", texto)
    if m:
        return np.array([float(m.group(1))])
    return None


def leer_puntos(ruta):
    """Devuelve los vértices (n, 3) de constant/polyMesh/points."""
    return _leer_lista_numeros(ruta, "points").reshape(-1, 3)


def leer_caras(ruta):
    """Devuelve la lista de caras de constant/polyMesh/faces.

    Parámetros: ruta (Path a faces). Cada cara es un array de índices
    de vértice. Devuelve una lista de arrays de enteros.
    """
    lineas = Path(ruta).read_text().splitlines()
    ini = next(k for k, l in enumerate(lineas) if "faces" in l)
    abre = next(k for k in range(ini, len(lineas))
                if lineas[k].strip() == "(")
    cierra = next(k for k in range(abre, len(lineas))
                  if lineas[k].strip() == ")")
    caras = []
    for linea in lineas[abre + 1:cierra]:
        nums = re.findall(r"\d+", linea)
        if nums:
            caras.append(np.array([int(v) for v in nums[1:]], dtype=int))
    return caras


def leer_owner(ruta):
    """Devuelve el array owner (nCaras,) de constant/polyMesh/owner."""
    return _leer_lista_numeros(ruta, "owner").astype(int)


def leer_neighbour(ruta):
    """Devuelve el array neighbour (nCarasInternas,) de polyMesh/neighbour."""
    return _leer_lista_numeros(ruta, "neighbour").astype(int)


def centros_celda(caso):
    """Devuelve los centros de celda (n, 3) del caso dado.

    Parámetros: caso (Path del caso). Lee points, faces, owner y
    neighbour de constant/polyMesh y promedia los vértices ÚNICOS de
    cada celda (cada cara aporta sus vértices a su propietaria y, si es
    interna, también a su vecina: una celda rodeada de índices menores
    no tiene caras propias y quedaría vacía solo con owner).
    (Promediar los centros de cara sesga el centro hacia las caras
    grandes: en dos cubos pegados daba x = 1.6 en vez de 1.5.)
    Devuelve un array (nCeldas, 3) en metros.
    """
    poly = Path(caso) / "constant" / "polyMesh"
    puntos = leer_puntos(poly / "points")
    caras = leer_caras(poly / "faces")
    owner = leer_owner(poly / "owner")
    neighbour = leer_neighbour(poly / "neighbour")
    n_celdas = int(max(owner.max(), neighbour.max())) + 1
    vertices = [set() for _ in range(n_celdas)]
    for k, (cara, celda) in enumerate(zip(caras, owner)):
        vertices[int(celda)].update(int(v) for v in cara)
        if k < len(neighbour):
            vertices[int(neighbour[k])].update(int(v) for v in cara)
    centros = np.zeros((n_celdas, 3))
    for celda, verts in enumerate(vertices):
        centros[celda] = puntos[sorted(verts)].mean(axis=0)
    return centros
