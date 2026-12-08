# SPEC — Triángulo de arrastre v1.1.0 (RE-RENDER, esqueleto maestro)

## Contexto

Re-render de `triangulo-arrastre` v1.0.0 a v1.1.0. La v1.0.0 NO
cumple el esqueleto maestro (guía de marca §2.3): dura 49 s, abre
con portada estática de 3 s («EL MISMO TRIÁNGULO, 4 FORMAS DE
FRENAR EL AIRE», sin simulación), no tiene fragmento de código a
mitad del vídeo y la tarjeta final es solo texto, no el diseño
vino único. La simulación OpenFOAM y los números medidos NO
cambian. El texto de publicación se conserva tal cual.
**Agendado sáb 26 dic 2026 19:00 CST en las 5 redes.**

Repo: `/home/rixuko/triangulo-arrastre` (rama `dev`, remoto
`origin` Gitea `fpena/triangulo-arrastre`). OpenFOAM 13.
Entorno Magi: el venv del proyecto según README (pygame, numpy,
pytest). Música CC0: `render/video_pygame.py` la toma hoy de
`/home/rixuko/volumen-cilindricas/assets/heroic-age.mp3`
(ruta ajena frágil): copiar `heroic-age.mp3` a `assets/` dentro
de este repo y usar esa copia. Logo v2:
`/home/rixuko/logotipo-horizontal-v2-blanco.png`.

## PROHIBIDO re-correr el CFD

Las cuatro orientaciones YA están simuladas y medidas (malla fina
147.696 celdas en base-frente; convergencia documentada en
`docs/`). **NO se regeneran los casos ni se relanzan las
corridas.** El re-render es SOLO un re-corte del vídeo a partir
de los campos y las fuerzas que ya existen (`resultados/`,
`runs/`).

## Entrega

- Vídeo: `out/triangulo-arrastre-9x16-v110.mp4`, **45,0 s exactos**,
  1080×1920, 30 fps, h264, **con pista de audio real**
  (música CC0, sin voz genérica, sin narración).
- Español en pantalla, unidades SI (m/s, N, m²), **una cifra por
  plano**.
- Sin leyenda de crédito al autor original en el vídeo.
- Toda función nueva o tocada lleva comentario/docstring en español.
- Tests en verde (pytest del proyecto).
- Commit en `dev` + push a `origin/dev`. Informe con HEAD, tests,
  md5 del vídeo y números medidos.

## Esqueleto maestro (45 s, guía §2.3)

Capas fijas: logo v2 (gráfico, no solo texto) en cabecera desde el
fotograma 0 junto a `REOX LAB`; pastilla «Simulado con OpenFOAM»
bajo la cabecera (y ≈ 130–200); simulación a cuadro completo 9:16,
paneles grandes, sin aire vacío; música CC0; zonas seguras libres.
Crédito de herramienta fijo: «Modelado con OpenFOAM» visible
(regla 2026-12-03; la v1.0.0 ya lo llevaba en cabecera: mantenerlo
en la pastilla bajo la cabecera, nunca en la franja inferior).

1. **0–3 s — Gancho:** los cuatro campos de velocidad YA en
   movimiento desde el fotograma 0 (el aire frenando contra el
   triángulo en las 4 orientaciones, con las líneas de corriente
   animadas), con la pregunta en grande encima (1 línea):
   «¿Cuál frena más el aire?». Cero código. Nada de portada
   estática. (La v1.0.0 abría con el título 3 s: ahora el título
   va encima de la simulación en movimiento, no en negro.)
2. **3–10 s — Referencia:** el mismo triángulo, la misma
   velocidad (U = 10 m/s), cuatro orientaciones; se señala la
   región de interés (la estela detrás del triángulo) y la
   condición que se va a variar (la orientación).
3. **10–20 s — Cambio:** se cambia la orientación con el mismo
   encuadre y la misma escala de color (rapidez en m/s, 0–15);
   se ve cómo cambia la estela.
4. **20–24 s — Núcleo técnico:** sobre la simulación, fragmento
   FIJO de 1–6 líneas clave, letra grande. En CFD son líneas
   clave del diccionario + malla + parámetros reales (guía §2.3):
   usar líneas reales del caso OpenFOAM (p. ej. el solver,
   la malla fina de 147.696 celdas en base-frente, U = 10 m/s)
   y mostrar la malla. El archivo completo queda en el repo y
   enlazado en la descripción.
5. **24–36 s — Contraste:** las cuatro orientaciones con la
   misma escala de color; se señala dónde divergen (la estela
   más ancha y el Cd más alto en base plana de frente).
6. **36–42 s — Veredicto:** se responde la pregunta inicial con
   los números MEDIDOS (tabla por orientación): la base plana de
   frente frena más, F = 1,16 N, un 83 % más que el vértice de
   frente (0,64 N). El Cd no se compara a ciegas: cada
   orientación tiene su propia área frontal (A_ref).
7. **42–45 s — Tarjeta final (3 s, diseño único):** fondo vino
   `#80001E`, «¡Suscríbete!» en dorado, lema «Ciencia y tecnología
   sin humo» en blanco, `@reoxlab` en dorado. Solo al final
   (la v1.0.0 cierra con texto: ahora el diseño vino único).

## Números (NO cambian; U = 10 m/s, losa de 0,1 m)

| Orientación | A_ref (m²) | Cd | F (N) | Estela (m) |
|---|---:|---:|---:|---:|
| 1 Base plana de frente | 0,01000 | 1,9317 ± 0,0449 | 1,1629 | 0,80 |
| 2 Punta arriba | 0,00866 | 1,6911 | 0,8816 | 0,70 |
| 3 Punta abajo | 0,00866 | 1,687 | 0,88 | — |
| 4 Vértice de frente | 0,01000 | 1,0583 ± 0,0160 | 0,6371 | 0,90 |

Ranking por fuerza: base-frente (1,1629 N) > punta-arriba
(0,8816 N) > punta-abajo (~0,88 N) > vértice (0,6371 N).
Prueba espejo (1 frente a 3): el Cd coincide al 0,24 %.
Re ≈ 6,6×10⁴ según README (verificar contra el valor en
pantalla de la v1.0.0 y usar el del README).

## Qué quitar respecto a v1.0.0

- La portada estática de 0–3 s.
- La duración 49 s (ahora 45,0 s exactos).
- La tarjeta final de solo texto (ahora el diseño vino único).
- La ruta de música ajena (`volumen-cilindricas/...`: ahora
  copia propia en `assets/heroic-age.mp3`).

## Render

Reutilizar `render/video_pygame.py` adaptando duraciones y escenas
al esqueleto de arriba (los campos no cambian). Añadir/actualizar
tests: duración 45,0 s; 1080×1920; 30 fps; pista de audio presente;
primer fotograma con simulación en movimiento (no portada);
tarjeta final solo en los últimos 3 s.

## Verificación antes de entregar

- `ffprobe`: 1080×1920, 30 fps, 45,0 s, pista de audio presente.
- Fotogramas leídos: t≈0 (gancho en movimiento), t≈22 (núcleo
  técnico), t≈39 (veredicto), t≈43,5 (tarjeta).
- `md5sum` del vídeo anotado en el informe.
- `git log --oneline -3` y `git status` limpio tras el push;
  HEAD = origin/dev.
- Crons (SOLO tras verificar): actualizar la ruta del vídeo en sus
  3 crons (IG/Threads, FB/YT, X).
