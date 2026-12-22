# Evaluación de búsqueda — 2026-12-21

Generado por `uv run python -m evaluation.eval_retrieval` (etapa 6). No editar a mano.

- Corpus: 12 leyes de Infoleg, 418 fragmentos.
- Preguntas: 71 con respuesta y 11 sin respuesta.
- Un resultado es relevante si es el documento esperado y sus páginas incluyen la página esperada.
- Latencia: búsqueda completa (incluye calcular el embedding de la pregunta), en la PC de desarrollo.

| Modo | recall@5 | recall@10 | MRR | en contexto | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| text | 0.592 | 0.718 | 0.407 | 0.408 | 6 | 8 |
| vector (bge-m3) | 0.915 | 0.986 | 0.773 | 0.845 | 48 | 51 |
| hybrid (bge-m3) | 0.930 | 0.986 | 0.808 | 0.859 | 53 | 57 |
| vector (paraphrase-multilingual) | 0.732 | 0.859 | 0.539 | 0.606 | 56 | 60 |
| hybrid (paraphrase-multilingual) | 0.761 | 0.887 | 0.579 | 0.676 | 62 | 66 |

«En contexto»: preguntas cuyo fragmento correcto llega al modelo (de los primeros 8 resultados, los que entran en RAG_CONTEXT_TOKENS). Si no llega, el chat responde «no encontré evidencia» aunque el documento tenga la respuesta.

Por tipo de pregunta (recall@5 / MRR):

| Modo | keywords | natural |
|---|---|---|
| text | 0.500 / 0.388 | 0.603 / 0.410 |
| vector (bge-m3) | 0.875 / 0.641 | 0.921 / 0.790 |
| hybrid (bge-m3) | 0.875 / 0.830 | 0.937 / 0.805 |
| vector (paraphrase-multilingual) | 0.375 / 0.325 | 0.778 / 0.567 |
| hybrid (paraphrase-multilingual) | 0.375 / 0.346 | 0.810 / 0.609 |

`natural`: preguntas en lenguaje cotidiano. `keywords`: términos exactos o números de artículo, como también se busca.

Puntaje del primer resultado (mediana), con y sin respuesta en el corpus. En modo vector es la similitud coseno; en texto, el rango de PostgreSQL; en híbrido, el puntaje propio del método que trajo ese fragmento. Sirve para elegir el umbral de «no encontré» de la etapa 7:

| Modo | con respuesta | sin respuesta |
|---|---|---|
| text | 0.6667 | 0.4444 |
| vector (bge-m3) | 0.6366 | 0.489 |
| hybrid (bge-m3) | 0.6317 | 0.4785 |
| vector (paraphrase-multilingual) | 0.6584 | 0.51 |
| hybrid (paraphrase-multilingual) | 0.6584 | 0.51 |

Preguntas fuera del top 5 por modo:

- **text**: q002, q004, q005, q010, q011, q013, q014, q019, q026, q027, q028, q029, q033, q035, q037, q040, q042, q050, q053, q055, q056, q059, q072, q074, q076, q077, q080, q081, q082
- **vector (bge-m3)**: q013, q014, q027, q035, q054, q075
- **hybrid (bge-m3)**: q013, q014, q027, q054, q075
- **vector (paraphrase-multilingual)**: q014, q016, q019, q027, q032, q035, q037, q038, q042, q051, q052, q054, q072, q073, q074, q076, q078, q080, q081
- **hybrid (paraphrase-multilingual)**: q014, q016, q019, q027, q035, q038, q042, q052, q053, q054, q072, q073, q074, q076, q078, q080, q081
