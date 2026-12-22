# Capítulo 9 — Anexos

## A. Endpoints de la API

Prefijo `/api/v1`. Errores siempre con el formato
`{ "error": { "code": "...", "message": "...", "request_id": "..." } }`. La documentación
interactiva está en `/docs` del servidor de la API.

| Método | Ruta | Para qué |
|---|---|---|
| GET | `/health` | El proceso está vivo |
| GET | `/ready` | La API puede atender (base de datos disponible) |
| POST | `/auth/register` | Registrarse (si el registro está abierto) |
| GET | `/auth/registration` | Saber si el registro está abierto |
| POST | `/auth/login` | Iniciar sesión |
| POST | `/auth/refresh` | Renovar la sesión (con token CSRF) |
| POST | `/auth/logout` | Cerrar sesión |
| GET | `/auth/me` | Usuario actual y sus organizaciones |
| GET | `/demo` | Datos de la cuenta de demo |
| GET / POST | `/organizations` | Listar mis organizaciones / crear una |
| GET | `/organizations/{id}` | Detalle de una organización |
| GET | `/members` | Miembros de la organización |
| PATCH / DELETE | `/members/{membership_id}` | Cambiar rol / quitar miembro |
| GET / POST | `/invitations` | Listar / crear invitaciones |
| POST | `/invitations/accept` | Aceptar una invitación |
| DELETE | `/invitations/{id}` | Revocar una invitación |
| GET / POST | `/documents` | Listar / subir documentos |
| GET / DELETE | `/documents/{id}` | Detalle / borrar un documento |
| POST | `/documents/{id}/versions` | Subir una versión nueva |
| GET | `/documents/{id}/download` | Descargar el archivo |
| GET | `/documents/{id}/processing` | Estado y avance del procesamiento |
| POST | `/documents/{id}/reprocess` | Reprocesar (`202 Accepted`) |
| GET | `/documents/{id}/chunks` | Fragmentos generados |
| GET | `/search` | Buscar fragmentos (modo texto, vector o híbrido) |
| POST | `/chat` | Pregunta suelta, sin conversación (SSE) |
| GET / POST | `/conversations` | Listar / crear conversaciones |
| GET / PATCH / DELETE | `/conversations/{id}` | Ver / renombrar / borrar una conversación |
| POST | `/conversations/{id}/messages` | Preguntar en una conversación (SSE) |
| PUT | `/conversations/{id}/messages/{message_id}/feedback` | Valorar una respuesta |
| POST | `/conversations/{id}/messages/{message_id}/stop` | Marcar que la persona detuvo la respuesta |
| GET | `/analytics/overview` | Analíticas de la organización |

Los endpoints de una organización reciben cuál con la cabecera `X-Organization-Id`; el backend
verifica que la persona sea miembro, y un recurso de otra organización responde **404**.

## B. Eventos del chat (SSE)

| Evento | Cuándo | Contenido |
|---|---|---|
| `message` | Apenas se guarda la pregunta | Ids de la conversación, la pregunta y la respuesta |
| `queued` | Mientras espera turno para generar | Posición en la cola |
| `token` | Cada pedazo de texto | Texto parcial |
| `citations` | Al terminar | Lista de citas: marcador, documento, páginas, fragmento |
| `done` | Al final | Si fue "sin evidencia" |
| `error` | Si falla a mitad de camino | Código y mensaje con el formato de errores |

## C. Variables de entorno

Toda la configuración es por variables de entorno ([`.env.example`](../.env.example) tiene valores
de ejemplo; el `.env` real nunca se sube al repositorio).

| Grupo | Variables |
|---|---|
| Aplicación y logs | `APP_ENV`, `LOG_LEVEL`, `LOG_FORMAT`, `APP_ORIGIN` |
| Base de datos | `POSTGRES_PASSWORD`, `APP_DB_PASSWORD`, `MIGRATOR_DB_PASSWORD`, `DATABASE_URL`, `DATABASE_MIGRATION_URL` |
| Sesiones | `JWT_SECRET`, `ACCESS_TOKEN_MINUTES` (15), `REFRESH_TOKEN_DAYS` (14) |
| Límites de uso | `LOGIN_LIMIT_PER_IP_PER_MINUTE` (20), `REGISTER_LIMIT_PER_IP_PER_HOUR` (10), `ACCEPT_INVITATION_LIMIT_PER_USER_PER_MINUTE` (10), `CHAT_LIMIT_PER_USER_PER_MINUTE` (10) |
| Correo | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS`, `MAIL_FROM` |
| Documentos | `STORAGE_PATH`, `MAX_UPLOAD_MB` (25), `MAX_UPLOAD_PAGES` (500), `DOCUMENT_PURGE_DAYS` (30) |
| Cola | `CELERY_BROKER_URL` |
| IA | `OLLAMA_URL`, `EMBEDDING_MODEL` (`bge-m3`), `LLM_MODEL` (`llama3.2:3b`), `LLM_KEEP_ALIVE` (30m; producción: -1m, siempre cargado), `LLM_MAX_CONCURRENCY` (1), `LLM_NUM_THREAD` (producción: 3) |
| Respuestas y búsqueda | `RAG_MIN_SCORE` (0,5), `RAG_CONTEXT_TOKENS` (1500), `RAG_MAX_ANSWER_TOKENS` (512), `SEARCH_TEXT_WEIGHT` (0,05) |
| Operación | `GRAFANA_ADMIN_PASSWORD`, `GRAFANA_ALERT_EMAIL`, `RESTIC_PASSWORD` |
| Demo | `DEMO_PASSWORD` |

## D. Glosario

| Término | Qué es | Comparación |
|---|---|---|
| **API** | La forma en que un programa le pide cosas a otro | El mozo del restaurante |
| **Embedding** | Lista de números que representa el significado de un texto; textos parecidos tienen números parecidos | Las coordenadas de un lugar en un mapa de ideas |
| **Fragmento (chunk)** | Pedazo de un documento (unos párrafos) que se busca y se cita | Una ficha de estudio |
| **LLM** | Modelo de lenguaje: el programa que redacta las respuestas | Un redactor que solo escribe con lo que le dan |
| **RAG** | Recuperar los fragmentos relevantes y después generar la respuesta con ellos | Buscar en la biblioteca antes de responder |
| **Búsqueda híbrida** | Buscar a la vez por significado y por palabras, y combinar los resultados | Preguntar a dos bibliotecarios y juntar sus listas |
| **RRF** | Reciprocal Rank Fusion: combina rankings premiando lo que aparece arriba en cualquiera de ellos; cada ranking puede tener su peso | Un promedio de posiciones |
| **OCR** | Reconocer texto en una imagen (una página escaneada) | Pasar a máquina un documento en papel |
| **Prompt injection** | Texto en un documento que intenta darle órdenes a la IA | Una nota falsa escondida en un expediente |
| **SSE** | Server-Sent Events: el servidor manda datos de a poco por una misma conexión | Un dictado palabra por palabra |
| **Multi-tenancy** | Varias organizaciones en el mismo sistema, cada una con sus datos aislados | Un edificio con departamentos con llave propia |
| **RLS** | Row Level Security: la base de datos filtra las filas según la organización de la conexión | Un portero que no te deja entrar a otro departamento aunque tengas la dirección |
| **Monolito modular** | Un solo programa dividido en módulos con fronteras claras | Una cocina con estaciones: parrilla, pastas, postres |
| **Puerto y adaptador** | Una interfaz que define lo que el negocio necesita, y las clases que la cumplen con algo concreto | El USB-C del celular y sus cargadores |
| **Inyección de dependencias** | Que una clase reciba desde afuera lo que necesita | No fabricás tu cargador: te lo dan |
| **Cola de mensajes** | Lista de tareas pendientes que se procesan en orden | Los números de la carnicería |
| **Idempotencia** | Hacer algo varias veces tiene el mismo efecto que hacerlo una | El botón del ascensor |
| **Percentil (p50, p95)** | El tiempo que no superó el 50 % / el 95 % de las mediciones | "El 95 % tardó X o menos" |
| **recall@5** | Proporción de preguntas en las que el fragmento correcto está entre los 5 primeros | Encontrar el libro en el primer estante |
| **MRR** | Qué tan arriba aparece el resultado correcto (1 = siempre primero) | — |
| **ADR** | Documento corto que registra una decisión de arquitectura y su porqué | Un diario de decisiones |
| **Deuda técnica** | Atajos que hoy ahorran tiempo y mañana cuestan más | Un préstamo con intereses |
| **Trade-off** | Ganar algo a cambio de perder otra cosa | Un auto más rápido gasta más nafta |
| **Despliegue (deploy)** | Poner el código a funcionar en el servidor | Abrir el restaurante al público |
| **Rollback** | Volver a la versión anterior | Deshacer |
| **Cloudflare Tunnel** | Conexión que el servidor abre hacia Cloudflare, para publicar sin abrir puertos | Una puerta que solo se abre desde adentro |

## E. Referencias

- Guía *Arquitectura de software desde cero: guía didáctica* (E. Russo, 2026): vocabulario,
  percentiles, acoplamiento y cohesión, monolito modular, capas, arquitectura hexagonal, estructura
  de carpetas en Next.js y FastAPI.
- Plan del proyecto: [visión y arquitectura](../docs/plan-parte-1-arquitectura.md) y
  [plan por etapas](../docs/plan-parte-2-etapas.md).
- [Mapa del código](../docs/arquitectura-del-codigo.md), archivo por archivo.
- [Decisiones de arquitectura (ADR)](../docs/decisions/).
- [Informes de evaluación](../docs/evaluation/README.md).
- [Runbook de operación](../docs/operations/runbook.md).
- [Artículo técnico](../docs/articulo-tecnico.md).
- Documentación oficial: FastAPI, SQLAlchemy, PostgreSQL (Row Level Security, búsqueda de texto),
  pgvector, Celery, Ollama, Next.js, pdf.js.
