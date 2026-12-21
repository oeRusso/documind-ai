# Evaluación

La suite que dice si DocuMind responde bien. Los scripts están en `backend/evaluation/`, el código de
métricas en `backend/app/ai/evaluation/` y acá los informes (generados, no se editan a mano).

| Qué mide | Script (en `backend/`) | Dónde corre | Último informe |
|---|---|---|---|
| Búsqueda: recall@5, recall@10, MRR, «en contexto», latencia | `uv run python -m evaluation.eval_retrieval` | CI (solo modo texto, con piso 0,55) y local completo | [retrieval-2026-12-21](retrieval-2026-12-21.md) |
| Respuestas: responde, cita la página correcta, citas inválidas, abstención correcta, velocidad, RAM | `OLLAMA_URL=http://127.0.0.1:11435 uv run python -m evaluation.eval_answers` | local (~40 min) | [answers-2026-11-15](answers-2026-11-15.md) |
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

**Decisión:** `SEARCH_TEXT_WEIGHT=0.05`. Mejora todas las métricas y no solo las preguntas nuevas;
las búsquedas con términos exactos («art. 245», «artículo 172») siguen saliendo primeras, que es
para lo que está la búsqueda por palabras. Con 0,02 empieza a empeorar (q035 sale del top 5).
El umbral de «no encontré» no cambia: usa la similitud por significado.
