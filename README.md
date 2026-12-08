# Triángulo-arrastre — Reox Lab

El mismo triángulo equilátero en 4 orientaciones, simulado con
OpenFOAM 13 en Magi. ¿Cuál frena más el aire? El vídeo muestra las
cuatro a la vez, apiladas, con líneas de corriente sobre el campo de
velocidad, y cierra con la respuesta medida: el ranking por fuerza de
arrastre.

**Simulado con OpenFOAM** (OpenFOAM 13, solver `incompressibleFluid`,
k-omega SST). Solo OpenFOAM: no se usó Python/Numba para la
simulación (Python solo postprocesa y renderiza el vídeo).

## Condiciones (iguales para las cuatro)

| Parámetro | Valor |
|---|---|
| Velocidad de entrada U | 10 m/s (36 km/h) |
| Lado del triángulo L | 0,1 m |
| Envergadura (losa 2D) | 0,1 m |
| Aire a 20 °C: ρ = 1,204 kg/m³, ν = 1,516×10⁻⁵ m²/s | |
| Reynolds Re = U·L/ν | ≈ 6,6×10⁴ |
| Turbulencia de entrada | Tu 0,5 % (k = 0,00375 m²/s², ω = 16,3 1/s) |
| Área de referencia A_ref | por orientación (véase abajo) |
| Longitud de referencia lRef | 0,1 m |
| Centro de momentos CofR | centroide (0, 0, 0) m |

## Orientaciones (flujo de izquierda a derecha)

| N.º | Orientación | Presenta al flujo | Altura frontal | A_ref |
|---|---|---|---|---|
| 1 | Punta arriba | vértice arriba, base abajo | 0,0866 m | 0,00866 m² |
| 2 | Base plana de frente | base plana vertical | 0,1 m | 0,01 m² |
| 3 | Punta abajo | vértice abajo, base arriba | 0,0866 m | 0,00866 m² |
| 4 | Vértice de frente | vértice aguas arriba | 0,1 m | 0,01 m² |

Las orientaciones 1 y 3 son imágenes especulares: deben dar la
misma fuerza (simetría). Se simulan las dos para verificarlo.

## Resultados

| Orientación | Cd | F (N) | F/m (N/m) | Ventana |
|---|---|---|---|---|
| 1 Punta arriba | 1,6911 ± 0,1499 | 0,8816 | 8,816 | últimas 200 iter. |
| 2 Base plana de frente | 1,9317 ± 0,0449 | 1,1629 | 11,629 | últimas 200 iter. |
| 3 Punta abajo | 1,6871 ± 0,1489 | 0,8796 | 8,796 | últimas 200 iter. |
| 4 Vértice de frente | 1,0583 ± 0,0160 | 0,6371 | 6,371 | últimas 200 iter. |

Prueba espejo (1 frente a 3): el Cd coincide al 0,24 % (1,6911 frente
a 1,6871) y la fuerza al 0,23 % (0,8816 N frente a 0,8796 N); el Cl
cambia de signo como debe (−1,6703 frente a +1,6694). La simetría
espejo se cumple. Anchos de estela a x = 0,3 m (campo medio, véase
`docs/modelo.md` §10): base-frente 0,120 m, vértice-frente 0,090 m,
punta-arriba 0,070 m y punta-abajo 0,070 m.

Cd y F medios: últimas 200 iteraciones SIMPLE. Método de fuerzas:
función `forceCoeffs` de OpenFOAM sobre el parche `walls` (presión +
viscosa), con `rhoInf` = 1,204 kg/m³. F es la fuerza sobre la losa
simulada (0,1 m de envergadura); F/m es por metro de envergadura.
Detalle completo en `docs/modelo.md`.

## Veredicto

**La base plana de frente frena más: F = 1,16 N**, un 83 % más que
la vértice de frente (0,64 N). El ranking completo por fuerza es:
base-frente (1,1629 N) > punta-arriba (0,8816 N) > punta-abajo
(0,8796 N) > vértice-frente (0,6371 N). Punta-arriba y punta-abajo
frenan prácticamente lo mismo (0,2 % de diferencia), como exige la
simetría espejo. La estela más ancha es también la de la base-frente
(0,120 m a x = 0,3 m) y la más estrecha la de las puntas (0,070 m).

Ranking por **fuerza F** (mayor = frena más). El Cd NO se compara a
ciegas: cada orientación tiene su propia área frontal (A_ref), así que
el ranking de «cuál frena más» es por fuerza.

## Sensibilidad de malla

En base-frente: malla fina (147.696 celdas) Cd 1,9317, F 1,1629 N;
malla gruesa (24.042 celdas) Cd 1,9777, F 1,1906 N. **Variación
+2,4 %** en Cd y en F (6 veces menos celdas): el resultado fino es
robusto frente a la resolución de malla.

Malla fina (superficie 4-5, estela 3, 8 capas) frente a malla gruesa
(superficie 3-4, estela 2, 6 capas) en base-frente: variación de Cd
y de F documentada en `docs/modelo.md` §7 y en
`resultados/fuerzas.txt`.

## Límites conocidos (honestos)

- **Estela oscilante.** El triángulo desprende vórtices y el SIMPLE
  estacionario puede no cumplir el control de residuos (1e-5) en las
  1200 iteraciones. En ese caso los valores se reportan como promedio
  de las últimas 200 iteraciones, con su desviación típica, y se
  marcan como «promedio de ventana» (véase `docs/modelo.md` §6).
- **Cd con sesgo común.** El k-omega SST con funciones de pared puede
  sobrepredecir el Cd (k espurio en el punto de remanso, como en
  perfiles-aerodinamicos). El sesgo es común a las cuatro
  orientaciones (mismo modelo, misma malla, mismas condiciones), así
  que el ranking por F es robusto aunque los valores absolutos sean
  cotas superiores.
- **Losa cuasi-3D.** snappyHexMesh refina isotrópicamente, así que la
  malla tiene varias capas en z (no es 2D limpia: `checkMesh` falla 1
  chequeo, el de parches `empty`). El flujo se mantiene 2D por
  simetría y las fuerzas, integradas en la envergadura de 0,1 m con
  el A_ref de cada orientación, dan los coeficientes por unidad de
  envergadura.
- **Primera malla descartada.** El primer intento llevaba una caja de
  refinamiento de nivel 6 alrededor del triángulo: 1.171.528 celdas,
  1.059 de volumen negativo y 5 chequeos fallidos. Se eliminó la caja;
  la malla final tiene ~147.600 celdas y 1 chequeo fallido (el de
  `empty`, esperado).

## Vídeo

`out/triangulo-arrastre-9x16-v110.mp4` — 1080×1920, 30 fps, 45,0 s, con
música («Heroic Age» de Kevin MacLeod, CC-BY 3.0, copia local en
`assets/heroic-age.mp3`). Estructura según el esqueleto maestro (guía
de marca §2.3): cabecera fija con `logo-v2.png` y pastilla «Simulado
con OpenFOAM»; 0–3 s gancho animado desde el fotograma 0 («¿Cuál frena
más el aire?»); 3–10 s referencia (`U = 10 m/s`, foco en la estela);
10–20 s cambio de orientación con mismo encuadre, escala `0–15 m/s` y
perfil de rapidez en `x = 0,3 m`; 20–24 s núcleo técnico (malla
snappyHexMesh de 147.696 celdas y líneas reales del caso OpenFOAM);
24–36 s contraste de las 4 orientaciones; 36–42 s veredicto con la
tabla medida; 42–45 s tarjeta final única en fondo vino (`#80001E`,
«¡Suscríbete!», «Ciencia y tecnología sin humo», `@reoxlab`).

## Reproducir

```bash
./Allrun            # las 4 orientaciones, 2 procesos, nice 19
./Allrun gruesa     # malla gruesa de base-frente (sensibilidad)
./Allrun punta-arriba 2   # una orientación, 2 procesos
```

Tests: `/home/rixuko/venvs/reoxlab-render/bin/python -m pytest tests/ -q`
(51 tests: geometría, malla, post-proceso y vídeo).

## Referencia

Reel original: Cienciaenbites, facebook.com/reel/1700534908470345
(«¿Cuál frena más el aire?», 7 s, sin números). Nuestro vídeo da la
respuesta con números propios, medidos con OpenFOAM.
