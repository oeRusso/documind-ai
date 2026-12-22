# Capítulo 5 — Arquitectura del sistema

Este capítulo explica **qué partes tiene el sistema, cómo se conectan y dónde viven los datos**, y
por qué se eligió cada cosa. Sigue los conceptos de la guía *Arquitectura de software desde cero*:
diseño contra arquitectura, acoplamiento y cohesión, monolito modular, capas, arquitectura hexagonal
(puertos y adaptadores), comunicación síncrona y asíncrona, y atributos de calidad.

> **Diseño y arquitectura.** El *diseño* es cómo está hecho el código por dentro de una parte
> (funciones, clases, nombres). La *arquitectura* es cuántas partes hay, cómo se hablan y dónde
> están los datos. En la analogía del restaurante: el diseño es la receta; la arquitectura es
> cuántas cocinas hay y cómo llegan los pedidos de la mesa a la cocina. Cambiar una receta es fácil;
> mudar la cocina es carísimo. Por eso estas decisiones están escritas y justificadas.

## 5.1 Estilo de arquitectura

DocuMind AI combina cuatro estilos, cada uno en su nivel:

| Nivel | Estilo | Dónde se ve |
|---|---|---|
| Sistema completo | **Cliente-servidor** | El navegador (cliente) pide; la API (servidor) responde con JSON o con un flujo de eventos (SSE) |
| Programa del servidor | **Monolito modular** con **workers asíncronos** | Una sola API dividida en 10 módulos con fronteras claras, más un worker que procesa documentos desde una cola |
| Dentro de cada módulo | **Capas** + **puertos y adaptadores** (hexagonal) | Carpetas `domain`, `application`, `infrastructure`, `presentation` |
| Interfaz web | **Organización por features** (Next.js App Router) | `app/` solo rutas; `features/` con la lógica de cada tema |

### Por qué monolito modular y no microservicios

La guía compara los tres estilos. Aplicada a este proyecto:

| Criterio | Monolito | **Monolito modular (elegido)** | Microservicios |
|---|---|---|---|
| Cuántos programas | Uno | Uno (API) + el worker, con el mismo código | Uno por módulo |
| Base de datos | Una, todos tocan todo | Una, **cada módulo dueño de sus tablas** | Una por servicio |
| Cómo se hablan las partes | Llamándose directamente | Por la capa `application` del otro módulo | Por la red |
| Equipo | — | **Una persona** | Muchos equipos |
| Servidor | — | **Uno, con 8 GB compartidos** | Varios |
| Costo de operar | Bajo | Bajo | Alto (más contenedores, red, monitoreo) |

Con un solo desarrollador y un solo servidor de 8 GB, los microservicios agregarían red, latencia y
datos repartidos sin resolver ningún problema real. El monolito modular da el orden de un sistema
grande y deja cada módulo listo para separarse si algún día hiciera falta (ADR implícita en la
[Parte 1 del plan](../docs/plan-parte-1-arquitectura.md), "Tres decisiones de base").

La única pieza que corre aparte es el **worker**: no por moda, sino porque procesar un PDF con OCR
puede tardar minutos y consumir mucha CPU, y eso no puede bloquear a la API.

## 5.2 Vista general

```mermaid
flowchart LR
    U["🧑 Navegador"] -->|"HTTPS"| CF["Cloudflare<br/>(TLS, túnel)"]
    CF --> T["cloudflared"]
    T --> C["Caddy<br/>proxy interno"]
    C -->|"páginas"| W["web<br/>Next.js"]
    C -->|"/api/*"| A["api<br/>FastAPI"]
    A -->|"SQL + RLS"| D[("PostgreSQL 16<br/>+ pgvector")]
    A -->|"encola tareas"| V[("Valkey<br/>cola")]
    V --> K["worker<br/>Celery"]
    K -->|"SQL + RLS"| D
    A -->|"embedding de la pregunta<br/>y generación"| O["Ollama<br/>bge-m3 · llama3.2:3b"]
    K -->|"embeddings<br/>de los fragmentos"| O
    A --- F[("Archivos<br/>volumen")]
    K --- F
    P["Prometheus + Grafana<br/>(perfil opcional)"] -.->|"métricas"| A
    P -.-> K
```

- El navegador **nunca** habla con la base de datos, la cola ni Ollama: solo con la web y la API.
- La API es la única puerta de entrada a los datos ("una sola puerta de entrada", como el
  `public/index.php` de la guía).
- La API **no hace trabajo pesado**: guarda, encola y responde enseguida (`201` al subir, `202 Accepted`
  al reprocesar); el worker procesa.
- PostgreSQL, Valkey y Ollama solo existen en la red interna de los contenedores.

## 5.3 Módulos del backend

Cada módulo se ocupa de **un solo tema** (alta cohesión) y es **dueño de sus tablas**: ningún otro
módulo las lee directamente (bajo acoplamiento).

| Módulo | Responsabilidad (en una frase, sin "y") | Tablas propias |
|---|---|---|
| `users` | Guarda las cuentas de usuario | `users` |
| `auth` | Identifica a quien hace cada petición | `refresh_tokens` |
| `organizations` | Administra organizaciones, membresías, roles e invitaciones | `organizations`, `memberships`, `invitations` |
| `audit` | Registra las acciones sensibles | `audit_logs` |
| `documents` | Guarda los archivos subidos y sus versiones | `documents`, `document_versions`, `document_purge_queue` |
| `extraction` | Convierte un archivo en texto por página (incluido OCR) | — |
| `ingestion` | Orquesta el procesamiento de un documento | `processing_jobs`, `document_chunks`, `chunk_embeddings` |
| `knowledge` | Busca fragmentos y responde preguntas con citas | — (lee los índices por su repositorio) |
| `conversations` | Guarda conversaciones, mensajes y citas | `conversations`, `messages`, `citations` |
| `analytics` | Resume el uso de cada organización | — (pide los datos a otros módulos) |

Además, `app/ai/` agrupa lo que toca a los modelos: las interfaces `LLMProvider` y
`EmbeddingProvider`, su implementación con Ollama, la cola de generación y la fusión de rankings.
**Ningún módulo conoce Ollama**: piden operaciones a esas interfaces.

### Quién depende de quién

Flechas = "usa la capa `application` (o `domain`) de". Sacado de los `import` reales del código.

```mermaid
flowchart TD
    analytics --> conversations
    analytics --> ingestion
    analytics --> organizations
    conversations --> knowledge
    conversations --> organizations
    documents --> ingestion
    documents --> organizations
    documents --> users
    documents --> audit
    ingestion --> extraction
    ingestion --> documents
    ingestion --> organizations
    extraction --> documents
    knowledge --> organizations
    organizations --> users
    organizations --> audit
    auth --> organizations
    auth --> users
    auth --> audit
    knowledge -.-> AI["app/ai<br/>(interfaces de IA)"]
    ingestion -.-> AI
    conversations -.-> AI
```

Casi todos los routers usan además la dependencia `CurrentMemberDep` de `auth` ("¿quién sos y en
qué organización?"). Es una dependencia de la capa de presentación, no del negocio.

> **Deuda técnica conocida.** Entre `documents` e `ingestion` hay una dependencia en los dos
> sentidos: `documents` le pide a `ingestion` que encole el procesamiento al subir un archivo, e
> `ingestion` lee de `documents` la versión que tiene que procesar. Igual pasa entre `auth` y
> `organizations` en la capa de presentación. La guía recomienda evitar las dependencias
> circulares; acá están acotadas a llamadas por la capa `application` (nunca a las tablas del otro),
> y la forma de cortarlas, si crecieran, sería un **evento** ("se subió una versión") al que
> `ingestion` reaccione.

## 5.4 Capas y puertos y adaptadores dentro de cada módulo

Cada módulo tiene cuatro carpetas. Es la versión hexagonal en FastAPI de la sección 9 de la guía:

```text
modules/documents/
├── domain/            ← "el celular": entidades y reglas puras + puertos (interfaces Protocol)
├── application/       ← casos de uso: reciben los puertos por inyección de dependencias
├── infrastructure/    ← adaptadores de salida: modelos SQLAlchemy, repositorios SQL
└── presentation/      ← adaptadores de entrada: routers FastAPI y schemas Pydantic
```

```mermaid
flowchart LR
    subgraph IN [Adaptadores de entrada]
        R["Router FastAPI<br/>(presentation)"]
        TK["Tarea Celery<br/>(presentation/tasks.py)"]
    end
    subgraph CORE [Centro: no depende de nada externo]
        APP["Casos de uso<br/>(application)"]
        DOM["Entidades, reglas<br/>y puertos (domain)"]
        APP --> DOM
    end
    subgraph OUT [Adaptadores de salida]
        SQL["Repositorio SQL<br/>(infrastructure)"]
        OLL["Ollama<br/>(app/ai/providers)"]
        FS["Almacenamiento<br/>de archivos"]
    end
    R --> APP
    TK --> APP
    SQL -. cumple el puerto .-> DOM
    OLL -. cumple el puerto .-> DOM
    FS -. cumple el puerto .-> DOM
```

**La regla de dependencia**: todas las flechas entran al centro y ninguna sale. `domain` no importa
FastAPI, SQLAlchemy ni Ollama; `application` solo conoce las interfaces de `domain`.

### Un ejemplo real: el puerto del modelo de lenguaje

El puerto (lo que el negocio necesita, sin decir cómo se consigue), en
`backend/app/ai/providers/llm.py`:

```python
class LLMProvider(Protocol):
    @property
    def model(self) -> str: ...

    def stream(self, messages: Sequence[ChatMessage], *, max_tokens: int,
               temperature: float = 0.0) -> AsyncIterator[str]:
        """The answer, as it is generated. Raises LLMServiceError if the model fails."""
```

> **Para quien viene de PHP:** un `Protocol` es como una `interface` de PHP, pero la clase que la
> cumple no necesita escribir `implements`: alcanza con que tenga los mismos métodos.

El caso de uso `AnswerQuestion` (en `knowledge/application/`) recibe "algo que sepa generar texto"
sin saber que es Ollama. Hay dos adaptadores ("cargadores") que cumplen ese puerto:

- `OllamaLLMProvider` (`app/ai/providers/ollama.py`): el real, que habla HTTP con Ollama.
- `FakeLLMProvider` (`tests/fakes.py`): uno de mentira, que devuelve un texto fijo, para probar el
  caso de uso **sin modelo y sin base de datos**, en milisegundos (como el
  `RepositorioPedidosEnMemoria` de la guía).

Si mañana se cambia Ollama por otro motor local, cambia el adaptador; el caso de uso queda igual.

## 5.5 Acoplamiento y cohesión en el código

La regla de oro de la guía: **alta cohesión y bajo acoplamiento**. Ejemplos concretos:

| Pieza | Qué hace (una sola cosa) | Por qué es de bajo acoplamiento |
|---|---|---|
| `organizations/domain/permissions.py` | Decide qué puede hacer cada rol | Funciones puras: sin base de datos ni HTTP; las usan todos los casos de uso |
| `knowledge/domain/citations.py` (`MarkerFilter`) | Valida los `[n]` mientras llega el texto | No sabe de dónde viene el texto ni a dónde va |
| `knowledge/domain/excerpt.py` | Elige las oraciones del fragmento que respaldan la respuesta | Recibe dos textos y devuelve uno |
| `ingestion/domain/chunking.py` | Corta un documento en fragmentos | Recibe bloques de texto; no sabe de PDF ni de la base |
| `ai/retrieval/fusion.py` | Fusiona dos rankings (Reciprocal Rank Fusion) | Recibe dos listas ordenadas |
| `shared/errors.py` | Formato único de errores de la API | Cada módulo define sus errores; el formato vive en un solo lugar |

## 5.6 Datos

- **Una sola base PostgreSQL**, con cada módulo dueño de sus tablas.
- **Multi-tenancy en dos capas** ([ADR 0003](../docs/decisions/0003-multi-tenancy-rls.md)): toda
  tabla de negocio tiene `organization_id` (también las hijas) y toda consulta filtra por él; además,
  **Row Level Security** hace que PostgreSQL no devuelva filas de otra organización aunque el código
  se olvide del filtro. La app usa un rol que no es dueño de las tablas y no puede saltarse RLS; las
  migraciones usan otro.
- **Transacciones**: cada petición fija su organización con `SET LOCAL app.current_org` dentro de
  su transacción; al terminar, el valor desaparece.
- **Índices**: HNSW (pgvector) para la búsqueda por significado, GIN sobre `tsvector` en español
  para la búsqueda por palabras.
- **IDs UUID v7** ([ADR 0002](../docs/decisions/0002-uuid-v7.md)): no revelan cuántos registros hay
  y se ordenan por fecha de creación.
- **Archivos** fuera de la base, en un volumen, con nombres aleatorios y descarga solo por la API
  ([ADR 0006](../docs/decisions/0006-almacenamiento-de-documentos.md)).
- **Consistencia eventual**: un documento recién subido queda "pendiente" unos segundos o minutos
  hasta que el worker lo procesa; la pantalla muestra el avance.

## 5.7 Comunicación entre partes

| Concepto de la guía | Cómo se aplica |
|---|---|
| **Síncrono** | Login, listados, búsqueda: el navegador pide y espera la respuesta |
| **Asíncrono / cola de mensajes** | Procesar un documento: la API encola en Valkey y responde `202`; el worker atiende los trabajos **de a uno**, como los números de la carnicería |
| **Streaming (SSE)** | La respuesta del chat llega palabra por palabra con eventos `message`, `queued`, `token`, `citations`, `done` y `error` |
| **Cola de generación** | En CPU el modelo responde una pregunta por vez (`LLM_MAX_CONCURRENCY=1`); las demás esperan y ven su posición |
| **Idempotencia** | Reprocesar un documento borra y regenera sus fragmentos: hacerlo dos veces deja el mismo resultado |
| **Reintentos** | Un trabajo que falla se reintenta (hasta 3 intentos) antes de quedar "falló" |
| **Timeout** | Las llamadas a Ollama y los trabajos tienen tiempo máximo; un documento malicioso no puede trabar el sistema |
| **Stateless** | La API no guarda estado de sesión en memoria (tokens firmados + base de datos): se podría correr más de una copia |
| **Evento** | Las métricas y la auditoría registran hechos ya ocurridos ("se borró el documento X") |

## 5.8 Interfaz web

Sigue la organización recomendada en la sección 7 de la guía (Next.js 16, App Router):

```text
frontend/src/
├── app/                 ← solo rutas: páginas cortas que usan las features
│   ├── login/ register/ invitations/accept/
│   └── (app)/           ← grupo con el menú lateral (no cambia la URL)
│       ├── documents/ documents/[id]/ search/ ask/
│       ├── members/ invitations/ analytics/ organizations/new/
├── features/            ← la lógica de cada tema: auth, documents, chat, analytics
├── components/          ← piezas visuales genéricas (shadcn/ui)
└── lib/                 ← cliente de la API generado del OpenAPI, utilidades
```

- **Páginas delgadas**: `app/(app)/ask/page.tsx` solo arma la pantalla con `ConversationList` y
  `Chat` de `features/chat/`.
- **El contrato con el backend se genera**: el OpenAPI de FastAPI se exporta a
  `frontend/openapi.json` y de ahí sale un cliente tipado; si la API cambia, TypeScript avisa.
- **La web no decide permisos**: solo oculta botones; quien autoriza es la API.

## 5.9 Atributos de calidad y trade-offs

Cada decisión gana algo a cambio de otra cosa (*trade-off*):

| Decisión | Se gana | Se resigna |
|---|---|---|
| IA local con Ollama | Privacidad, costo cero por pregunta | Velocidad (sin GPU: ~1 min la primera palabra en frío) y calidad de un modelo grande |
| Modelo chico (`llama3.2:3b`) | Entra en 8 GB compartidos | A veces cita una página cercana en vez de la exacta ([ADR 0009](../docs/decisions/0009-modelo-de-lenguaje-y-respuestas.md)) |
| Una respuesta por vez | No se queda sin memoria | Con varios usuarios, esperas en cola |
| Monolito modular | Simple de operar con una persona | Escala como un todo (vertical) |
| RLS además del filtro en el código | Un olvido no filtra datos | Un poco más de complejidad en las conexiones |
| Construir las imágenes en el VPS | Sin registro de imágenes externo | El servidor gasta CPU en cada despliegue ([ADR 0013](../docs/decisions/0013-operacion-sin-nube.md)) |
| Sin CAPTCHA de terceros | Sin servicios externos | Se compensa con límites de uso ([ADR 0005](../docs/decisions/0005-sin-turnstile.md)) |
| Medir antes de optimizar | Solo entra lo que mejora una métrica | Reranking y Docling quedaron fuera por ahora |

## 5.10 Decisiones registradas (ADR)

Un ADR es un documento corto que registra una decisión de arquitectura y por qué se tomó. Están en
[`docs/decisions/`](../docs/decisions/):

| ADR | Decisión |
|---|---|
| 0002 | Identificadores UUID v7 |
| 0003 | Multi-tenancy con Row Level Security |
| 0004 | Sesiones: token de acceso corto + token de renovación rotativo |
| 0005 | Sin CAPTCHA de terceros |
| 0006 | Almacenamiento de documentos en un volumen, descarga por la API |
| 0007 | Pipeline de procesamiento con Celery y estados |
| 0008 | Búsqueda híbrida con Reciprocal Rank Fusion |
| 0009 | Modelo de lenguaje y formato de respuestas |
| 0010 | Conversaciones y preguntas de seguimiento |
| 0011 | Seguridad de IA (prompt injection) |
| 0012 | Observabilidad y analíticas |
| 0013 | Operación sin nube (deploy en el VPS, backups con restic) |
| 0014 | Demo pública |
| 0015 | Historial de la demo privado por visitante |
| 0016 | Búsqueda híbrida ponderada (las palabras pesan menos que el significado) |
