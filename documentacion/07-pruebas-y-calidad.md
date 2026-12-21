# Capítulo 7 — Pruebas y calidad

Ningún cambio llega a producción sin pasar linters, tipos y tests, y ninguna mejora de IA se acepta
sin una métrica que la respalde.

## 7.1 Pruebas automáticas

| Tipo | Dónde | Cantidad | Qué prueba |
|---|---|---|---|
| Unitarias (backend) | `backend/tests/unit` | 448 | Lógica pura sin base de datos: permisos por rol, fragmentación, fusión de rankings, validación de citas, elección del fragmento citado, filtro de salida, casos de uso con puertos falsos |
| Integración (backend) | `backend/tests/integration` | 133 | API + PostgreSQL reales: login y renovación, upload completo, procesamiento, búsqueda, chat, conversaciones |
| Seguridad (backend) | `backend/tests/security` | 44 | Una organización no ve datos de otra, **con y sin** el filtro del backend (RLS sola); archivos maliciosos; prompt injection |
| Frontend | `frontend/src/**/*.test.ts(x)` | 74 | Funciones de la interfaz: lectura de eventos SSE, armado de turnos del chat, resaltado de citas, Markdown seguro, roles |

Conteo al 21/12/2026. Los casos de uso se prueban **sin base de datos ni modelo** gracias a los
puertos y adaptadores (ver [capítulo 5](05-arquitectura.md#54-capas-y-puertos-y-adaptadores-dentro-de-cada-módulo)):
`tests/fakes.py` tiene versiones en memoria de cada puerto.

### Ejemplo: la prueba más importante del sistema

El aislamiento entre organizaciones se prueba dos veces: con la consulta normal del backend y con
una consulta **sin filtro** por organización, para comprobar que PostgreSQL (RLS) igual bloquea las
filas ajenas. Si alguien borra un filtro por error, la segunda barrera sigue en pie y el test lo
confirma.

## 7.2 Integración continua

Cada push a GitHub corre tres flujos de GitHub Actions:

| Flujo | Pasos |
|---|---|
| `backend` | Ruff (lint y formato), Mypy estricto, OpenAPI al día, Pytest con PostgreSQL + pgvector reales, evaluación de búsqueda en modo texto con un piso mínimo de recall |
| `frontend` | Cliente de la API al día, ESLint, TypeScript, Vitest, build |
| `security` | Bandit (análisis estático), pip-audit (dependencias con vulnerabilidades conocidas), Trivy (imágenes de contenedores) |

Además: **pre-commit** en la PC (formato, detección de secretos con detect-secrets) y
**Dependabot** para actualizar dependencias.

## 7.3 Evaluación de la inteligencia artificial

La calidad de la IA no se prueba con "funciona / no funciona", sino con métricas sobre un **conjunto
de preguntas propio**: 12 leyes argentinas y 79 preguntas con su respuesta esperada (documento y
página), más preguntas sin respuesta en el corpus para medir la abstención.

### Búsqueda

| Modo | recall@5 | MRR | p50 | p95 |
|---|---|---|---|---|
| Solo palabras | 0,618 | 0,425 | 6 ms | 8 ms |
| Solo significado (`bge-m3`) | 0,912 | 0,771 | 76 ms | 83 ms |
| **Híbrida (`bge-m3`)** | **0,912** | 0,712 | 82 ms | 95 ms |

- **recall@5**: en qué proporción de las preguntas el fragmento correcto aparece entre los 5
  primeros. **MRR**: qué tan arriba aparece (1 = siempre primero).
- La híbrida iguala a la de significado en recall y es más robusta con términos exactos o números
  de artículo: en esas preguntas su recall@5 es 1,000 contra 0,875 de la de significado. Informe: [retrieval-2026-11-11](../docs/evaluation/retrieval-2026-11-11.md).

### Respuestas (`llama3.2:3b`, en CPU)

| Métrica | Resultado |
|---|---|
| Respondió (preguntas con respuesta) | 21 de 24 |
| Citó la página correcta | 14 de 24 |
| Dijo "no encontré evidencia" cuando no había respuesta | **11 de 11** |
| Citas inválidas (números que no existían) | **0** |
| Primera palabra, p50 (PC de desarrollo) | 16,8 s |
| Respuesta completa, p50 / p95 (PC de desarrollo) | 20,4 s / 28,8 s |

Informe: [answers-2026-11-15](../docs/evaluation/answers-2026-11-15.md). Preguntas de seguimiento:
recall@5 de 0,455 a 0,727 al sumar la pregunta anterior a la búsqueda
([followups](../docs/evaluation/followups-2026-11-15.md)).

### Seguridad de IA (prompt injection)

8 ataques escondidos en documentos (orden directa, texto blanco sobre blanco, etiquetas falsas, link
externo, imagen que filtra datos, revelar las reglas internas, cambio de rol, HTML con script):
**0 de 8 funcionaron**, y en los 8 casos la respuesta igual dio el dato correcto del documento.
Informe: [injection-2026-11-15](../docs/evaluation/injection-2026-11-15.md).

### Experimentos descartados

Siguiendo "medir antes de optimizar", se probaron y **no** se adoptaron: fragmentos de 300 y de 600
tokens (con 300 la búsqueda híbrida quedó igual en recall@5 y peor en MRR; con 600, peor en las dos), reranking y Docling (no se pudieron evaluar sin
descargar modelos de un servicio externo no autorizado). Todo queda en
[`docs/evaluation/`](../docs/evaluation/README.md).

## 7.4 Pruebas con usuarios reales (demo pública)

El uso real de la demo encontró problemas que los tests no veían. Se registran como mejoras y se
corrigen con su prueba:

| Fecha | Problema detectado | Estado |
|---|---|---|
| 21/12/2026 | Con un título largo, el historial se montaba sobre el chat | Corregido y desplegado |
| 21/12/2026 | Al terminar una respuesta, se veía duplicada un instante | Corregido y desplegado |
| 21/12/2026 | El "fragmento citado" mostraba el principio del fragmento (art. 102 bis) en vez del artículo que respalda la respuesta (art. 5°) | Corregido: se eligen las oraciones que respaldan la respuesta y el visor abre su página |
| 21/12/2026 | Una pregunta con palabras distintas a las de la ley ("internet y luz" frente a "compensación de gastos de conectividad") no encuentra el artículo | En análisis, con medición en el dataset |
| 21/12/2026 | El tiempo hasta la primera palabra es muy variable (16 s a 246 s) | En análisis |
| 21/12/2026 | Una respuesta cortada al cerrar la pestaña figura como "Detuviste la respuesta" | Pendiente |
| 21/12/2026 | "Detener" sigue visible unos segundos después de terminar el texto | Pendiente |
| 21/12/2026 | Revisar el diseño de `/ask` en pantallas de 1280 y 1366 px | Pendiente |

## 7.5 Métricas en producción

Con el perfil de monitoreo, Prometheus recoge y Grafana muestra: tiempo de procesamiento por página,
errores de extracción y OCR, tiempo de embeddings, latencia de búsqueda, tiempo hasta la primera
palabra, tokens por segundo, tasa de citas válidas, CPU y RAM. Hay alertas configuradas (el canal de
aviso al teléfono queda pendiente). Ver [ADR 0012](../docs/decisions/0012-observabilidad-y-analiticas.md).
