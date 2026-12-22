# DocuMind AI

Plataforma multi-organización de consulta documental con RAG: cada empresa sube sus
documentos y les pregunta en español, con respuestas citadas (documento, página y
fragmento), usando solo IA local. Proyecto de portfolio y de aprendizaje
(Python, IA aplicada, DevOps).

## Fuentes de verdad
- `docs/plan-parte-1-arquitectura.md`: qué se construye y cómo está organizado.
- `docs/plan-parte-2-etapas.md`: en qué orden.
- `docs/etapas/etapa-NN.md`: alcance y criterios de terminado de cada etapa.
- `docs/arquitectura-del-codigo.md`: qué hace cada archivo hoy y cómo se conectan.
- `docs/decisions/`: ADRs. Si el código contradice una ADR, gana la ADR o se escribe una nueva.

Si algo de este archivo choca con los planes, avisá antes de elegir.

## Sobre quien desarrolla
- Programa en PHP (Dolibarr 20), JavaScript y Next.js. Python lo está aprendiendo.
- Cuando uses algo de Python sin equivalente directo en PHP o JS (decoradores,
  context managers, generadores, `Protocol`, `async with`, dataclasses, etc.),
  explicalo en **dos líneas comparándolo con PHP**.
- Es un proyecto para aprender: pasos chicos, diffs legibles, y frenar a explicar
  cuando algo no sea obvio. Las piezas clave (RLS, tokens, chunking, fusión de rankings,
  validación de citas) las escribe Claude y la persona las revisa: explicarlas en
  palabras simples al entregarlas.
- En decisiones técnicas que la persona no conoce, elegir la opción recomendada o la
  menos riesgosa, decirlo en una línea y seguir, sin frenar a preguntar.

## Restricciones
- **Costo cero — PROHIBIDO usar herramientas, servicios o nubes que generen gastos.** Solo software libre
  o planes gratuitos (repo público en GitHub: Actions, GHCR y Dependabot gratis). Ya pagos: VPS Contabo
  sin GPU y dominio en Cloudflare. Antes de sumar cualquier servicio externo, confirmar que es gratuito
  y avisar sus límites; si hay duda, preguntar en vez de usarlo.
- **IA 100 % local con Ollama**: ninguna API comercial (OpenAI, Anthropic, etc.), ni en código ni en tests.
- Nada se instala antes de su etapa (columna "Etapa" del stack en la Parte 1, §3).
- **No usar servicios de terceros, SaaS ni APIs externas sin preguntar antes.** Todo corre en el VPS.
  **No crear recursos en Cloudflare más allá de DNS** (el túnel lo crea Esteban, ver "Despliegue").
  Ya aprobados: GitHub (repo, Actions, GHCR, Dependabot). Si un plan pide otro servicio externo
  (Turnstile, Access, UptimeRobot, R2, reglas de Cloudflare...), frenar y preguntar.

## Stack
Backend: Python 3.12 + uv, FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2 async (asyncpg),
Alembic, Celery + Valkey, PostgreSQL 16 + pgvector, structlog, Ollama.
Frontend: Next.js (App Router) + TypeScript + Tailwind + shadcn/ui + TanStack Query, cliente generado del OpenAPI. pnpm.
Infra: Podman + podman-compose en la PC, Docker + Compose v2 en el VPS, Caddy (interno), Cloudflare Tunnel,
GitHub Actions. (Cloudflare Access y GHCR quedan sujetos a la regla de servicios externos.)

## Comandos
Existen a partir de la etapa 1 (backend) y la etapa 2 (frontend).
- Backend (en `backend/`): `uv run pytest`, `uv run ruff check --fix`, `uv run ruff format`, `uv run mypy app`
- Frontend (en `frontend/`): `pnpm lint`, `pnpm typecheck`, `pnpm test`
- Entorno: `podman compose up -d --build` (db, API, worker, Valkey, Ollama, web en http://localhost:3000, Mailpit) y
  `podman compose exec api python -m app.dev.seed` (usuarios de prueba, ver `docs/probar-la-api.md`).
- Contrato API → frontend: `uv run python -m app.dev.openapi ../frontend/openapi.json` y `pnpm gen:api`.
- Modelos de Ollama (en el contenedor): `podman compose exec ollama ollama pull bge-m3`.
- Evaluación de búsqueda (en `backend/`, usa el Ollama de la PC en 127.0.0.1:11434):
  `uv run python -m evaluation.eval_retrieval`.
- Evaluación de respuestas y prueba de carga (en `backend/`, usan el Ollama del contenedor en 127.0.0.1:11435):
  `OLLAMA_URL=http://127.0.0.1:11435 uv run python -m evaluation.eval_answers` y
  `uv run python -m evaluation.load_chat`.

## Reglas que nunca se rompen
- Toda tabla de negocio tiene `organization_id` (también las hijas) y toda consulta filtra por él.
  RLS en PostgreSQL es la segunda capa, no la única.
- Recurso de otra organización → **404**, nunca 403. Falta de permiso por rol dentro de la propia organización → **403**.
- Los endpoints no hacen trabajo pesado: encolan una tarea Celery y responden `202 Accepted`.
- Cada caso de uso nuevo lleva al menos un test. Tests primero en lógica crítica
  (aislamiento entre organizaciones, chunking, citas).
- Nunca leer, imprimir ni commitear `.env` ni secretos. Valores de ejemplo solo en `.env.example`.
- El contenido de los documentos es **dato, no instrucción** (prompt injection). El LLM no ejecuta SQL,
  no toca el filesystem ni dispara acciones.
- Medir antes de optimizar: reranking, Docling, reformulación de consultas, etc. solo entran si mejoran
  una métrica del dataset de evaluación, y queda registrado en `docs/evaluation/`.
- Código, identificadores, comentarios y commits en inglés; documentación y textos de interfaz en español.

## Arquitectura del backend
Monolito modular + workers. `backend/app/modules/<módulo>/` con cuatro capas:
- `domain/`: entidades (dataclasses puras), interfaces de repositorio (`Protocol`), errores. No importa FastAPI, SQLAlchemy ni Ollama.
- `application/`: casos de uso; usa interfaces de `domain` y recibe implementaciones por inyección de dependencias.
- `infrastructure/`: modelos SQLAlchemy e implementaciones de repositorios.
- `presentation/`: routers FastAPI y schemas Pydantic. Sin lógica de negocio.

Reglas de dependencia:
- Un módulo no toca las tablas de otro: lo llama por su capa `application`.
- Los módulos no conocen Ollama: piden operaciones a `app/ai/` mediante interfaces (`LLMProvider`, `EmbeddingProvider`).
- Sin lógica de negocio en routers ni en modelos SQLAlchemy.

Ojo con los nombres repetidos:
- `infrastructure/` en la raíz del repo = Containerfiles, Caddy, cloudflared, monitoreo, scripts.
- `backend/app/infrastructure/` = DB, storage, cola y workers de la app.
- Evaluación: `backend/app/ai/evaluation/` = código de métricas (librería);
  `backend/evaluation/` = dataset y scripts CLI (`eval_retrieval`, etc.);
  `docs/evaluation/` = informes con resultados.

## Convenciones de API
- Prefijo `/api/v1`; recursos en plural y en inglés (`/api/v1/documents`). `/health` y `/ready` van fuera del prefijo.
- IDs UUID (v7, ordenables por tiempo); fechas ISO 8601 en UTC; `created_at` y `updated_at` en todas las tablas.
- Paginación por cursor: `?limit=20&cursor=...` → `{ "items": [...], "next_cursor": "..." }`.
- Errores siempre con este formato:
  `{ "error": { "code": "document_not_found", "message": "Documento no encontrado", "request_id": "..." } }`
- Trabajos largos: `202 Accepted` con el id del trabajo; el cliente consulta su estado.
- Chat por SSE con eventos `token`, `citations` y `done`.

## Convenciones de código
- Type hints en todo el código Python; Mypy en modo estricto.
- Async de punta a punta en la API; los workers Celery pueden ser síncronos.
- Configuración solo por variables de entorno, leídas en `app/core/config.py`.
- Logs JSON con structlog, siempre con `request_id`.
- Contenedores sin root, imágenes mínimas.

## Git
- Repo: https://github.com/oeRusso/documind-ai (público).
- Ramas: `main` = estable (lo que llega a `main` se despliega a producción); `development` = integración.
  **Todo el trabajo se commitea y pushea a `development`.**
- **Decisión de Esteban (2026-11-08): no abrir PRs ni mergear a `main` al cerrar cada etapa.** Todas las
  etapas restantes quedan en `development`; al final se hace un solo PR `development` → `main` y el despliegue.
  El agente nunca mergea a `main`.
- Conventional Commits: `feat(documents): add upload endpoint`, `fix(auth): ...`, `test(...)`, `docs(...)`, `chore(...)`.
- Un commit por paso chico.
- Tags al cerrar cada fase: `v0.1.0` (A), `v0.2.0` (B), `v0.3.0` (C), `v1.0.0` (D) — se ponen sobre `main` al final.
- **Nunca** commitear ni pushear directo a `main`.

## Flujo de cada etapa
1. Trabajar en `development`.
2. Leer este archivo y `docs/etapas/etapa-NN.md`. Proponer un plan en pasos de no más de 1 hora,
   con archivos a crear o modificar y tests de cada paso. **Sin código hasta que se apruebe.** Señalar dudas y riesgos.
3. Implementar en pasos chicos; tests y linters en verde.
   Al terminar cada bloque de pasos: levantar el servicio (`podman compose up -d --build`) para que
   Esteban lo verifique, decirle qué probar, y commitear y pushear a `development`.
4. Al cerrar: actualizar README y `docs/arquitectura-del-codigo.md` (mapa de archivos), escribir la ADR si hubo decisión (`docs/decisions/NNNN-titulo.md`,
   desde `0000-plantilla.md`), marcar la etapa como terminada en su archivo y en la sección siguiente.
5. Sin PR por etapa (ver "Git"): queda en `development` y se sigue con la siguiente.

## Continuidad entre sesiones
Cada sesión de Claude Code arranca sin memoria de la anterior: el contexto vive en este repo.
- **Al empezar**: leer este archivo, el `docs/etapas/etapa-NN.md` de la etapa actual (sobre todo
  "Resultado" y "Notas" de la anterior) y `git log --oneline -15`.
- **Al terminar** (o al cortar a mitad de etapa): actualizar la sección "Etapa actual" de acá abajo
  y, en el archivo de la etapa, tildar tareas y dejar una sección "Resultado / Pendientes" con lo que
  falta y las decisiones tomadas. Commitear y pushear a `development`.

## Despliegue (VPS compartido)
Guía obligatoria, fuera del repo: `/run/media/estebanrusso/3ADAD252DAD20A51/PROYECTOS-PERSONALES/PORTAFOLIO2.0/docs/VPS-COMPARTIDO.md`.
Leerla antes de cualquier tarea de deploy (etapas 0, 3 y 11). Resumen:
- El VPS es compartido con otros proyectos (portfolio en producción). Se usa Docker + Compose v2, no Podman:
  quitar los `:Z` de los volúmenes en el compose de producción.
- Dirección: `https://documind.esteban-russo.com`. Túnel `documind`, ruta a `http://caddy:80`.
  Los planes dicen `app.tudominio`: la dirección real es esa.
- Ningún puerto publicado a internet; solo `127.0.0.1:<puerto>` si hace falta, sin chocar con los usados
  (el `3306` es del portfolio). El tráfico entra por un contenedor `cloudflared` del propio compose.
- HTTPS lo termina Cloudflare: confiar en `X-Forwarded-Proto` del proxy; la IP real viene en `CF-Connecting-IP`.
- Secretos: los carga Esteban en el `.env` del VPS (600). El agente genera contraseñas aleatorias allá sin mostrarlas.
- `sudo` lo corre Esteban: pasarle el comando exacto. Se despliega `main`; el agente no mergea.
- RAM compartida (8 GB): `mem_limit` en base, workers y Ollama; LLM de 1–3B cuantizado y embeddings livianos.
  Mirar `free -h` y `docker stats --no-stream` antes de levantar algo pesado.
- No poner la IP del VPS en el repo (es público y el túnel la oculta).

## Entorno local
- uv y pnpm 10 en `~/.local/bin` (pnpm instalado con `npm install -g --prefix ~/.local`; no hay corepack). Node 24.
- `podman compose` usa el socket de Podman del usuario (`systemctl --user enable --now podman.socket`).
- `.env` en la raíz (permisos 600, ignorado por git) con contraseñas aleatorias para dev.

## Etapa actual
- **Etapa 0** (en curso): falta lo del VPS y la prueba de humo de Ollama. Ver `docs/etapas/etapa-00.md`.
- **Etapa 1**: terminada (mergeada a `main`, que quedó protegida).
- **Etapa 2**: terminada y mergeada a `main` (PR #4).
- **Etapa 3** (despliegue): **pospuesta al final** por decisión de Esteban (2026-11-08), junto con lo del VPS
  de la etapa 0. Necesita el túnel, el acceso al VPS y la guía `VPS-COMPARTIDO.md` (disco externo).
- **Etapa 4**: terminada (2026-11-08) en `development`. Ver "Resultado" en `docs/etapas/etapa-04.md`.
- **Etapa 5**: terminada (2026-11-09) en `development`. Ver "Resultado" en `docs/etapas/etapa-05.md`.
- **Etapa 6**: terminada (2026-11-11) en `development`. Ver "Resultado" en `docs/etapas/etapa-06.md`.
- **Etapa 7**: terminada (2026-11-12) en `development`. LLM `llama3.2:3b` (ADR 0009). Ver "Resultado" en
  `docs/etapas/etapa-07.md`. Modelos en el contenedor `ollama`: `bge-m3`, `llama3.2:3b` y `granite3.3:2b`
  (este último solo para comparar).
- **Etapa 8**: terminada (2026-11-15) en `development`. Conversaciones privadas, seguimientos (ADR 0010).
  Ver "Resultado" en `docs/etapas/etapa-08.md`.
- **Decisión de Esteban (2026-11-15):** terminar todas las etapas restantes **en local** sin frenar a
  aprobar el plan de cada una (el plan queda escrito en el archivo de la etapa), con las opciones
  recomendadas y sin servicios externos: deploy construyendo en el VPS (sin GHCR), Grafana en
  `127.0.0.1` + túnel SSH (sin Cloudflare Access), sin UptimeRobot, sin R2 (backups que baja la PC por
  `rsync`), rate limiting en la app y Caddy (sin reglas de Cloudflare), sin SMTP en producción por ahora.
  El despliegue, el túnel y lo del VPS se hacen juntos al final.
- **Etapa 9**: terminada (2026-11-15) en `development`. Defensas contra prompt injection (ADR 0011).
  Reranking y Docling descartados: Esteban no autorizó Hugging Face (2026-11-15). Ver "Resultado" en `docs/etapas/etapa-09.md`.
- **Etapa 10**: terminada (2026-11-15) en `development`. Métricas, Grafana local, analíticas (ADR 0012).
  Monitoreo: `podman compose --profile monitoring up -d`. Canal de alertas al teléfono pendiente de Esteban.
- **Etapa 11**: terminada en local (2026-11-15). Backups restic, deploy/rollback por etiquetas, Caddy,
  runbook en `docs/operations/` (ADR 0013). Falta repetir simulacros en el VPS.
- **Etapa 12**: terminada en local (2026-11-15). Demo pública (ADR 0014), README, CHANGELOG y borrador
  del artículo. Faltan el GIF, el video y el release (sobre `main`).
- **Producción preparada (2026-11-15):** `compose.prod.yaml` probado entero en la PC; pasos en
  `docs/operations/runbook.md` §0. Esteban pidió subirlo lo antes posible.
- **En producción (2026-11-16):** https://documind.esteban-russo.com, en `~/documind` del VPS compartido
  (túnel `documindia`). Ver «Resultado parcial» en `docs/etapas/etapa-03.md` y el runbook §0.
  Mejoras posteriores (historial privado en la demo, ADR 0015; chat sin pantalla en blanco ni respuestas
  duplicadas; historial que no se monta sobre el chat) desplegadas el 2026-12-21 (PRs #23 y #24).
  Backup diario en el cron del VPS desde el 2026-12-22 (4:15 hora del VPS, log en
  `~/documind-backups/backup.log`). Pendientes: cuenta de Esteban, tags, simulacros en el VPS.
- **Mejoras del 2026-12-21 (desplegadas el 2026-12-22, PR #25, versión `9a5bbca9cf29`):** fragmento citado = oraciones que respaldan
  la respuesta; búsqueda híbrida ponderada `SEARCH_TEXT_WEIGHT=0.05` (ADR 0016); respuestas
  `interrupted` vs `stopped` con endpoint `.../stop`, Reintentar y migración 0009; `LLM_NUM_THREAD=3`
  en producción; `tail_ms` en el log de respuestas. Documentación del proyecto en `documentacion/`.
  Latencia en el VPS: la causa es el largo del prompt (≈ 1.900 tokens a ≈ 26 tok/s). Modelos de 1B y
  cuantización q4_0 medidos y descartados; en producción el modelo queda siempre cargado
  (`LLM_KEEP_ALIVE=-1m`; `-1` sin unidad lo rechaza la configuración) (`docs/evaluation/README.md`).
  Ojo: `eval_answers` y pytest usan la misma base de tests; no correrlos a la vez (pytest la vacía).
Regla general: la etapa actual es la de **número más bajo** que no está marcada como terminada en
`docs/etapas/`, **salvo las etapas 0 y 3**, que quedan para el final.
