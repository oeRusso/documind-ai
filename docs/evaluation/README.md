# Evaluación

La suite que dice si DocuMind responde bien. Los scripts están en `backend/evaluation/`, el código de
métricas en `backend/app/ai/evaluation/` y acá los informes (generados, no se editan a mano).

| Qué mide | Script (en `backend/`) | Dónde corre | Último informe |
|---|---|---|---|
| Búsqueda: recall@5, recall@10, MRR, «en contexto», latencia | `uv run python -m evaluation.eval_retrieval` | CI (solo modo texto, con piso 0,55) y local completo | [retrieval-2026-12-21](retrieval-2026-12-21.md) |
| Respuestas: responde, cita la página correcta, citas inválidas, abstención correcta, velocidad, RAM | `OLLAMA_URL=http://127.0.0.1:11435 uv run python -m evaluation.eval_answers` | local (~40 min) | [answers-2026-12-22](answers-2026-12-22.md) |
| Preguntas de seguimiento | `uv run python -m evaluation.eval_followups` | local | [followups-2026-11-15](followups-2026-11-15.md) |
| Prompt injection con el modelo real | `uv run python -m evaluation.eval_injection [--base URL]` | local y contra lo desplegado | [injection-2026-11-15](injection-2026-11-15.md) |
| Varias preguntas a la vez | `uv run python -m evaluation.load_chat` | local / VPS | (sale por consola) |

Los tests de prompt injection sin modelo están en `backend/tests/security/test_prompt_injection.py` y
`backend/tests/integration/test_prompt_injection_api.py`, y corren en CI.

Experimentos (se quedan solo si mejoran una métrica): tamaño de fragmentos
([300](retrieval-2026-11-15-chunks300.md), [600](retrieval-2026-11-15-chunks600.md): descartado), ver ADR 0011.

### Peso de las palabras en la búsqueda híbrida (2026-12-21)

**Problema** (uso real de la demo): «¿la empresa tiene que pagarme los gastos de internet y luz?»
respondía «No encontré evidencia», aunque el art. 10 de la ley de teletrabajo («Compensación de
gastos») lo contesta con otras palabras («conectividad», «consumo de servicios»). Se sumaron esa
pregunta y dos paráfrasis al dataset (q080–q082).

**Causa:** por significado, el art. 10 salía 1.º; la búsqueda por palabras (que une todas con O)
traía otros fragmentos con «empresa», «pagar» o «gastos», y la fusión con pesos iguales los subía.
El art. 10 quedaba 7.º y no entraba en el contexto del modelo (unos 3 fragmentos). Para medirlo se
agregó al informe la métrica **«en contexto»**: si el fragmento correcto llega al modelo.

**Experimento:** fusión ponderada (las palabras pesan menos que el significado), con `bge-m3`:

| Peso de las palabras | recall@5 | MRR | en contexto | q080 / q081 / q082 (posición) |
|---|---|---|---|---|
| 1 (antes) | 0,901 | 0,703 | 0,746 | 7 / 1 / 3 |
| [0,5](retrieval-2026-12-21-textweight0.5.md) | 0,915 | 0,729 | 0,775 | 4 / 1 / 3 |
| [0,3](retrieval-2026-12-21-textweight0.3.md) | 0,901 | 0,762 | 0,817 | 3 / 1 / 2 |
| [0,1](retrieval-2026-12-21-textweight0.1.md) | 0,930 | 0,791 | 0,845 | 1 / 1 / 2 |
| **[0,05](retrieval-2026-12-21.md) (elegido)** | **0,930** | **0,808** | **0,859** | 1 / 1 / 2 |
| [0,02](retrieval-2026-12-21-textweight0.02.md) | 0,915 | 0,813 | 0,859 | 1 / 1 / 2 |

**Decisión:** `SEARCH_TEXT_WEIGHT=0.05`. Mejora las métricas generales y no solo las preguntas
nuevas; las búsquedas con términos exactos («art. 245», «art 92 bis») siguen saliendo primeras y
«artículo 172» sube del 4.º al 1.º. **Costo:** la sigla «ILT prestación mensual» (q075) baja del
5.º al 7.º: el recall@5 por términos exactos pasa de 1,000 a 0,875 (8 preguntas). Con 0,02 empieza
a empeorar (q035 sale del top 5). ADR 0016.
El umbral de «no encontré» no cambia: usa la similitud por significado.

**De punta a punta** (`eval_answers`, las mismas 24 preguntas con respuesta y 11 sin respuesta,
`llama3.2:3b`), [antes](answers-2026-11-15.md) → [después](answers-2026-12-22.md): respondió
21 → **23**, citó la página correcta 14 → **18**, respuestas sin citas 2 → **0**; «no encontré»
11/11 y 0 citas inválidas en los dos. Primera palabra p50 16,8 → 17,4 s; total p95 28,8 → 35,4 s
(las respuestas son más completas: 9,6 → 12,3 caracteres/s escritos).

### Tiempo hasta la primera palabra en el VPS (2026-12-21)

**Problema** (uso real): la primera palabra tardó entre 16 s y 246 s. Objetivo pedido: 20–30 s.

**Qué se midió:**

- Cada pregunta le manda al modelo unos **1.900 tokens** (reglas ≈ 284, contexto hasta 1.500, la
  pregunta y las etiquetas). El VPS los lee a ≈ 26 tokens/s: **≈ 70 s antes de la primera palabra**
  en una pregunta nueva. Es la causa principal; los casos de más de 2 minutos suman la espera en la
  cola (una respuesta por vez) o un modelo que se descargó por inactividad (`ollama ps` vacío).
- **Hilos:** el VPS tiene 4 núcleos y Ollama una cuota de 3 CPU, pero usaba 4 hilos. Con la misma
  cuota en la PC, 1.987 tokens de prompt: 4 hilos ≈ 46 tok/s, **3 hilos ≈ 49 tok/s (+8 %)**,
  2 hilos ≈ 34 tok/s. Se fija `LLM_NUM_THREAD=3` en producción.
- **Contexto más chico:** «en contexto» baja de 0,859 (1.500 tokens) a 0,746 (1.000) y 0,704
  (700): se pierde lo ganado con el peso de las palabras. **Descartado.**

- **Modelos más chicos** (`answers-2026-12-22-small-models.md`, mismas 24 + 11 preguntas):

  | Modelo | respondió | página correcta | «no encontré» bien | 1.ª palabra p50 (PC) |
  |---|---|---|---|---|
  | `llama3.2:3b` (actual) | 23/24 | 18/24 | 11/11 | 17,4 s |
  | `llama3.2:1b` | 22/24 | 12/24 | 7/11 | 12,4 s |
  | `qwen2.5:1.5b` | 23/24 | 2/24 | 9/11 | 12,2 s |
  | `gemma3:1b` | 14/24 | 3/24 | 8/11 | 11,2 s |

  El de 1B inventa respuestas a 4 de las 11 preguntas que no están en los documentos y cita la
  página correcta en la mitad de casos. **Descartados.**
- **Otra cuantización del mismo 3B** (`llama3.2:3b-instruct-q4_0`, 3 CPU, 3 hilos, 1.987 tokens):
  29 tok/s contra 34 tok/s de la actual (Q4_K_M). **Descartada.**
- **La parte fija del prompt** (las reglas) va primero, así que Ollama ya la reutiliza de una
  pregunta a la otra: no hay nada que ganar ahí.

**Decisión (2026-12-22):** se mantiene `llama3.2:3b` y en producción queda **siempre cargado**
(`LLM_KEEP_ALIVE=-1m`, 2,6 GB de los 4,4 GB del contenedor de Ollama). Quita la carga en frío, que
sumaba un minuto o más a la primera pregunta después de 30 minutos sin uso. Ojo: Ollama no acepta
`-1` sin unidad (falla cada respuesta); la configuración ahora lo rechaza al arrancar. Para liberar
esa RAM: `LLM_KEEP_ALIVE=30m` en el `.env` del VPS. Una pregunta nueva sigue tardando ≈ 60 s hasta
la primera palabra: el límite es la CPU del VPS sin GPU. El campo `tail_ms` del log
`answer_generated` mide además la espera entre la última palabra y el final.
