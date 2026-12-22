# Evaluación de respuestas — modelos chicos (2026-12-22)

Experimento para bajar la latencia (ver `README.md`, «Latencia»). Referencia, `llama3.2:3b` en `answers-2026-12-22.md`: respondió 23/24, página correcta 18/24, «no encontré» 11/11. **Resultado: descartados**; se mantiene `llama3.2:3b`.

Generado por `uv run python -m evaluation.eval_answers` (etapa 7). No editar a mano.

## Umbral de «no encontré evidencia» (RAG_MIN_SCORE)

Similitud por significado (bge-m3) del fragmento más cercano, en las 82 preguntas (71 con respuesta, 11 sin respuesta). Bajo el umbral se responde «no encontré» sin llamar al modelo.

| Umbral | sin respuesta frenadas (bien) | con respuesta frenadas (mal) |
|---|---|---|
| 0.40 | 0 | 0 |
| 0.41 | 0 | 0 |
| 0.42 | 0 | 0 |
| 0.43 | 0 | 0 |
| 0.44 | 0 | 0 |
| 0.45 | 0 | 0 |
| 0.46 | 2 | 0 |
| 0.47 | 4 | 0 |
| 0.48 | 5 | 0 |
| 0.49 | 6 | 0 |
| 0.50 ← elegido | 6 | 0 |
| 0.51 | 6 | 0 |
| 0.52 | 8 | 1 |
| 0.53 | 9 | 2 |
| 0.54 | 9 | 3 |
| 0.55 | 9 | 5 |
| 0.56 | 9 | 9 |
| 0.57 | 9 | 12 |
| 0.58 | 9 | 13 |
| 0.59 | 9 | 14 |
| 0.60 | 9 | 18 |
| 0.61 | 9 | 22 |
| 0.62 | 10 | 28 |
| 0.63 | 10 | 32 |
| 0.64 | 10 | 37 |
| 0.65 | 10 | 41 |

## Modelos

Muestra: todas las preguntas sin respuesta y una parte de las con respuesta, repartidas en el dataset. Umbral 0.5, contexto de 1500 tokens. En la PC de desarrollo (CPU, sin GPU): en el VPS será más lento.

| Modelo | respondió (con respuesta) | citó la página correcta | sin citas | dijo «no encontré» (sin respuesta) | citas inválidas | errores | 1er token p50 | total p50 | total p95 | caracteres/s | RAM pico Ollama |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llama3.2:1b | 22/24 | 12/24 | 5 | 7/11 | 0 | 0 | 12.7 s | 17.6 s | 38.3 s | 21.4 | 2.9 GB |
| qwen2.5:1.5b | 23/24 | 2/24 | 23 | 9/11 | 0 | 0 | 12.4 s | 15.3 s | 35.5 s | 22.0 | 2.56 GB |
| gemma3:1b | 14/24 | 3/24 | 12 | 8/11 | 0 | 0 | 11.3 s | 12.3 s | 16.7 s | 15.5 | 2.3 GB |

- **respondió**: no dijo «no encontré» (por umbral o por el modelo).
- **citó la página correcta**: alguna cita apunta al documento y la página esperados.
- **citas inválidas**: marcadores que no apuntaban a ningún fragmento entregado (el filtro los quitó del texto).
- RAM: memoria real del contenedor de Ollama (`anon` del cgroup), con bge-m3 cargado a la vez (los dos modelos conviven) y la caché de prompts de llama.cpp apagada.

Las respuestas completas están en `backend/evaluation/results/answers.json`.
