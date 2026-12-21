# Evaluación de búsqueda — 2026-12-21 (peso de las palabras 0.3)

Generado por `uv run python -m evaluation.eval_retrieval` (etapa 6). No editar a mano.

- Corpus: 12 leyes de Infoleg, 418 fragmentos.
- Preguntas: 71 con respuesta y 11 sin respuesta.
- Un resultado es relevante si es el documento esperado y sus páginas incluyen la página esperada.
- Latencia: búsqueda completa (incluye calcular el embedding de la pregunta), en la PC de desarrollo.

| Modo | recall@5 | recall@10 | MRR | en contexto | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| text | 0.592 | 0.718 | 0.407 | 0.408 | 6 | 8 |
| vector (bge-m3) | 0.915 | 0.986 | 0.773 | 0.845 | 43 | 45 |
| hybrid (bge-m3) | 0.901 | 0.972 | 0.762 | 0.817 | 49 | 51 |

«En contexto»: preguntas cuyo fragmento correcto llega al modelo (de los primeros 8 resultados, los que entran en RAG_CONTEXT_TOKENS). Si no llega, el chat responde «no encontré evidencia» aunque el documento tenga la respuesta.

Por tipo de pregunta (recall@5 / MRR):

| Modo | keywords | natural |
|---|---|---|
| text | 0.500 / 0.388 | 0.603 / 0.410 |
| vector (bge-m3) | 0.875 / 0.641 | 0.921 / 0.790 |
| hybrid (bge-m3) | 0.875 / 0.750 | 0.905 / 0.763 |

`natural`: preguntas en lenguaje cotidiano. `keywords`: términos exactos o números de artículo, como también se busca.

Puntaje del primer resultado (mediana), con y sin respuesta en el corpus. En modo vector es la similitud coseno; en texto, el rango de PostgreSQL; en híbrido, el puntaje propio del método que trajo ese fragmento. Sirve para elegir el umbral de «no encontré» de la etapa 7:

| Modo | con respuesta | sin respuesta |
|---|---|---|
| text | 0.6667 | 0.4444 |
| vector (bge-m3) | 0.6366 | 0.489 |
| hybrid (bge-m3) | 0.6224 | 0.4589 |

Preguntas fuera del top 5 por modo:

- **text**: q002, q004, q005, q010, q011, q013, q014, q019, q026, q027, q028, q029, q033, q035, q037, q040, q042, q050, q053, q055, q056, q059, q072, q074, q076, q077, q080, q081, q082
- **vector (bge-m3)**: q013, q014, q027, q035, q054, q075
- **hybrid (bge-m3)**: q010, q013, q014, q027, q054, q056, q075
