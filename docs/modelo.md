# Modelo físico — triangulo-arrastre v1.0.0

El mismo triángulo equilátero (L = 0,1 m) en cuatro orientaciones,
simulado con OpenFOAM 13 en Magi. Todo en español y en sistema
métrico. Crédito: **Simulado con OpenFOAM**.

## 1. Geometría

Triángulo equilátero de lado L = 0,1 m, altura h = L·√3/2 =
0,0866 m, área 0,00433 m², centroide en el origen. Losa 2D de 0,1 m
de envergadura en z (véase §8: por qué 0,1 m y no 1 m).

Orientaciones (flujo +x, de izquierda a derecha):

| N.º | Clave | Descripción | Altura frontal | A_ref |
|---|---|---|---|---|
| 1 | punta-arriba | vértice arriba, base horizontal abajo | 0,0866 m | 0,00866 m² |
| 2 | base-frente | base plana vertical enfrentando el flujo, vértice aguas abajo | 0,1 m | 0,01 m² |
| 3 | punta-abajo | vértice abajo, base horizontal arriba | 0,0866 m | 0,00866 m² |
| 4 | vertice-frente | vértice apuntando aguas arriba, base vertical aguas abajo | 0,1 m | 0,01 m² |

Las orientaciones 1 y 3 son imágenes especulares respecto al eje x:
con flujo horizontal deben dar la misma fuerza. Se simulan las dos
para verificarlo, no se supone.

## 2. Condiciones de flujo

Aire a 20 °C: ρ = 1,204 kg/m³, ν = 1,516×10⁻⁵ m²/s. Velocidad de
entrada U = 10 m/s (36 km/h). Re = U·L/ν ≈ 6,6×10⁴ con L = 0,1 m.
Régimen: turbulento con desprendimiento (véase §6).

## 3. Turbulencia

k-omega SST (RAS) en las cuatro orientaciones, mismo modelo, misma
malla, mismas condiciones. Entrada: intensidad Tu 0,5 %,
k = 1,5·(U·Tu)² = 0,00375 m²/s²; escala integral l = 0,007 m
(7 % de L); ω = √k/(Cμ^¼·l) ≈ 16,3 1/s; ν_t = k/ω ≈ 0,00023 m²/s.
Paredes: kqRWallFunction, omegaWallFunction,
nutUSpaldingWallFunction (ley de Spalding, válida en todo el rango
de y+).

## 4. Coeficiente de arrastre y fuerza

Cd = 2F/(ρ·U²·A_ref), con A_ref = área frontal proyectada POR
orientación (tabla §1). La función `forceCoeffs` de OpenFOAM usa
rhoInf = 1,204 kg/m³, lRef = 0,1 m, CofR en el centroide (0, 0, 0),
liftDir (0, 1, 0) y dragDir (1, 0, 0). La fuerza F se calcula como
Cd·½·ρ·U²·A_ref y se reporta en N sobre la losa simulada (0,1 m de
envergadura) y por metro de envergadura (F/0,1 m).

**El ranking es por F, no por Cd**: las A_ref difieren (0,00866 m²
frente a 0,01 m²), así que el Cd no se compara a ciegas. La respuesta
a «¿cuál frena más?» es la fuerza.

## 5. Malla

snappyHexMesh sobre fondo cartesiano 60×40×1 (0,05 m), dominio
x [−1, 2], y [−1, 1], z [0, 0,1] m. El triángulo queda a 1 m (10 L)
de la entrada, a 2 m (20 L) de la salida y a 1 m de los laterales;
el bloqueo máximo es 5 % (0,1 m de altura frontal frente a 2 m de
alto). Refinamiento de superficie nivel 4-5 (celdas ~0,0016 m junto
al triángulo, unas 60 por lado), caja de estela x [0, 1,2],
y [−0,25, 0,25] nivel 3, 8 capas prismáticas (primera capa
~0,0002 m, y+ ~10). Malla fina: ~147.600 celdas. `checkMesh`: 1
chequeo fallido (el de parches `empty`, esperado; véase §8),
no-ortogonalidad máxima 64,6, asimetría máxima 0,93.

Primer intento descartado: una caja de refinamiento de nivel 6
alrededor del triángulo disparó el conteo a 1.171.528 celdas (el
refinamiento snappy es isotrópico y multiplica también en z),
con 1.059 celdas de volumen negativo y 5 chequeos fallidos. Se
eliminó la caja; el refinamiento de superficie ya resuelve las
esquinas.

## 6. Solver y convergencia

SIMPLE estacionario, solver `incompressibleFluid`, 1200 iteraciones,
escritura cada 100, control de residuos 1e-5 (p, U, k, ω),
relajación p 0,3, U 0,5, (k|ω) 0,5 (0,5 y no 0,7: las esquinas vivas
de 60° hacen el SIMPLE más delicado que en los perfiles NACA).
Esquemas de segundo orden (linearUpwind + corrected).

El triángulo desprende vórtices y el estacionario puede no cumplir
el control de residuos en 1200 iteraciones. Criterio adoptado: las
fuerzas se promedian en las últimas 200 iteraciones y se reportan
con su desviación típica; si el log no dice «SIMPLE solution
converged» o la desviación del Cd supera el 5 % de la media, el
valor se marca como **promedio de ventana (estela oscilante)**, no
como convergido. No se inventa convergencia.

Ninguno de los cuatro casos cumplió el control de residuos (1e-5)
en las 1200 iteraciones: el SIMPLE estacionario no converge con la
estela oscilante. Los valores son promedios de las últimas 200
iteraciones (ventana de fuerzas), con residuo final de p entre
0,0032 y 0,0043:

| Orientación | Residuo final de p | Cd desv. / media | Estela oscilante |
|---|---|---|---|
| Punta arriba | 0,0036 | 8,9 % | sí |
| Base plana de frente | 0,0043 | 2,3 % | no (Cd estable, p sin converger) |
| Punta abajo | 0,0036 | 8,8 % | sí |
| Vértice de frente | 0,0032 | 1,5 % | no (Cd estable, p sin converger) |

En punta-arriba y punta-abajo el Cd oscila (desviación típica del
8-9 % de la media): es el desprendimiento alternado de vórtices,
que en una geometría asimétrica arriba/abajo se traduce además en
un Cl grande (±1,67). En base-frente y vértice-frente el Cd es
estable dentro de la ventana (1,5-2,3 %), pero el residuo de p no
bajó de 1e-5, así que también se reportan como promedio de ventana.
El muestreo del campo usa la media temporal de los 3 últimos
instantes escritos (1000, 1100, 1200), la misma ventana que las
fuerzas (véase §10).

## 7. Sensibilidad de malla

Dos niveles en base-frente: fina (superficie 4-5, estela 3, 8 capas)
frente a gruesa (superficie 3-4, estela 2, 6 capas). Variación de
Cd y de F:

| Malla | Celdas | Cd | F (N) |
|---|---|---|---|
| Fina | 147.696 | 1,9317 | 1,1629 |
| Gruesa | 24.042 | 1,9777 | 1,1906 |
| **Variación** | 6,1× menos celdas | **+2,4 %** | **+2,4 %** |

Con 6 veces menos celdas el Cd y la F suben solo un 2,4 %: el
resultado fino es robusto frente a la resolución de malla.

Incidencia 2026-12-04: la primera corrida gruesa se descartó
porque `generar_casos.py` movía la malla gruesa generada sobre la
carpeta del caso fino y se llevaba sus tiempos, sus logs y su
post-proceso ya resueltos (el directorio `runs/gruesa-base-frente`
resultó ser la malla fina trasplantada, 147.696 celdas). Se corrigió
(`generar_malla` escribe la gruesa directa en su carpeta, sin
`shutil.move`), se añadió la prueba de regresión
`test_generar_caso_gruesa_no_toca_caso_fino` y se re-corrió la
sensibilidad desde cero: la gruesa real tiene 24.042 celdas y los
valores de arriba son los de esa corrida limpia.

## 8. Losa cuasi-3D y límites

- snappyHexMesh refina isotrópicamente, así que la malla tiene
  varias capas en z (no es 2D limpia: `checkMesh` falla 1 chequeo,
  el de parches `empty`). El flujo se mantiene 2D por simetría y las
  fuerzas, integradas en la envergadura de 0,1 m con el A_ref de
  cada orientación, dan los coeficientes por unidad de envergadura.
  Una luz de 1 m multiplicaba por 10 las celdas sin aportar nada al
  flujo 2D; la fuerza escala con la luz y el Cd no.
- Las capas prismáticas terminan en las esquinas vivas de 60°
  (featureAngle 60): ahí snappy no crece capas y la pared queda con
  la celda cortada. El arrastre del triángulo es de presión por
  separación forzada en esas esquinas, así que el efecto es menor.
- **Cd con sesgo común.** El k-omega SST con funciones de pared
  puede sobrepredecir el Cd (k espurio en el punto de remanso, como
  en perfiles-aerodinamicos, donde el Cd de los NACA salió ~7 veces
  el de la literatura). El sesgo es común a las cuatro orientaciones
  (mismo modelo, misma malla, mismas condiciones), así que el
  ranking por F es robusto aunque los valores absolutos sean cotas
  superiores. Por eso el vídeo ordena por F y muestra el Cd junto a
  su A_ref.

## 9. Resultados

U = 10 m/s, Re ≈ 6,6×10⁴, losa de 0,1 m. Medias de las últimas 200
iteraciones SIMPLE (ventana), con desviación típica:

| Orientación | A_ref (m²) | Cd | Cl | F (N) | F/m (N/m) |
|---|---|---|---|---|---|
| Punta arriba | 0,00866 | 1,6911 ± 0,1499 | −1,6703 ± 0,4921 | 0,8816 | 8,816 |
| Base plana de frente | 0,01000 | 1,9317 ± 0,0449 | −0,0769 ± 0,6739 | 1,1629 | 11,629 |
| Punta abajo | 0,00866 | 1,6871 ± 0,1489 | +1,6694 ± 0,4868 | 0,8796 | 8,796 |
| Vértice de frente | 0,01000 | 1,0583 ± 0,0160 | −0,0089 ± 0,0479 | 0,6371 | 6,371 |

Ranking por F: **base-frente > punta-arriba > punta-abajo >
vértice-frente**. La base plana de frente frena un 83 % más que la
vértice de frente (1,1629 N frente a 0,6371 N); punta-arriba y
punta-abajo difieren solo un 0,2 %.

El Cl grande de las puntas es físico: el triángulo con la punta
arriba (o abajo) es asimétrico arriba/abajo y la sustentación no se
cancela; su signo se invierte al espejar (prueba espejo: |Cl| 1,6703
frente a 1,6694, diferencia 0,05 %; Cd 1,6911 frente a 1,6871,
diferencia 0,24 %). En base-frente y vértice-frente el Cl medio es
casi cero, como exige su simetría arriba/abajo (el de base-frente
tiene desviación típica grande, 0,67, por la estela oscilante).

## 10. Anchos de estela

El ancho de la estela se mide en el campo muestreado, en el corte
x = 0,3 m (3 L aguas abajo del centroide): la franja donde la
rapidez cae por debajo de la mitad de la corriente libre (5 m/s).
Es la medida que usa el zoom comparativo del vídeo (estela más ancha
frente a la más estrecha).

| Orientación | Ancho de estela a x = 0,3 m |
|---|---|
| Base plana de frente | 0,120 m |
| Vértice de frente | 0,090 m |
| Punta arriba | 0,070 m |
| Punta abajo | 0,070 m |

La más ancha es la de la base-frente (la que más frena) y la más
estrecha la de las puntas (0,070 m en las dos, como exige la simetría
espejo). La medida se hace sobre el **campo medio temporal** (media
de los instantes 1000, 1100 y 1200): con un solo instante, la
estela oscilante dejaba el ancho en 0,000 m en las cuatro
orientaciones (a x = 0,3 m la rapidez mínima era 5,2-6,5 m/s, justo
por encima del umbral de 5 m/s), y el zoom comparativo no decía
nada. El promediado temporal es la misma ventana que el promedio de
fuerzas; `muestrear_campo.py` lo documenta y
`test_muestrear_caso_promedia_ultimos_tres_instantes` lo cubre.
