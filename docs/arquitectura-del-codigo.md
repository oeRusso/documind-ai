# Arquitectura del código

Mapa del código **tal como está hoy** (fin de la etapa 12): qué hace cada carpeta y cada archivo, y cómo
se comunican las piezas. El *diseño* completo del producto está en `plan-parte-1-arquitectura.md`;
este documento describe lo que ya existe. Se actualiza al cerrar cada etapa.

Las comparaciones con PHP/Dolibarr son para orientarse, no son equivalencias exactas.

---

## 1. Vista general

```mermaid
flowchart LR
    B["Navegador<br/>(localhost:3000)"] -->|"páginas"| W["web<br/>Next.js"]
    B -->|"/api/*"| W
    W -->|"reenvía /api/* (rewrite)"| A["api<br/>FastAPI"]
    A -->|"SQL como rol app<br/>+ RLS"| D[("db<br/>PostgreSQL 16")]
    A -->|"SMTP"| M["mailpit<br/>(emails de desarrollo)"]
    A -->|"encola tareas"| V[("valkey<br/>cola")]
    V --> K["worker<br/>Celery: texto, OCR, fragmentos, embeddings"]
    K -->|"embeddings"| O["ollama<br/>IA local"]
    A -->|"embedding de la pregunta"| O
    K -->|"SQL como rol app + RLS"| D
```

- El navegador **solo habla con la web** (`localhost:3000`). Las llamadas a `/api/...` las reenvía Next.js
  a la API. Por eso la cookie de sesión es "del mismo sitio" y no hace falta CORS.
- La API es la **única** que toca la base de datos. Toda la lógica de negocio vive en la API; la web
  solo muestra datos y decide qué botones mostrar.
- Los servicios los levanta `compose.yaml` (`podman compose up -d --build`). Además de los cuatro de la
  tabla, hay un servicio `migrate` que corre una vez: aplica las migraciones con el rol `migrator` y termina.

| Servicio | Imagen / origen | Puerto (solo en tu PC) | Para qué |
|---|---|---|---|
| `db` | `pgvector/pgvector:pg16` (PostgreSQL 16 con la extensión de vectores para la etapa 6) | `127.0.0.1:5432` | Datos. Roles `migrator` (dueño de las tablas) y `app` (la API, sujeto a RLS). |
| `api` | `infrastructure/containers/backend.Containerfile` | `127.0.0.1:8000` | La API. Arranca cuando `migrate` terminó. |
| `web` | `infrastructure/containers/frontend.Containerfile` | `127.0.0.1:3000` | La interfaz. |
| `worker` | `backend.Containerfile` (etapa `worker`, con datos de Tesseract) | — | Procesa documentos de a uno (`mem_limit 1g`) y corre la purga diaria. |
| `ollama` | `ollama/ollama:0.40.12` | — | IA local: embeddings (`bge-m3`), y el LLM desde la etapa 7. `mem_limit 3g`. |
| `valkey` | `valkey/valkey:8.1.10-alpine` | — | Cola de tareas (compatible con Redis), 128 MB. |
| `mailpit` | `axllent/mailpit` | `127.0.0.1:8025` (web), `1025` (SMTP) | Atrapa los emails para verlos sin mandarlos de verdad. |

---

## 2. La raíz del repo

| Ruta | Qué es |
|---|---|
| `CLAUDE.md` | Reglas del proyecto para Claude Code y estado actual. |
| `README.md` | Presentación del proyecto y cómo arrancarlo. |
| `compose.yaml` | Entorno de desarrollo (los servicios de arriba, más `migrate`). |
| `.env.example` | Todas las variables de entorno con valores de ejemplo. El `.env` real no se commitea. |
| `.pre-commit-config.yaml` | Revisiones antes de cada commit: formato, ruff, mypy y detect-secrets (frena contraseñas). |
| `.github/workflows/` | CI: `backend.yml` (lint, tipos, tests con PostgreSQL) y `frontend.yml` (lint, tipos, tests, build). Ambos verifican que el contrato OpenAPI no quedó desactualizado. |
| `.github/dependabot.yml` | Avisa de actualizaciones de dependencias. |
| `backend/` | La API en Python. Sección 3. |
| `frontend/` | La web en Next.js. Sección 5. |
| `infrastructure/` | Todo lo que no es código de la app. Sección 7. |
| `docs/` | Planes, etapas, decisiones (ADR) y guías. Sección 8. |

---

## 3. Backend (`backend/`)

### 3.1 Las cuatro capas

El backend es un **monolito modular**: un solo programa dividido en módulos (`users`, `auth`,
`organizations`, `audit`...). Cada módulo tiene cuatro capas, y cada capa solo conoce a las de adentro:

```mermaid
flowchart TB
    P["presentation/<br/>routers y schemas (HTTP)"] --> AP["application/<br/>casos de uso"]
    AP --> DO["domain/<br/>entidades, reglas, interfaces"]
    I["infrastructure/<br/>SQL, Argon2, JWT, SMTP"] -. "implementa las interfaces de" .-> DO
    P -. "arma el caso de uso con" .-> I
```

| Capa | Contiene | Conoce FastAPI | Conoce SQL |
|---|---|---|---|
| `domain/` | Entidades (dataclasses), reglas puras, **interfaces** (`Protocol`) y errores | No | No |
| `application/` | Casos de uso: una clase por acción (`Login`, `ChangeMemberRole`...) con un método `execute` | No | No |
| `infrastructure/` | Implementaciones concretas: modelos SQLAlchemy, repositorios SQL, Argon2, JWT | No | Sí |
| `presentation/` | Routers, schemas Pydantic (forma del JSON), dependencias de FastAPI | Sí | No |

**En Dolibarr** una clase como `Societe` hace todo: tiene los datos, el SQL (`fetch`, `create`) y las reglas.
Acá eso está separado: `domain` tiene los datos y las reglas, `infrastructure` el SQL y `application`
la secuencia de pasos. Así las reglas se prueban sin base de datos (tests unitarios con *fakes*).

**Inyección de dependencias.** Un caso de uso no crea sus herramientas: las recibe en el constructor.
`ChangeMemberRole(memberships, audit, get_users, clock=...)` recibe "algo que guarda membresías",
no "el repositorio SQL". En producción le pasan `SqlMembershipRepository`; en los tests, un
`InMemoryMembershipRepository`. Quien los arma son las funciones `provide_*` de
`presentation/dependencies.py`.

**Reglas de dependencia entre módulos:** un módulo no toca las tablas de otro. Si `organizations`
necesita emails de usuarios, llama al caso de uso `users.application.GetUsersByIds`, no a la tabla `users`.
(Única excepción, consciente: las funciones `provide_*` de presentación arman los repositorios SQL de
`users` para pasárselos a esos casos de uso.)

### 3.2 Cómo viaja un pedido

Ejemplo: ana (owner) cambia el rol de bob a "Miembro".

```mermaid
sequenceDiagram
    participant Web as Web (members/page.tsx)
    participant R as members_router.py
    participant Dep as get_current_member
    participant UC as ChangeMemberRole
    participant Pm as permissions.py
    participant Repo as SqlMembershipRepository
    participant DB as PostgreSQL

    Web->>R: PATCH /api/v1/members/{id}<br/>Authorization: Bearer ...<br/>X-Organization-Id: acme
    R->>Dep: (FastAPI resuelve las dependencias)
    Dep->>Dep: get_session: abre UNA transacción
    Dep->>Dep: get_current_user: verifica el JWT y que el usuario siga activo
    Dep->>DB: set_config('app.current_user', ana)
    Dep->>Repo: ResolveMembership: ¿ana es miembro de acme?
    Note over Dep: si no es miembro → 404 (capa 1)
    Dep->>DB: set_config('app.current_org', acme)  (capa 2: RLS)
    R->>UC: execute(actor=membresía de ana, target=id, role=member)
    UC->>Pm: ¿owner puede gestionar? ¿puede dar "member"?
    UC->>Repo: bloquea los owners (FOR UPDATE), busca a bob, actualiza
    Repo->>DB: UPDATE memberships ... (RLS solo ve filas de acme)
    UC->>UC: RecordAuditEvent("membership.role_changed")
    R-->>Web: 200 {id, email, role: "member"}
    Note over Dep,DB: get_session hace COMMIT antes de responder<br/>(si algo falló: ROLLBACK)
```

Puntos clave:

- **Una transacción por pedido** (`infrastructure/database/session.py`): todo lo que hace el pedido
  se guarda junto o no se guarda nada.
- **El contexto de RLS vive dentro de esa transacción** (`set_config(..., true)`): al terminar,
  desaparece, y la conexión vuelve limpia al pool.
- **Los errores son clases** (`shared/errors.py` y `domain/errors.py` de cada módulo). Cada una sabe su
  código HTTP y su `code`; `core/exceptions.py` las convierte en
  `{"error": {"code", "message", "request_id"}}`.

### 3.3 `backend/app/` archivo por archivo

#### Arranque

| Archivo | Qué hace |
|---|---|
| `main.py` | `create_app()`: crea la app FastAPI, la conexión a la base, el mailer y el limitador de intentos (en `app.state`), registra los routers bajo `/api/v1` y los manejadores de errores. Es el punto de entrada (como `main.inc.php`). |

#### `core/`: lo que necesita cualquier pedido

| Archivo | Qué hace |
|---|---|
| `config.py` | `Settings`: lee y valida **todas** las variables de entorno (base, JWT, SMTP, límites). Si falta una obligatoria, la app no arranca. Como `conf.php`, pero tipado. |
| `dependencies.py` | Dependencias comunes: `SessionDep` (sesión de base del pedido), `SettingsDep`, `ClientIpDep` (IP del cliente). |
| `exceptions.py` | Convierte cualquier error en el JSON estándar. Agrega `Retry-After` en los 429. Los errores inesperados devuelven 500 sin mostrar detalles internos. |
| `request_context.py` | Middleware que asigna un `request_id` a cada pedido (o respeta el que llega) y lo devuelve en `X-Request-ID`. |
| `logging.py` | Logs JSON con structlog; cada línea lleva el `request_id`. |
| `health.py` | `GET /health` (el proceso vive) y `GET /ready` (además, la base responde). |
| `pagination.py` | Paginación por cursor: `?limit=&cursor=` → `{items, next_cursor}`. |
| `mail.py` | `BackgroundMail`: encola emails para mandarlos **después** de responder (el pedido no espera al SMTP). `OutgoingMailDep`. |
| `metrics.py` | **Métricas de Prometheus** (etapa 10): un procesador de structlog convierte eventos de log conocidos (`page_extracted`, `answer_generated`...) en métricas; `/metrics` en la API y un puerto propio en el worker. |
| `rate_limits.py` | Los límites de intentos (login por IP y por email, registro por IP, aceptar invitación por usuario) como dependencias de FastAPI. |

#### `shared/`: piezas chicas que usan todos

| Archivo | Qué hace |
|---|---|
| `errors.py` | Errores base: `NotFoundError` (404), `ForbiddenError` (403), `ConflictError` (409), `UnauthorizedError` (401), `TooManyRequestsError` (429)... Los módulos heredan de estos. |
| `ids.py` | `new_id()`: UUID v7 (ordenables por fecha, ADR 0002). |
| `secure_tokens.py` | `generate_token()` (256 bits al azar) y `hash_token()` (SHA-256). Se guardan hashes, nunca tokens. |
| `tenancy.py` | Interfaz `TenantContext`: "fijá el usuario / la organización activa". La implementa `infrastructure/database/tenant.py`. |
| `mail.py` | Interfaces `Mailer` y `OutgoingMail`, y el tipo `EmailMessage`. |
| `demo.py` | Ids fijos de la demo pública (organización, cuenta viewer, dueño oculto) y su slug reservado (etapa 12, ADR 0014). |
| `rate_limit.py` | Interfaz `RateLimiter` y el tipo `RateLimit(limit, window)`. |

#### `infrastructure/`: implementaciones compartidas

| Archivo | Qué hace |
|---|---|
| `database/session.py` | Motor async de SQLAlchemy y `get_session`: abre la transacción del pedido, hace COMMIT si todo salió bien y ROLLBACK si no. |
| `database/tenant.py` | `SqlTenantContext`: ejecuta `set_config('app.current_user' / 'app.current_org', ..., true)`. Es lo que leen las políticas RLS. |
| `database/base.py` | Clase base de los modelos SQLAlchemy (convención de nombres de índices y claves). |
| `database/models.py` | Importa todos los modelos para que Alembic los vea. |
| `mail/smtp.py` | `SmtpMailer` (manda por SMTP, a Mailpit en desarrollo) y `LoggingMailer` (si no hay SMTP configurado: solo anota destinatario y asunto en el log). |
| `rate_limit.py` | `InMemoryRateLimiter`: cuenta intentos en una ventana deslizante, en memoria. Alcanza con una sola instancia de la API. |
| `storage/filesystem.py` | Archivos subidos en disco (ver el módulo `documents`). |
| `queue/celery_app.py` | La app de Celery: tareas confirmadas al terminar, de a una, tiempo límite, purga diaria. |

#### `modules/users/`: cuentas

| Archivo | Qué hace |
|---|---|
| `domain/entities.py` | `User`: id, email normalizado, hash de contraseña, activo, fechas. |
| `domain/passwords.py` | Interfaz `PasswordHasher` y la regla de largo mínimo (10). |
| `domain/repository.py` | Interfaz `UserRepository`: qué consultas existen (por id, por email, varios ids, agregar). |
| `domain/errors.py` | `InvalidEmailError`, `WeakPasswordError`, `EmailAlreadyRegisteredError`. |
| `application/create_user.py` | Valida, hashea la contraseña y guarda el usuario. |
| `application/verify_credentials.py` | ¿Email y contraseña correctos? Siempre tarda lo mismo, exista o no el email (no revela qué cuentas existen). |
| `application/get_user.py` | `GetActiveUser`: el usuario, solo si sigue activo. |
| `application/get_users_by_ids.py` | Varios usuarios de una vez (para mostrar emails en la lista de miembros). |
| `application/find_user_by_email.py` | Busca por email (para saber si un invitado ya es miembro). |
| `infrastructure/argon2_hasher.py` | Hashea con Argon2id (como `password_hash()` de PHP, pero más resistente a ataques con GPU). |
| `infrastructure/models.py` | Tabla `users`. |
| `infrastructure/sql_repository.py` | `SqlUserRepository`: las consultas SQL. |

#### `modules/auth/`: sesiones (ADR 0004)

| Archivo | Qué hace |
|---|---|
| `domain/tokens.py` | Qué lleva el token de acceso (`AccessClaims`: usuario, vencimiento) y la interfaz para firmarlo y leerlo. |
| `domain/refresh_tokens.py` | `RefreshToken`: el token largo, con su *familia* (todos los que salen de un mismo login) y si ya fue reemplazado. |
| `domain/errors.py` | `InvalidCredentialsError`, `InvalidTokenError`, `RefreshTokenReuseError`... |
| `application/register.py` | Crea usuario + organización (quedás owner), **o** usuario + aceptar invitación. Todo en la misma transacción. |
| `application/login.py` | Revisa el límite por email, verifica credenciales, audita y emite la sesión. |
| `application/issue_session.py` | Emite el par: token de acceso (JWT, 15 min) + token de refresco (al azar, 14 días; se guarda su hash). |
| `application/refresh_session.py` | Cambia un token de refresco por uno nuevo (**rotación**). Si llega uno ya usado, alguien lo copió: revoca toda la familia. |
| `application/logout.py` | Revoca la familia del token actual. |
| `infrastructure/jwt_codec.py` | Firma y verifica los JWT (HS256, con emisor, audiencia y vencimiento). |
| `infrastructure/models.py` | Tabla `refresh_tokens`. |
| `infrastructure/sql_repository.py` | Consultas de `refresh_tokens` (con bloqueo de fila al rotar). |
| `presentation/router.py` | `POST /auth/register`, `/login`, `/refresh`, `/logout`, `GET /auth/me` y `GET /auth/registration` (si el registro está abierto, para ocultar el link). Revisa el campo trampa (honeypot). |
| `presentation/schemas.py` | Forma del JSON de entrada y salida (`RegisterRequest`, `LoginRequest`, `TokenResponse`...). |
| `presentation/cookies.py` | Pone y borra la cookie `refresh_token` (HttpOnly, Secure, SameSite=Lax, solo para `/api/v1/auth`) y la cookie `csrf_token`. |
| `presentation/csrf.py` | Protección CSRF: rechaza pedidos de otro origen y exige que el header `X-CSRF-Token` coincida con la cookie. |
| `presentation/dependencies.py` | Arma los casos de uso (`provide_*`) y define **`CurrentUserDep`** (¿quién sos?) y **`CurrentMemberDep`** (¿sos miembro de la organización del header?). |

#### `modules/organizations/`: empresas, miembros e invitaciones (ADR 0003)

| Archivo | Qué hace |
|---|---|
| `domain/entities.py` | `Organization` (nombre, slug) y validación del slug. |
| `domain/roles.py` | Los 4 roles y su orden: owner > admin > member > viewer. |
| `domain/permissions.py` | **Las reglas de autorización**: qué puede hacer cada rol (`ensure_permission`), a quién puede gestionar (`can_manage`), qué rol puede dar (`can_grant`, `can_invite_as`) y que siempre quede un owner (`ensure_an_owner_remains`). |
| `domain/membership.py` | `Membership`: usuario + organización + rol. |
| `domain/invitation.py` | `Invitation`: email, rol, hash del token, vencimiento (7 días) y estado (`pending`, `expired`, `accepted`, `revoked`). |
| `domain/repository.py` | Interfaces de los repositorios de organizaciones, membresías e invitaciones. |
| `domain/errors.py` | `OrganizationNotFoundError` (404), `PermissionDeniedError` (403), `LastOwnerError` (409), `InvitationExpiredError`... |
| `application/create_organization.py` | Crea la organización y te deja como owner. |
| `application/get_organization.py` | `GetOrganization` (una, con mi rol) y `ListMyOrganizations` (todas las mías). |
| `application/resolve_membership.py` | ¿Este usuario es miembro de esta organización? Si no → 404. Lo usa `CurrentMemberDep`. |
| `application/manage_members.py` | `ListMembers`, `ChangeMemberRole`, `RemoveMember`. Orden de los controles: permiso (403) → existe (404) → rango (403) → último owner (409). |
| `application/invitations.py` | `CreateInvitation` (genera el token, guarda el hash, arma el link y encola el email), `ListInvitations`, `RevokeInvitation`, `AcceptInvitation`. |
| `infrastructure/models.py` | Tablas `organizations`, `memberships`, `invitations`. |
| `infrastructure/sql_repository.py` | Consultas SQL. `count_owners_for_update` bloquea las filas de los owners para que dos pedidos simultáneos no dejen la empresa sin owner. |
| `presentation/router.py` | `GET/POST /organizations` y `GET /organizations/{id}`. |
| `presentation/members_router.py` | `GET /members`, `PATCH /members/{id}`, `DELETE /members/{id}`. |
| `presentation/demo_router.py` | `GET /demo`: la cuenta pública de la demo, si `DEMO_PASSWORD` está configurada (etapa 12). |
| `presentation/invitations_router.py` | `POST/GET /invitations`, `DELETE /invitations/{id}`, `POST /invitations/accept`. |
| `presentation/schemas.py` | JSON de entrada y salida (`MemberRead`, `InvitationCreate`, `CreatedInvitationRead`...). |
| `presentation/dependencies.py` | Arma los casos de uso de este módulo. |

#### `modules/audit/`: registro de acciones

| Archivo | Qué hace |
|---|---|
| `domain/entities.py` | `AuditEvent` y la lista de acciones (`AuditAction`: login, login fallido, cambio de rol, invitación...). |
| `domain/repository.py` | Interfaz: solo `add`. |
| `application/record_audit_event.py` | `RecordAuditEvent`: lo llaman los otros módulos para dejar constancia. |
| `infrastructure/models.py`, `sql_repository.py` | Tabla `audit_logs`. El rol `app` solo puede insertar: ni la API puede borrar o editar el historial. |

#### `modules/documents/`: archivos de cada organización (etapa 4, ADR 0006)

| Archivo | Qué hace |
|---|---|
| `domain/entities.py` | `Document` (lo que se ve en la lista: título, estado) y `DocumentVersion` (cada archivo subido: nombre, tipo, tamaño, páginas, SHA-256, clave de almacenamiento). `FileKind` (pdf, docx, txt, md), `StagedUpload` (archivo recibido y todavía no validado), `clean_filename` y `title_from_filename`. |
| `domain/errors.py` | `DocumentNotFoundError` (404), `UnsupportedFileTypeError` y `FileTypeMismatchError` (415), `FileTooLargeError` (413), `EncryptedFileError`, `CorruptFileError`, `TooManyPagesError` (422), `DuplicateDocumentError` (409, con el id del existente en `details`). |
| `domain/repository.py` | Interfaces `DocumentRepository`, `PurgeQueue` y `FileInspector`. |
| `application/upload_document.py` | `UploadDocument` y `UploadDocumentVersion`: permiso → (existe) → tipo real → duplicado → guardar filas → mover el archivo → auditar. |
| `application/read_documents.py` | `ListDocuments` (paginado por cursor), `GetDocument` (con versiones y quién subió cada una) y `DownloadDocument` (audita cada descarga). |
| `application/delete_document.py` | `DeleteDocument` (borrado lógico + archivos a la cola de purga) y `PurgeDeletedDocuments` (borra archivos y filas vencidos). |
| `infrastructure/file_inspector.py` | `LibmagicFileInspector`: decide el tipo por los bytes; PyMuPDF para páginas y contraseña de PDF, `zipfile` para DOCX (y ZIP bombs). |
| `infrastructure/uploads.py` | `staged_upload`: copia el archivo subido a disco en pedazos, contando bytes (corta al pasar el límite) y calculando el SHA-256; si nadie lo mueve, lo borra al salir. |
| `infrastructure/models.py` | Tablas `documents`, `document_versions` (índice único parcial de SHA-256 por organización) y `document_purge_queue`. |
| `infrastructure/sql_repository.py` | Consultas SQL; convierte la violación del índice de SHA-256 en `DuplicateDocumentError`. |
| `presentation/router.py` | `POST/GET /documents`, `GET /documents/{id}`, `POST /documents/{id}/versions`, `GET /documents/{id}/download`, `DELETE /documents/{id}`. |
| `presentation/schemas.py`, `dependencies.py` | JSON de entrada y salida; arma los casos de uso (`StorageDep` sale de `app.state.storage`). |

Piezas compartidas que sumó esta etapa:

| Archivo | Qué hace |
|---|---|
| `shared/storage.py` | Interfaz `StorageBackend` y las claves `{organization_id}/{uuid}` (validadas: sin *path traversal*). |
| `infrastructure/storage/filesystem.py` | `FilesystemStorage`: guarda en el volumen `documents`, permisos `0600`, lectura en pedazos. |
| `core/body_limit.py` | Middleware que rechaza cuerpos más grandes que el máximo (413) antes de leerlos. |
| `jobs/purge_documents.py` | Comando `python -m app.jobs.purge_documents` para correr una vez por día. |

#### `modules/extraction/`: leer y limpiar el texto (etapa 5, ADR 0007)

| Archivo | Qué hace |
|---|---|
| `domain/text.py` | `TextBlock` (párrafo o título, con su página) y `PageText` (una página, si necesita OCR). |
| `domain/normalization.py` | Limpieza: Unicode (ligaduras), palabras cortadas al final de línea, saltos de línea, espacios, y **encabezados y pies repetidos** en la mayoría de las páginas. |
| `domain/headings.py` | Reconoce títulos en texto plano: Markdown (`#`), "CLÁUSULA…", "Artículo 5", "3.2 Alcance", líneas cortas en mayúsculas. |
| `infrastructure/readers.py` | `FileTextExtractor` (desde la etapa 9 descarta el texto invisible de los PDF: blanco, transparente o < 1 pt, `is_hidden_span`): abre PDF (PyMuPDF; títulos por tamaño de letra; OCR con Tesseract para páginas escaneadas), DOCX (python-docx; estilos "Título N" y tablas), TXT y Markdown. Lee de a una página. |

#### `modules/ingestion/`: trabajos, fragmentos y el pipeline (etapa 5, ADR 0007)

| Archivo | Qué hace |
|---|---|
| `domain/chunking.py` | **Corta en fragmentos**: primero por títulos, después por tamaño (~450 tokens), con un solapamiento chico; cada fragmento guarda sección y páginas. Funciones puras. |
| `domain/jobs.py` | `ProcessingJob` y sus estados (`pending` → `extracting` → `ocr` → `chunking` → `ready` / `failed`), el turno (`LEASE`) y cuándo un trabajo está trabado. |
| `domain/ports.py` | Interfaces: `JobRepository`, `ChunkRepository`, `DocumentGateway` (lo que pide a documents), `ProcessingUnitOfWork`, `TextExtractor`, `LocalFiles`, `JobQueue`. |
| `application/process_version.py` | `ProcessDocumentVersion` (lo corre el worker): toma el trabajo → verifica la versión → lee página por página con latido → OCR → limpia → fragmenta → guarda todo en una transacción. Loguea el tiempo por página. |
| `application/jobs.py` | `ScheduleProcessing` (crea o reinicia el trabajo y lo encola), `GetProcessingStatus` (y re-encola si está trabado), `ReprocessDocument`, `ListChunks`. |
| `infrastructure/models.py`, `sql_repository.py` | Tablas `processing_jobs` y `document_chunks`; la toma del trabajo es un solo UPDATE; `SqlUnitOfWorkFactory` abre transacciones cortas dentro de una organización. |
| `infrastructure/job_queue.py` | `CeleryJobQueue` (manda la tarea a Valkey) y `LoggingJobQueue` (sin broker: no hace nada). |
| `presentation/router.py` | `GET /documents/{id}/processing`, `POST /documents/{id}/reprocess`, `GET /documents/{id}/chunks`. |
| `presentation/tasks.py` | Las tareas de Celery: `ingestion.process_version` (con reintentos a 1, 2 y 4 minutos) y `documents.purge_deleted`. |

Piezas compartidas que sumó esta etapa: `infrastructure/queue/celery_app.py` (configuración de Celery),
`core/jobs.py` (encola después de la respuesta, o sea, después del commit), `worker.py` (punto de
arranque del worker) y `documents/application/ingestion_gateway.py` (lo que documents le ofrece a ingestion).

```mermaid
sequenceDiagram
    participant Web
    participant API
    participant DB as PostgreSQL
    participant Q as Valkey
    participant W as Worker

    Web->>API: POST /documents (archivo)
    API->>DB: documento + versión + trabajo "pending" (una transacción)
    API-->>Web: 201
    API->>Q: encola (después del commit)
    Q->>W: tarea (organización, trabajo)
    W->>DB: toma el trabajo (turno de 3 min)
    loop cada página
        W->>W: lee el texto (u OCR)
        W->>DB: latido: páginas hechas, turno renovado
    end
    W->>DB: fragmentos + trabajo "ready" + documento "ready" (una transacción)
    Web->>API: GET /documents/{id}/processing (cada 2 s)
    API-->>Web: estado y progreso
```

#### `modules/knowledge/`: búsqueda (etapa 6, ADR 0008) y respuestas con citas (etapa 7, ADR 0009)

| Archivo | Qué hace |
|---|---|
| `domain/search.py` | `SearchMode` (híbrida, significado, palabras), `ChunkMatch` (con su `position` en el documento), `SearchHit` y el puerto `ChunkSearch`. |
| `domain/context.py` | `build_context`: elige los mejores fragmentos dentro del presupuesto de tokens (`RAG_CONTEXT_TOKENS`), une los contiguos sin repetir el solapamiento y los numera `[1]`, `[2]`… Pieza clave. |
| `domain/citations.py` | `MarkerFilter`: revisa cada `[n]` de la respuesta **mientras llega**; deja los que apuntan a un fragmento entregado y borra los inventados (y los informa). Pieza clave. |
| `domain/followup.py` | **Preguntas de seguimiento** (etapa 8): `followup_search_text` suma la pregunta anterior al texto de búsqueda si la nueva tiene hasta 6 palabras (medido con `eval_followups`, ADR 0010). Pieza clave. |
| `domain/output_guard.py` | **Filtro de salida** (etapa 9): saca HTML e imágenes Markdown del texto mientras llega, antes del filtro de citas. Pieza clave. |
| `domain/excerpt.py` | **Fragmento citado**: de cada fuente elige las 1 o 2 oraciones que más comparten raíces de palabras con las oraciones de la respuesta que la citan (no el principio del fragmento). Sin coincidencias, el principio. Pieza clave. |
| `domain/answer.py` | Lo que sale de una respuesta, en orden: `Queued`, `Token`, `CitationsReady` (con `Citation`: documento, páginas y extracto) y `Done`. |
| `application/search_documents.py` | `SearchDocuments`: corre la búsqueda por significado y/o por palabras (30 candidatos cada una) y las fusiona con RRF **ponderado**: el significado pesa 1 y las palabras `SEARCH_TEXT_WEIGHT` (0,05, medido en `docs/evaluation/`, ADR 0016). Sin modelo de embeddings, cae a palabras y lo avisa. Devuelve también la similitud del fragmento más cercano (para el umbral). |
| `application/prompt.py` | El prompt: reglas fijas en el mensaje de sistema (con un ejemplo de cita) y los fragmentos como **datos** entre etiquetas `<fragmento>`, con las etiquetas falsas desactivadas. |
| `application/answer_question.py` | `AnswerQuestion`: `prepare` (permiso, búsqueda, umbral `RAG_MIN_SCORE`, contexto) y `stream` (turno en la cola, generación, filtro de citas, registro en logs). Bajo el umbral responde «no encontré evidencia» **sin llamar al modelo**. |
| `infrastructure/sql_search.py` | `SqlChunkSearch`: por significado con pgvector (índice HNSW del modelo, búsqueda iterativa) y por palabras con `documind_es` (español, sin tildes, palabras unidas con OR). El filtro por organización y documentos va **dentro** de la consulta. Única lectura entre módulos (solo lectura, ADR 0008). |
| `presentation/router.py` | `GET /api/v1/search?q=&mode=&limit=&document_id=`. |
| `presentation/chat_router.py` | `POST /api/v1/chat` por Server-Sent Events (sin guardar nada; el chat con historial es `conversations`): `queued`, `token`, `citations`, `done` (o `error`). Los errores normales (401, 403, 422, 429, 503) salen antes de abrir el stream. Límite por usuario (`CHAT_LIMIT_PER_USER_PER_MINUTE`). |

Una pregunta, de punta a punta:

```mermaid
sequenceDiagram
    participant Web
    participant API as API (chat_router)
    participant UC as AnswerQuestion
    participant DB as PostgreSQL
    participant Q as GenerationQueue
    participant LLM as Ollama
    Web->>API: POST /api/v1/chat {question}
    API->>UC: prepare
    UC->>DB: búsqueda híbrida (filtrada por organización)
    alt similitud < RAG_MIN_SCORE
        UC-->>Web: token "No encontré evidencia…", citations [], done
    else hay evidencia
        UC->>Q: pide turno
        Q-->>Web: queued {position} (si hay que esperar)
        UC->>LLM: reglas + fragmentos numerados + pregunta
        loop cada pedazo
            LLM-->>UC: texto
            UC-->>Web: token (sin citas inventadas)
        end
        UC-->>Web: citations (documento, páginas, extracto), done
    end
```

#### `modules/conversations/`: historial del chat (etapa 8, ADR 0010)

| Archivo | Qué hace |
|---|---|
| `domain/entities.py` | `Conversation` (de una persona en una organización, con su alcance: todos los documentos o algunos), `Message` (pregunta o respuesta, con estado `streaming` → `complete` / `stopped` / `interrupted` / `failed` y la valoración; `status_after_stream` y `STOPPABLE`: el fin del stream nunca pisa un «Detener» y «Detener» nunca toca una respuesta terminada), `SavedCitation`, `Turn` y el título a partir de la primera pregunta. |
| `domain/repository.py` | Interfaces `ConversationRepository` (siempre filtra por organización **y** persona) y `AnswerRecorder` (completa una respuesta en su propia transacción). |
| `domain/errors.py` | `ConversationNotFoundError` (404, también para la de otro miembro), `FeedbackOnlyForAnswersError` y `StopOnlyForAnswersError` (422)... |
| `application/manage_conversations.py` | `StartConversation`, `ListConversations`, `GetConversation`, `UpdateConversation` (título y alcance), `DeleteConversation`, `RateAnswer`, `StopAnswer` (la persona apretó Detener) y `ListNotHelpfulAnswers`. |
| `application/send_message.py` | `SendMessage`: `prepare` (conversación tuya → turno anterior → `AnswerQuestion.prepare` con alcance y pregunta anterior → guarda la pregunta y la respuesta vacía) y `stream` (los eventos de `knowledge` más un primer `MessageStarted`; al terminar, aunque se corte, guarda lo escrito). |
| `infrastructure/models.py`, `sql_repository.py` | Tablas `conversations`, `messages`, `citations`. `SqlAnswerRecorder` abre una transacción corta con RLS y se protege de la cancelación (como `ignore_user_abort` de PHP, solo para ese bloque). |
| `presentation/router.py` | `POST/GET /conversations`, `GET/PATCH/DELETE /conversations/{id}`, `POST /conversations/{id}/messages` (SSE) `PUT .../messages/{mid}/feedback` y `POST .../messages/{mid}/stop`. Commitea dentro de `prepare_message`, antes de que arranque el stream. |
| `presentation/dependencies.py` | Arma los casos de uso y, solo para la cuenta demo, `demo_visitor`: la cookie `HttpOnly` que hace privado el historial de cada navegador (el repositorio filtra también por `demo_visitor_id`, ADR 0015). |

Piezas que sumó esta etapa: `jobs/export_feedback.py` (respuestas «no útil» de una organización en JSON,
para revisarlas y sumarlas al dataset).

#### `modules/analytics/`: números de uso para admins (etapa 10, ADR 0012)

| Archivo | Qué hace |
|---|---|
| `domain/overview.py` | `Overview`: preguntas por día (con ceros), respondidas, sin evidencia, valoraciones, personas, documentos procesados y preguntas sin respuesta sin autor. |
| `application/get_overview.py` | `GetOverview`: permiso `VIEW_ANALYTICS` (owner, admin) y junta lo que dan `conversations.application.usage.GetQuestionUsage` e `ingestion.application.usage.GetProcessingUsage`. |
| `presentation/router.py` | `GET /api/v1/analytics/overview?days=7\|30\|90`. |

Cada módulo da sus números con su propia consulta: `conversations/infrastructure/sql_stats.py` y
`ingestion/infrastructure/sql_stats.py` (interfaces en `domain/stats.py` de cada uno).

#### `app/ai/`: IA local, detrás de interfaces

| Archivo | Qué hace |
|---|---|
| `providers/embeddings.py` | `EmbeddingProvider` (interfaz) y los modelos conocidos (`bge-m3` 1024, `paraphrase-multilingual` 768). |
| `providers/llm.py` | `LLMProvider` (interfaz): mensajes de entrada, texto de salida en pedazos (`stream`) y `warm_up` para cargar el modelo. |
| `providers/ollama.py` | `OllamaEmbeddingProvider` (`/api/embed`, en tandas, valida la forma de los vectores) y `OllamaLLMProvider` (`/api/chat` en streaming, con `keep_alive`, tamaño de contexto e hilos (`LLM_NUM_THREAD`) iguales en cada pedido, para no recargar el modelo). |
| `providers/factory.py` | Arma los proveedores según `OLLAMA_URL`, `EMBEDDING_MODEL` y `LLM_MODEL` (sin `OLLAMA_URL`: ninguno). |
| `concurrency.py` | `GenerationQueue`: como mucho `LLM_MAX_CONCURRENCY` respuestas a la vez; el resto espera en orden y ve su posición. Con la fila llena, 429. En memoria (la API corre en un solo proceso). |
| `retrieval/fusion.py` | **Reciprocal Rank Fusion**: combina rankings por posición (`peso / (60 + posición)`). Pieza clave. |
| `evaluation/metrics.py` | recall@k y MRR. |

#### `backend/evaluation/`: dataset y scripts de evaluación

| Archivo | Qué hace |
|---|---|
| `build_corpus.py` | Baja las leyes de Infoleg (con pausa e identificándose) y las pasa a PDF con páginas fijas. `corpus/manifest.json` guarda origen, fecha y SHA-256. |
| `corpus/*.pdf` | Las 12 leyes. |
| `questions.json` | 79 preguntas: documento, artículo, frase exacta (`anchor`) y página esperada; 11 sin respuesta. |
| `dataset.py` | Carga las preguntas y calcula o verifica la página buscando la frase con el lector de la app. |
| `eval_retrieval.py` | Carga el corpus en una organización temporal de la base de tests, calcula embeddings y mide recall@5, recall@10, MRR, «en contexto» (si el fragmento correcto llega al modelo) y latencia por modo y modelo; `--text-weight` y `--chunk-tokens` para experimentos. Escribe `results/retrieval.json` y el informe en `docs/evaluation/`. |
| `eval_answers.py` | Calibra el umbral `RAG_MIN_SCORE` con las 79 preguntas y compara modelos de lenguaje respondiendo una muestra con `AnswerQuestion`: si responde, si cita la página correcta, si dice «no encontré», velocidad y RAM. Escribe `results/answers.json` (con cada respuesta) y el informe. Usa el Ollama del contenedor (`127.0.0.1:11435`). |
| `followups.json`, `eval_followups.py` | 22 preguntas de seguimiento («¿y cuándo es válida?») y 30 cambios de tema: mide qué texto de búsqueda conviene (etapa 8). |
| `injection.py`, `eval_injection.py` | 8 documentos con prompt injection y la evaluación con el modelo real por HTTP (local o desplegado) (etapa 9). |
| `load_chat.py` | Manda varias preguntas a la vez al entorno levantado y muestra la cola, los tiempos y la RAM. |

#### Módulos vacíos (se llenan más adelante)

| Carpeta | Etapa | Para qué |
|---|---|---|
| `ai/` (resto) | 9 | Reranking, solo si mejora la evaluación. |

#### `jobs/` y `demo_documents/`

| Archivo | Qué hace |
|---|---|
| `jobs/purge_documents.py` | Purga diaria de archivos borrados. |
| `jobs/export_feedback.py` | Respuestas «no útil» en JSON para el dataset (etapa 8). |
| `jobs/reset_demo.py` | Crea o resetea la demo pública; también corre cada noche en el worker (etapa 12). |
| `demo_documents/` | Las 4 leyes públicas de la demo. |

#### `dev/`: solo para desarrollo

| Archivo | Qué hace |
|---|---|
| `seed.py` | Carga usuarios de prueba (Acme y Globex). Se niega a correr fuera de `APP_ENV=development`. |
| `openapi.py` | Exporta el contrato de la API (`frontend/openapi.json`) sin necesitar base de datos. |

### 3.4 Base de datos

| Archivo | Qué hace |
|---|---|
| `alembic.ini`, `migrations/env.py` | Configuración de Alembic (las migraciones corren con el rol `migrator`). |
| `migrations/versions/0001_initial_organizations.py` | Tabla `organizations`. |
| `migrations/versions/0002_identity_tables.py` | `users`, `memberships`, `refresh_tokens`, `audit_logs`, `invitations`. |
| `migrations/versions/0003_row_level_security.py` | Activa RLS (`ENABLE` + `FORCE`) y crea las políticas y las funciones `current_org_id()` / `current_user_id()`. Da permisos al rol `app`. |
| `migrations/versions/0006_search.py` | `unaccent` + configuración `documind_es`, `chunk_embeddings` (RLS, un índice HNSW por modelo) y el estado `embedding`. |
| `migrations/versions/0005_processing.py` | `processing_jobs` y `document_chunks` (con `tsv` en español e índice GIN), con RLS. |
| `migrations/versions/0007_conversations.py` | `conversations`, `messages` y `citations`, con RLS. |
| `migrations/versions/0008_demo_visitor.py` | `conversations.demo_visitor_id`: historial de la demo por navegador (ADR 0015). |
| `migrations/versions/0009_message_interrupted.py` | Estado `interrupted` en `messages` (respuesta cortada por la conexión, distinta de «Detener»). El downgrade lo vuelve `stopped`. |
| `migrations/versions/0004_documents.py` | `documents`, `document_versions` (con RLS) y `document_purge_queue` (sin RLS a propósito, ADR 0006). |

```mermaid
erDiagram
    organizations ||--o{ memberships : tiene
    users ||--o{ memberships : "pertenece vía"
    organizations ||--o{ invitations : emite
    users ||--o{ refresh_tokens : "sesiones de"
    organizations ||--o{ audit_logs : registra
    organizations ||--o{ documents : guarda
    documents ||--|{ document_versions : "versiones"
    document_versions ||--o| processing_jobs : "se procesa en"
    document_versions ||--o{ document_chunks : "se divide en"
    document_chunks ||--o{ chunk_embeddings : "un vector por modelo"
    users ||--o{ audit_logs : "actor de"
    users ||--o{ conversations : "pregunta en"
    conversations ||--o{ messages : "pregunta y respuesta"
    messages ||--o{ citations : "cita"
    documents |o--o{ citations : "citado en"
```

**Quién ve qué (RLS):** con `app.current_org = X`, `memberships`, `invitations` y `audit_logs` solo
devuelven filas de X, aunque la consulta se olvide del `WHERE`. `users` y `refresh_tokens` no tienen
RLS (no son datos de una empresa; ver ADR 0003).

### 3.5 Tests (`backend/tests/`)

| Carpeta / archivo | Qué prueba |
|---|---|
| `fakes.py` | Repositorios en memoria y relojes falsos para los tests unitarios. |
| `conftest.py`, `db.py` | Configuración común: base de tests, limpieza entre tests. |
| `unit/` | Reglas y casos de uso **sin base de datos** (rápidos): permisos, tokens, invitaciones, límites, config. |
| `integration/` | La API de verdad contra PostgreSQL: registro, login, miembros, invitaciones, límites, seed. `api_helpers.py` y `factories.py` arman escenarios (por ejemplo, Acme con un miembro por rol). |
| `security/` | Aislamiento: RLS (`test_rls.py`), una empresa no ve datos de otra (`test_tenant_isolation.py`), el rol `app` no puede saltarse RLS (`test_database_roles.py`). |

---

## 4. Contrato entre backend y frontend

```mermaid
flowchart LR
    S["schemas Pydantic<br/>(presentation/schemas.py)"] --> O["uv run python -m app.dev.openapi<br/>→ frontend/openapi.json"]
    O --> G["pnpm gen:api<br/>→ src/lib/api/schema.ts"]
    G --> C["api.GET / api.POST<br/>(tipados)"]
```

- Los schemas de la API generan `openapi.json`, y de ahí sale `schema.ts` con los tipos de TypeScript.
- Si el backend cambia un campo y no se regenera, **TypeScript no compila** y el CI falla.
- Equivalente en PHP: es como si los formularios supieran de antemano qué columnas acepta cada endpoint.

---

## 5. Frontend (`frontend/`)

### 5.1 Cómo se arma una página

```mermaid
flowchart TB
    L["app/layout.tsx<br/>(HTML base)"] --> P["providers.tsx<br/>TanStack Query + AuthProvider"]
    P --> PUB["login/ register/ invitations/accept/<br/>(públicas, PublicPage)"]
    P --> PRIV["(app)/layout.tsx<br/>¿hay sesión? si no → /login"]
    PRIV --> SH["AppShell<br/>(barra lateral)"]
    SH --> PG["members/ invitations/ organizations/new/"]
    PG -->|"useQuery / useMutation"| API["lib/api/client.ts"]
    API --> AF["auth-fetch.ts<br/>agrega Bearer, reintenta tras 401"]
    AF --> SS["session.ts<br/>token en memoria, refresh único"]
```

### 5.2 Archivo por archivo

#### `src/app/`: cada carpeta es una URL

| Ruta | URL | Qué hace |
|---|---|---|
| `layout.tsx` | todas | HTML base, idioma y título. |
| `providers.tsx` | todas | Activa TanStack Query (caché de pedidos) y `AuthProvider` (sesión). |
| `globals.css` | todas | Tailwind y los colores del tema (claro y oscuro). |
| `page.tsx` | `/` | Redirige a `/members`. |
| `login/page.tsx` | `/login` | Formulario de entrada. Después vuelve a la página de `?next=`. |
| `register/page.tsx` | `/register` | Crea cuenta + empresa. |
| `invitations/accept/page.tsx` | `/invitations/accept#...` | Lee el token del `#` una sola vez, lo borra de la barra de direcciones y deja aceptar (con cuenta existente o nueva). |
| `(app)/layout.tsx` | zona privada | Sin sesión → `/login?next=...`. Con sesión → `AppShell`. Los paréntesis agrupan sin agregar nada a la URL. |
| `(app)/documents/page.tsx` | `/documents` | **Página de inicio**: zona para arrastrar archivos (con barra de progreso) y lista paginada. |
| `(app)/documents/[id]/page.tsx` | `/documents/<id>` | Detalle: versiones, descargar, subir versión nueva, borrar. |
| `(app)/search/page.tsx` | `/search` | Búsqueda: modo (híbrida, por significado, por palabras), resultados con documento, sección, páginas y términos resaltados. |
| `(app)/ask/page.tsx` | `/ask?c=<id>` | Preguntar: historial de conversaciones a la izquierda y el chat (`features/chat/`). |
| `(app)/analytics/page.tsx` | `/analytics` | Analíticas (owner y admin): totales, preguntas por día, sin respuesta y documentos. |
| `(app)/members/page.tsx` | `/members` | Lista de miembros, cambio de rol y quitar. |
| `(app)/invitations/page.tsx` | `/invitations` | Invitar, ver y revocar invitaciones. |
| `(app)/organizations/new/page.tsx` | `/organizations/new` | Crear otra organización. |

#### `src/components/`

| Archivo | Qué hace |
|---|---|
| `ui/*` | Componentes base de shadcn/ui (botón, input, tabla, tarjeta, alerta, select). |
| `brand.tsx` | Logo e ilustración del login (SVG dibujado a mano). |
| `form.tsx` | `Field` (label + input), `ErrorMessage` y `PublicPage` (pantalla dividida del login). |
| `app-shell.tsx` | Barra lateral: selector de organización, menú, usuario y "Salir". |
| `people.tsx` | `Avatar` (iniciales), `RoleBadge` (rol con color) y `PageHeader`. |
| `members-table.tsx` | Tabla de miembros; muestra controles solo donde la API los permitiría. |
| `processing.tsx` | `ProcessingPanel` (pasos del procesamiento, consulta cada 2 s hasta terminar, Reprocesar) y `ChunkList` (fragmentos con sección y páginas). |
| `documents.tsx` | `DocumentUploader` (arrastrar, cola de subidas, progreso, link al duplicado), íconos y etiquetas de tipo y estado. |
| `login-form.tsx` | Formulario de login (se reusa en aceptar invitación). |
| `demo.tsx` | Botón «Probar la demo» del login y aviso de demo dentro de la app (etapa 12). |
| `honeypot.tsx` | Campo invisible contra bots (ADR 0005). |

#### `src/lib/`

| Archivo | Qué hace |
|---|---|
| `api/schema.ts` | **Generado**: tipos de todos los endpoints. No se edita a mano. |
| `api/client.ts` | Cliente `api` tipado, `unwrap` (devuelve los datos o lanza `ApiError`), `errorMessage`, `inOrganization(id)` (agrega el header `X-Organization-Id`). |
| `api/session.ts` | `SessionStore`: el token de acceso **solo en memoria** y `refresh()` con una sola renovación aunque la pidan varios pedidos a la vez. |
| `api/auth-fetch.ts` | Envuelve `fetch`: agrega `Authorization: Bearer`, y ante un 401 renueva una vez y repite el pedido. |
| `api/organization-store.ts` | Recuerda la organización elegida (localStorage) y avisa cuando cambia. |
| `auth.tsx` | `AuthProvider` y `useAuth()`: al abrir la web intenta renovar la sesión con la cookie; `startSession`, `logout`. |
| `organizations.tsx` | `useOrganizations()` y `useActiveOrganization()` (lee la organización elegida con `useSyncExternalStore`). |
| `roles.ts` | Qué botones mostrar según el rol. **La regla real la aplica la API** (`permissions.py`). |
| `registration.ts` | `useRegistrationOpen()`: el login y `/register` ocultan el alta de empresas si el servidor la tiene cerrada. |
| `documents.ts` | `uploadDocument` (XMLHttpRequest para tener progreso, renueva la sesión ante un 401), `downloadDocument` (pide el archivo con la sesión y se lo da al navegador), formatos y permisos de documentos. |
| `search.ts` | Resalta en el resultado las palabras de la búsqueda (sin tildes ni mayúsculas). |
| `markdown.ts` | Parser de Markdown seguro (etapa 9): devuelve bloques y piezas, nunca HTML. |
| `highlight.ts` | Qué partes de la página resaltar: las que están en el extracto citado (sin tildes ni mayúsculas, salteando pedazos muy cortos), y `citedPage`: en qué página de una cita de varias está el extracto. |
| `chat.ts` | `askQuestion` (con `conversationId`, pregunta dentro de la conversación): manda la pregunta y lee el stream de Server-Sent Events a mano (`EventSource` no permite POST ni el token), con `SseParser` (eventos cortados en cualquier lugar, comentarios de keep-alive). `splitCitations` separa las marcas `[n]` del texto. |
| `slug.ts`, `invitation-link.ts` | Generar el slug desde el nombre; leer el `#organization=..&token=..` del link. |

#### `src/features/`

| Archivo | Qué hace |
|---|---|
| `chat/chat.tsx` | El chat: mensajes guardados, la respuesta en vivo (eventos SSE), Detener (que avisa al servidor), Reintentar en las respuestas interrumpidas, «Terminando la respuesta…», alcance de la conversación nueva, borrar, fuentes y botones útil / no útil. |
| `chat/conversation-list.tsx` | Historial de conversaciones (paginado), con fecha corta (`shortWhen`). |
| `chat/scope-picker.tsx` | Todos los documentos o una selección; `scopeLabel` para el encabezado. |
| `chat/source-panel.tsx` | Panel de la cita: documento, páginas, fragmento resaltado y, si es PDF, la página. |
| `chat/pdf-page.tsx` | Una página del PDF con pdf.js (se carga solo al abrir una cita; el worker lo sirve la propia app), abierta en la página donde está el extracto, con el texto citado resaltado en la capa de texto. |

| `chat/answer-markdown.tsx` | Dibuja el Markdown seguro de una respuesta (etapa 9): nunca HTML, links como texto, imágenes omitidas. |
| `analytics/questions-chart.tsx` | Gráfico de barras de preguntas por día (SVG propio, tooltip y tabla accesible). | Los documentos viven en `app/(app)/documents/`,
`components/documents.tsx` y `lib/documents.ts`.

#### Configuración

| Archivo | Qué hace |
|---|---|
| `next.config.ts` | Salida `standalone` (imagen chica), **reenvío de `/api/*` a la API** (hasta 30 MB por pedido: Next.js corta en 10 MB si no se configura), cabeceras de seguridad. |
| `package.json`, `pnpm-lock.yaml`, `.npmrc` | Dependencias con versión exacta. |
| `tsconfig.json`, `eslint.config.mjs` | TypeScript estricto y lint. |
| `vitest.config.ts`, `vitest.setup.ts` | Tests del frontend (`*.test.ts(x)` junto a cada archivo). |

---

## 6. Flujos completos

### 6.1 Login y renovación de la sesión

```mermaid
sequenceDiagram
    participant N as Navegador
    participant API as API
    participant DB as PostgreSQL

    N->>API: POST /auth/login {email, password}
    API->>API: límite por IP y por email
    API->>DB: busca usuario, verifica Argon2
    API->>DB: guarda hash del refresh token (familia nueva)
    API-->>N: {access_token} + cookies refresh_token (HttpOnly) y csrf_token
    Note over N: el access token queda solo en memoria (session.ts)

    N->>API: GET /members (Bearer vencido)
    API-->>N: 401
    N->>API: POST /auth/refresh + cookie + X-CSRF-Token
    API->>DB: marca el viejo como reemplazado, guarda el nuevo
    API-->>N: {access_token nuevo} + cookie nueva
    N->>API: repite GET /members
```

Si se recarga la página, el token en memoria se pierde: `AuthProvider` llama a `/auth/refresh`
con la cookie y la sesión sigue. Si alguien usa un refresh token ya reemplazado, la API revoca
toda la familia (las dos copias dejan de servir).

### 6.2 Invitación

1. Un owner o admin crea la invitación: `CreateInvitation` genera un token al azar, **guarda solo su hash**
   y arma el link `.../invitations/accept#organization=<id>&token=<token>`. El email se manda después de
   responder (`BackgroundMail` → SMTP → Mailpit).
2. La persona abre el link. La página lee el `#` (que nunca viaja al servidor ni queda en logs) y lo borra
   de la barra de direcciones.
3. Si no tiene cuenta, `POST /auth/register` con `invitation`; si tiene, `POST /invitations/accept`.
   `AcceptInvitation` fija la organización del link, busca el hash **dentro** de ella, verifica que
   el email coincida y que no esté vencida, crea la membresía y marca la invitación como aceptada.
   Todo en una transacción: si algo falla, no queda ni la cuenta a medias.

---

## 7. Infraestructura (`infrastructure/`)

| Ruta | Qué hay |
|---|---|
| `containers/backend.Containerfile` | Imagen de la API en dos etapas: instala dependencias con uv y copia a la final solo el entorno y el código (Python 3.12 slim, usuario `app` sin root). |
| `containers/frontend.Containerfile` | Imagen de la web: build de Next.js en una etapa, y en la final solo la salida `standalone` con Node, usuario sin root. |
| `scripts/deploy.sh`, `rollback.sh` | Deploy construyendo en el servidor con imágenes etiquetadas por commit (`.deploy/image.env`), y vuelta atrás sin construir (etapa 11, ADR 0013). |
| `scripts/backup.sh`, `restore.sh`, `pull-backups.sh`, `lib.sh` | Backups cifrados con restic (base + documentos, 7 diarios y 4 semanales), restauración, y copia a la PC por `rsync`. |
| `scripts/db-init/10-roles.sh` | Se ejecuta al crear la base por primera vez: crea los roles `migrator` y `app`, la base de tests y la extensión `vector`. |
| `proxy/Caddyfile` | Caddy (etapa 11): cabeceras de seguridad, rutas privadas cerradas, `/api` a la API sin retener el streaming y el resto a la web. |
| `tunnel/` | Vacía: Cloudflare Tunnel (etapa 3). |
| `monitoring/` | Prometheus (`prometheus.yml`, `rules.yml`) y Grafana (datasource, dashboard «DocuMind» y alertas aprovisionadas) (etapa 10). |

---

## 8. Documentación (`docs/`)

| Ruta | Qué hay |
|---|---|
| `plan-parte-1-arquitectura.md` | Qué se construye (diseño completo). |
| `plan-parte-2-etapas.md` | En qué orden. |
| `etapas/etapa-NN.md` | Alcance, tareas y criterios de cada etapa, con su resultado al cerrarla. |
| `decisions/NNNN-*.md` | ADR: decisiones técnicas con sus alternativas (UUID v7, RLS, tokens, sin Turnstile). |
| `probar-la-api.md` | Usuarios de prueba y qué probar a mano. |
| `arquitectura-del-codigo.md` | Este documento. |
| `evaluation/` | Informes de evaluación (generados por los scripts de `backend/evaluation/`). |
| `operations/runbook.md` | Deploy, rollback, backups, restauración, rotación de secretos y problemas comunes (etapa 11). |

---

## 9. Cómo crece

Cada etapa nueva suma un módulo con las mismas cuatro capas y, si guarda datos de una empresa,
una tabla con `organization_id` + política RLS + tests de aislamiento. Lo que viene:

```mermaid
flowchart LR
    U["Subir archivo<br/>documents (4)"] --> J["Tarea en cola<br/>Celery + Valkey (5)"]
    J --> E["Extraer texto / OCR<br/>extraction (5)"]
    E --> C["Fragmentos<br/>ingestion (5)"]
    C --> V["Embeddings + búsqueda<br/>knowledge + ai (6)"]
    V --> R["Respuesta con citas<br/>knowledge + ai (7)"]
```
