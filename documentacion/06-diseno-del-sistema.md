# Capítulo 6 — Diseño del sistema

## 6.1 Modelo ambiental

### Declaración de propósitos

El propósito de DocuMind AI es permitir que los miembros de cada organización consulten en lenguaje
natural sus propios documentos y reciban respuestas citadas y verificables, procesando los
documentos e infiriendo las respuestas con inteligencia artificial que corre en el servidor propio,
sin que los datos de una organización sean visibles para otra.

### Lista de eventos

| N.º | Evento | Tipo |
|---|---|---|
| 1 | Visitante se registra | Flujo |
| 2 | Usuario inicia sesión | Flujo |
| 3 | La sesión de acceso vence y el navegador la renueva | Temporal |
| 4 | Usuario cierra sesión | Flujo |
| 5 | Visitante entra a la demo | Flujo |
| 6 | Owner crea una organización | Flujo |
| 7 | Admin invita a una persona | Flujo |
| 8 | Invitado acepta la invitación | Flujo |
| 9 | Admin revoca una invitación | Flujo |
| 10 | Admin cambia el rol de un miembro o lo quita | Flujo |
| 11 | Member sube un documento o una versión nueva | Flujo |
| 12 | El worker toma un trabajo de procesamiento de la cola | Flujo (sistema) |
| 13 | Member o admin reprocesa un documento fallido | Flujo |
| 14 | Member o admin borra un documento | Flujo |
| 15 | Es hora de purgar los archivos borrados hace más de 30 días | Temporal |
| 16 | Usuario busca en los documentos | Flujo |
| 17 | Usuario hace una pregunta | Flujo |
| 18 | Usuario detiene una respuesta | Flujo |
| 19 | Usuario abre la fuente de una cita | Flujo |
| 20 | Usuario valora una respuesta | Flujo |
| 21 | Usuario renombra o borra una conversación | Flujo |
| 22 | Admin consulta las analíticas | Flujo |
| 23 | Es hora de restablecer la demo (cada noche) | Temporal |
| 24 | Es hora del backup diario | Temporal |
| 25 | Prometheus detecta una métrica fuera de rango y dispara una alerta | Temporal |

### Diagrama de contexto

```mermaid
flowchart LR
    V["Visitante"]
    M["Miembro<br/>(viewer, member)"]
    AD["Administrador<br/>(admin, owner)"]
    OP["Operador del sistema"]
    EM["Servidor de correo<br/>(SMTP, opcional)"]

    S(("0<br/>DocuMind AI"))

    V -->|"datos de registro, credenciales,<br/>pedido de demo"| S
    S -->|"sesión, mensajes de error"| V
    M -->|"documentos, preguntas,<br/>búsquedas, valoraciones"| S
    S -->|"respuestas con citas, fragmentos,<br/>páginas del PDF, estado del procesamiento"| M
    AD -->|"invitaciones, cambios de rol,<br/>organizaciones"| S
    S -->|"miembros, invitaciones,<br/>analíticas"| AD
    S -->|"email de invitación"| EM
    EM -->|"link de invitación"| V
    OP -->|"despliegues, backups,<br/>restauraciones"| S
    S -->|"métricas, alertas, logs"| OP
```

## 6.2 Modelo de comportamiento

### Diagrama de flujo de datos, nivel 1

```mermaid
flowchart TB
    U["Usuario"]
    AD["Administrador"]

    P1(("1<br/>Autenticar"))
    P2(("2<br/>Administrar<br/>organización"))
    P3(("3<br/>Recibir<br/>documento"))
    P4(("4<br/>Procesar<br/>documento"))
    P5(("5<br/>Buscar<br/>fragmentos"))
    P6(("6<br/>Responder<br/>pregunta"))
    P7(("7<br/>Resumir uso"))

    D1[("D1 Usuarios y sesiones")]
    D2[("D2 Organizaciones,<br/>membresías, invitaciones")]
    D3[("D3 Documentos<br/>y versiones")]
    D4[("D4 Archivos")]
    D5[("D5 Fragmentos<br/>y embeddings")]
    D6[("D6 Conversaciones,<br/>mensajes, citas")]
    D7[("D7 Auditoría")]
    Q[["Cola de trabajos"]]

    U -->|"credenciales"| P1
    P1 <--> D1
    P1 -->|"membresía"| D2
    P1 -->|"evento"| D7
    AD -->|"invitación, rol"| P2
    P2 <--> D2
    P2 -->|"evento"| D7
    U -->|"archivo"| P3
    P3 -->|"metadatos"| D3
    P3 -->|"bytes"| D4
    P3 -->|"trabajo"| Q
    Q --> P4
    P4 -->|"lee"| D4
    P4 -->|"estado"| D3
    P4 -->|"fragmentos, vectores"| D5
    U -->|"consulta"| P5
    P5 <--> D5
    P5 -->|"resultados"| U
    U -->|"pregunta"| P6
    P6 -->|"consulta"| P5
    P6 <--> D6
    P6 -->|"respuesta con citas"| U
    AD -->|"pedido"| P7
    P7 -->|"lee"| D6
    P7 -->|"lee"| D3
    P7 -->|"analíticas"| AD
```

## 6.3 Diagrama de entidad relación

Todas las tablas tienen además `created_at` y `updated_at` (UTC). Las tablas de negocio tienen
`organization_id`, también las hijas, para que la seguridad por filas (RLS) no necesite uniones.

```mermaid
erDiagram
    users ||--o{ memberships : "pertenece"
    organizations ||--o{ memberships : "tiene"
    organizations ||--o{ invitations : "emite"
    users ||--o{ invitations : "invita"
    users ||--o{ refresh_tokens : "abre sesiones"
    organizations ||--o{ documents : "posee"
    documents ||--o{ document_versions : "tiene"
    document_versions ||--o{ processing_jobs : "se procesa en"
    document_versions ||--o{ document_chunks : "se divide en"
    document_chunks ||--o{ chunk_embeddings : "tiene vector"
    organizations ||--o{ conversations : "contiene"
    users ||--o{ conversations : "abre"
    conversations ||--o{ messages : "contiene"
    messages ||--o{ citations : "cita"
    documents |o--o{ citations : "es citado"
    organizations ||--o{ audit_logs : "registra"

    users {
        uuid id PK
        string email UK
        string password_hash
        bool is_active
    }
    organizations {
        uuid id PK
        string name
        string slug UK
    }
    memberships {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        string role
    }
    invitations {
        uuid id PK
        uuid organization_id FK
        string email
        string role
        string token_hash UK
        uuid invited_by_id FK
        datetime expires_at
        datetime accepted_at
        datetime revoked_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id
        string token_hash UK
        datetime expires_at
        datetime revoked_at
        uuid replaced_by_id FK
    }
    documents {
        uuid id PK
        uuid organization_id FK
        string title
        string status
        uuid created_by_id FK
        datetime deleted_at
    }
    document_versions {
        uuid id PK
        uuid organization_id FK
        uuid document_id FK
        int number
        string storage_key UK
        string filename
        string sha256
        string kind
        bigint size_bytes
        int page_count
    }
    processing_jobs {
        uuid id PK
        uuid organization_id FK
        uuid version_id FK
        string status
        int attempts
        text error
        int pages_done
        int ocr_pages
        int chunk_count
    }
    document_chunks {
        uuid id PK
        uuid organization_id FK
        uuid version_id FK
        int position
        text content
        string section
        int page_start
        int page_end
        tsvector tsv
    }
    chunk_embeddings {
        uuid id PK
        uuid organization_id FK
        uuid chunk_id FK
        string model
        vector embedding
    }
    conversations {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        string title
        uuid_array document_ids
        uuid demo_visitor_id
    }
    messages {
        uuid id PK
        uuid organization_id FK
        uuid conversation_id FK
        string role
        text content
        string status
        bool no_evidence
        string feedback
    }
    citations {
        uuid id PK
        uuid organization_id FK
        uuid message_id FK
        int marker
        uuid document_id FK
        string document_title
        int page_start
        int page_end
        text excerpt
        uuid_array chunk_ids
    }
    audit_logs {
        uuid id PK
        uuid organization_id
        uuid user_id
        string action
        string target
        inet ip
        jsonb details
    }
```

## 6.4 Diccionario de datos

Notación: `:=` "está compuesto por", `+` "y", `@` clave primaria, `( )` opcional (puede ser nulo),
`#` clave foránea. Todas las tablas incluyen `created_at + updated_at` (fecha y hora con zona, UTC),
que se omiten para no repetir.

### Almacenes (tablas)

**A**

- `AUDIT_LOGS := @id + (organization_id) + (user_id) + action + (target) + (ip) + (details)`
  Registro de acciones sensibles. La app solo puede insertar, nunca modificar ni borrar.

**C**

- `CHUNK_EMBEDDINGS := @id + #organization_id + #document_id + #chunk_id + model + embedding`
  Vector de significado de cada fragmento. Guarda el modelo para poder reindexar con otro.
- `CITATIONS := @id + #organization_id + #message_id + marker + (#document_id) + document_title + (page_start) + (page_end) + excerpt + chunk_ids`
  Une cada `[n]` de una respuesta con su fuente. Conserva título y fragmento aunque el documento se borre.
- `CONVERSATIONS := @id + #organization_id + #user_id + (title) + (document_ids) + (demo_visitor_id)`
  Conversación privada de una persona; `document_ids` nulo = todos los documentos.

**D**

- `DOCUMENT_CHUNKS := @id + #organization_id + #document_id + #version_id + position + content + (section) + (page_start) + (page_end) + token_count + tsv`
  Fragmento de un documento, con sus páginas y su sección; `tsv` es el texto indexado en español.
- `DOCUMENT_PURGE_QUEUE := @id + organization_id + document_id + storage_key + purge_after`
  Archivos borrados que se eliminan del disco pasado el plazo.
- `DOCUMENT_VERSIONS := @id + #organization_id + #document_id + number + storage_key + filename + sha256 + kind + size_bytes + (page_count) + (#uploaded_by_id) + (deleted_at)`
  Cada archivo subido. `storage_key` es el nombre aleatorio en el disco.
- `DOCUMENTS := @id + #organization_id + title + status + (#created_by_id) + (deleted_at) + (#deleted_by_id)`
  Documento lógico, que agrupa sus versiones. Borrado lógico con `deleted_at`.

**I**

- `INVITATIONS := @id + #organization_id + email + role + token_hash + (#invited_by_id) + expires_at + (accepted_at) + (revoked_at)`
  Invitación de un solo uso. Solo se guarda el hash del token.

**M**

- `MEMBERSHIPS := @id + #organization_id + #user_id + role`
  Pertenencia de un usuario a una organización, con su rol. Única por par organización-usuario.
- `MESSAGES := @id + #organization_id + #conversation_id + role + content + status + (no_evidence) + (feedback)`
  Pregunta o respuesta de una conversación.

**O**

- `ORGANIZATIONS := @id + name + slug`
  Raíz del aislamiento: todo cuelga de una organización.

**P**

- `PROCESSING_JOBS := @id + #organization_id + #document_id + #version_id + status + attempts + (error) + (locked_until) + (started_at) + (finished_at) + (pages_total) + pages_done + ocr_pages + chunk_count`
  Estado y avance del procesamiento de una versión.

**R**

- `REFRESH_TOKENS := @id + #user_id + family_id + token_hash + expires_at + (revoked_at) + (#replaced_by_id)`
  Tokens de renovación de sesión; `family_id` agrupa los que nacen de un mismo login.

**U**

- `USERS := @id + email + password_hash + is_active`
  Cuenta de usuario. La contraseña se guarda con Argon2id.

### Elementos de datos

| Elemento | Tipo | Descripción / valores |
|---|---|---|
| `id` | UUID v7 | Identificador único, ordenable por fecha |
| `action` | Texto (64) | `user.registered`, `auth.login_succeeded`, `auth.login_failed`, `auth.logout`, `auth.refresh_reuse_detected`, `organization.created`, `membership.role_changed`, `membership.removed`, `invitation.created`, `invitation.revoked`, `invitation.accepted`, `document.uploaded`, `document.version_uploaded`, `document.downloaded`, `document.deleted`, `document.purged` |
| `content` | Texto | Texto del fragmento o del mensaje |
| `document_ids` | Lista de UUID | Alcance de la conversación (hasta 50 documentos) |
| `email` | Texto (254) | Email, único entre usuarios |
| `embedding` | Vector | 1024 números para `bge-m3` |
| `excerpt` | Texto | Oraciones del fragmento que respaldan la respuesta (hasta 400 caracteres) |
| `feedback` | Texto (16) | `helpful` (útil), `not_helpful` (no útil) o nulo |
| `kind` | Texto (8) | Tipo real del archivo: `pdf`, `docx`, `txt`, `md` |
| `marker` | Entero | Número de la cita `[n]` |
| `model` | Texto (100) | Modelo de embeddings, por ejemplo `bge-m3` |
| `password_hash` | Texto (255) | Hash Argon2id de la contraseña |
| `role` (memberships, invitations) | Texto (16) | `owner`, `admin`, `member`, `viewer` |
| `role` (messages) | Texto (16) | `user` (pregunta) o `assistant` (respuesta) |
| `sha256` | Texto (64) | Huella del contenido, para detectar duplicados |
| `size_bytes` | Entero grande | Tamaño del archivo (máximo 25 MB) |
| `slug` | Texto (63) | Nombre corto y único de la organización, para URLs |
| `status` (documents) | Texto (16) | `pending`, `processing`, `ready`, `failed` |
| `status` (processing_jobs) | Texto (16) | `pending`, `extracting`, `ocr`, `chunking`, `embedding`, `ready`, `failed` |
| `status` (messages) | Texto (16) | `streaming`, `complete`, `stopped`, `interrupted`, `failed` |
| `token_hash` | Texto (64) | SHA-256 del token; el token en claro nunca se guarda |
| `tsv` | tsvector | Texto del fragmento normalizado con el diccionario español |

## 6.5 Diagramas de interacción

### Secuencia: iniciar sesión y renovar la sesión

```mermaid
sequenceDiagram
    actor U as Usuario
    participant W as Web (Next.js)
    participant A as API (auth)
    participant DB as PostgreSQL
    U->>W: email y contraseña
    W->>A: POST /api/v1/auth/login
    A->>A: límite por IP (20/min)
    A->>DB: buscar usuario por email
    A->>A: verificar Argon2id
    A->>DB: guardar refresh token (hash) y auditoría
    A-->>W: cookies HttpOnly: access (15 min) + refresh (14 días)
    W-->>U: pantalla principal
    Note over W,A: 15 minutos después
    W->>A: GET /api/v1/... (access vencido)
    A-->>W: 401 invalid_token
    W->>A: POST /api/v1/auth/refresh (con token CSRF)
    A->>DB: rotar: revocar el viejo, crear uno nuevo en la misma familia
    alt el refresh ya había sido usado
        A->>DB: revocar toda la familia + auditoría
        A-->>W: 401 session_revoked
    else válido
        A-->>W: cookies nuevas
        W->>A: reintenta la petición original
    end
```

### Secuencia: subir y procesar un documento

```mermaid
sequenceDiagram
    actor M as Member
    participant A as API (documents)
    participant FS as Archivos
    participant DB as PostgreSQL
    participant Q as Valkey (cola)
    participant K as Worker (ingestion)
    participant O as Ollama
    M->>A: POST /api/v1/documents (archivo)
    A->>A: tipo real por firma, tamaño, páginas, contraseña
    A->>DB: ¿existe el mismo sha256?
    A->>FS: guardar con nombre aleatorio
    A->>DB: documento + versión "pending" + trabajo
    A->>Q: encolar procesamiento (organization_id, version_id)
    A-->>M: 201 con el documento "pending"
    Q->>K: entregar trabajo
    K->>DB: fijar organización (RLS) y verificar pertenencia
    K->>FS: leer archivo
    K->>K: extraer texto, OCR de páginas sin texto, normalizar
    K->>K: dividir en fragmentos (páginas y sección)
    K->>O: embeddings por lotes (bge-m3)
    K->>DB: fragmentos + vectores + estado "ready"
    loop mientras procesa
        M->>A: GET /documents/{id}/processing
        A-->>M: etapa y páginas hechas
    end
```

### Secuencia: hacer una pregunta

```mermaid
sequenceDiagram
    actor U as Usuario
    participant W as Web (chat)
    participant A as API (conversations + knowledge)
    participant DB as PostgreSQL
    participant O as Ollama
    U->>W: pregunta
    W->>A: POST /conversations/{id}/messages (SSE)
    A->>DB: guardar pregunta + respuesta vacía "streaming"
    A-->>W: event: message (ids, la pregunta es el título)
    A->>O: embedding de la pregunta (+ la anterior si es seguimiento)
    A->>DB: búsqueda por vectores y por texto (filtradas por organización)
    A->>A: fusión RRF ponderada y umbral de similitud
    alt sin evidencia
        A-->>W: token "No encontré evidencia..." + done(no_evidence)
    else con evidencia
        A->>A: contexto con fragmentos numerados [1], [2]...
        A-->>W: event: queued (posición), si hay que esperar
        A->>O: generar (streaming)
        loop cada pedazo de texto
            O-->>A: texto
            A->>A: filtro de salida (sin HTML) + filtro de citas
            A-->>W: event: token
        end
        A->>A: elegir el fragmento citado de cada [n]
        A-->>W: event: citations
        A-->>W: event: done
    end
    A->>DB: guardar respuesta "complete" y sus citas
    W-->>U: respuesta con citas clicables
```

## 6.6 Diagramas de estados

### Documento

```mermaid
stateDiagram-v2
    [*] --> pending: se sube
    pending --> processing: el worker lo toma
    processing --> ready: procesado
    processing --> failed: error tras 3 intentos
    failed --> processing: reprocesar
    ready --> pending: nueva versión
    ready --> processing: reprocesar
    ready --> borrado: borrar (deleted_at)
    failed --> borrado: borrar
    borrado --> [*]: purga a los 30 días
```

### Trabajo de procesamiento

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> extracting
    extracting --> ocr: hay páginas sin texto
    extracting --> chunking: todas con texto
    ocr --> chunking
    chunking --> embedding
    embedding --> ready
    extracting --> failed
    ocr --> failed
    chunking --> failed
    embedding --> failed
    failed --> pending: reintento o reprocesar
    ready --> [*]
```

### Respuesta (mensaje del asistente)

```mermaid
stateDiagram-v2
    [*] --> streaming: empieza a generarse
    streaming --> complete: terminó
    streaming --> stopped: la persona apretó Detener
    streaming --> interrupted: se cortó la conexión<br/>(pestaña cerrada, red)
    interrupted --> stopped: llega el aviso de Detener
    streaming --> failed: falló el modelo
    complete --> [*]
    stopped --> [*]
    interrupted --> [*]
    failed --> [*]
```

### Invitación

```mermaid
stateDiagram-v2
    [*] --> pending: el admin la crea
    pending --> accepted: el invitado la acepta
    pending --> revoked: el admin la revoca
    pending --> expired: pasa el plazo
    accepted --> [*]
    revoked --> [*]
    expired --> [*]
```

## 6.7 Diagrama de componentes

```mermaid
flowchart TB
    subgraph WEB [web · Next.js]
        R1["Rutas (app/)"]
        F1["features/auth"]
        F2["features/documents"]
        F3["features/chat<br/>(chat, historial, visor PDF)"]
        F4["features/analytics"]
        CL["Cliente API generado<br/>(lib/api)"]
        R1 --> F1 & F2 & F3 & F4
        F1 & F2 & F3 & F4 --> CL
    end

    subgraph API [api · FastAPI]
        MW["Middleware: request_id,<br/>errores, métricas"]
        AU["auth"]
        OR["organizations"]
        DO["documents"]
        IN["ingestion"]
        KN["knowledge"]
        CO["conversations"]
        AN["analytics"]
        AUD["audit"]
        AI["ai: LLMProvider,<br/>EmbeddingProvider, cola"]
    end

    subgraph WK [worker · Celery]
        T1["Tarea: procesar versión"]
        T2["Tarea: purga diaria"]
        EX["extraction"]
    end

    CL -->|"HTTP JSON / SSE"| MW
    MW --> AU & OR & DO & KN & CO & AN
    KN --> AI
    CO --> KN
    T1 --> IN
    IN --> EX
    IN --> AI
    AI -->|"HTTP"| OL["ollama"]
    API & WK -->|"SQL"| PG[("db · PostgreSQL")]
    DO -->|"encola"| VK[("valkey")]
    VK --> T1
```

## 6.8 Diagrama de red (despliegue)

El VPS es compartido con otros proyectos. DocuMind tiene su propia red de contenedores; ningún
puerto queda abierto a Internet (salvo SSH del servidor): el tráfico entra por un túnel saliente.

```mermaid
flowchart LR
    I(("Internet")) -->|"HTTPS<br/>documind.esteban-russo.com"| CF["Cloudflare<br/>(TLS, DNS, plan Free)"]
    CF <-->|"túnel saliente"| CD

    subgraph VPS ["VPS Contabo · Ubuntu 24.04 · 4 vCPU · 8 GB · Docker"]
        subgraph NET ["Red interna 'documind'"]
            CD["cloudflared"] --> CA["caddy :80"]
            CA --> WE["web :3000"]
            CA --> AP["api :8000"]
            AP --> DB[("db :5432")]
            AP --> VA[("valkey :6379")]
            VA --> WO["worker"]
            WO --> DB
            AP --> OL["ollama :11434"]
            WO --> OL
            PR["prometheus<br/>(perfil monitoring)"] -.-> AP
            GR["grafana 127.0.0.1:3001<br/>(perfil monitoring)"] -.-> PR
        end
        OT["Otros proyectos<br/>(portfolio, etc.)"]
    end

    PC["PC del operador"] -->|"SSH (clave)"| VPS
    PC -->|"túnel SSH a Grafana"| GR
    PC -->|"rsync de los backups cifrados"| VPS
```

Prometheus y Grafana son un perfil opcional (`--profile monitoring`): se levantan cuando hace falta
mirar el sistema, para no ocupar RAM todo el tiempo. Límites de memoria (`mem_limit`) por servicio para convivir con los demás proyectos; Ollama, el que
más usa, tiene 4,5 GB.

## 6.9 Vistas de usuario

Capturas del sistema funcionando en el entorno local (21/12/2026). Las vistas 1 a 6 usan la
organización de demo (rol Lector); las 7 y 8, la organización de prueba "Acme S.A." con rol Owner,
que es quien puede administrar miembros y ver analíticas.

**Figura 1. Inicio de sesión**, con el acceso a la demo sin registrarse.

![Inicio de sesión](imagenes/01-login.jpg)

**Figura 2. Documentos** de la organización, con su tipo, tamaño, autor y estado.

![Documentos](imagenes/02-documentos.jpg)

**Figura 3. Detalle de un documento**: versiones, etapas del procesamiento y datos del archivo
(incluida la huella SHA-256).

![Detalle de un documento](imagenes/03-documento.jpg)

**Figura 4. Preguntar**: respuesta con la cita `[1]`, el fragmento que la respalda y la valoración.
A la izquierda, el historial privado de conversaciones.

![Preguntar](imagenes/04-preguntar.jpg)

**Figura 5. Fuente de una cita**: el panel abre el PDF en la página citada, con el texto resaltado.

![Fuente de una cita](imagenes/05-cita.jpg)

**Figura 6. Búsqueda híbrida**: cada resultado indica su posición por significado y por palabras.

![Búsqueda](imagenes/06-busqueda.jpg)

**Figura 7. Miembros** de la organización y sus roles.

![Miembros](imagenes/07-miembros.jpg)

**Figura 8. Analíticas**: preguntas, preguntas sin respuesta, valoraciones y documentos procesados.
En la captura la organización de prueba todavía no tiene uso, por eso los valores están en cero.

![Analíticas](imagenes/08-analiticas.jpg)

## 6.10 Módulos del sistema (vista del usuario)

**Acceso.** Inicio de sesión, registro (si está abierto), "Probar la demo sin registrarte",
aceptación de invitaciones y cierre de sesión. Muestra mensajes claros: credenciales incorrectas,
registro cerrado, invitación vencida.

**Organización.** Selector de organización (o su nombre, si hay una sola) y rol actual en el menú
lateral; creación de organizaciones nuevas.

**Documentos.**
- Lista de documentos con estado (pendiente, procesando, listo, falló).
- Subida de archivos con validación y aviso de duplicados.
- Detalle: versiones, avance del procesamiento por etapa y página, fragmentos generados, descarga,
  reprocesar y borrar según el rol.

**Búsqueda.** Caja de búsqueda con resultados por fragmento: documento, páginas, sección y texto.

**Preguntar.**
- Historial de conversaciones (privado), con título y fecha; nueva conversación.
- Elección del alcance: todos los documentos o solo algunos.
- Respuesta en streaming, con aviso de espera y posición en la cola; botón "Detener".
- Citas `[n]` clicables y lista de fuentes con su fragmento.
- Panel de la fuente: fragmento citado y PDF abierto en la página, con el texto resaltado.
- Valoración útil / no útil; renombrar y borrar la conversación.

**Miembros e invitaciones.** Lista de miembros con su rol; cambiar rol y quitar (según el rango);
invitar por email y ver, copiar o revocar invitaciones pendientes.

**Analíticas.** Para owners y admins: preguntas por día, documentos procesados, preguntas sin
respuesta y valoraciones.

## 6.11 Diagrama estructurado (navegación)

```mermaid
flowchart TD
    L["/login"] -->|"sesión"| APP
    L --> REG["/register"]
    L -->|"Probar la demo"| APP
    INV["/invitations/accept"] --> APP
    subgraph APP [Aplicación con menú lateral]
        DOC["/documents"] --> DET["/documents/[id]"]
        ASK["/ask?c=conversación"]
        SEA["/search"]
        MEM["/members"]
        INVS["/invitations"]
        ANA["/analytics"]
        NEW["/organizations/new"]
    end
```
