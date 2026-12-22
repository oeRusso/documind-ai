# Capítulo 4 — Análisis del sistema

## Metodología

### Esquema o modelo de la propuesta

Se usó un modelo **iterativo e incremental por etapas**, con elementos del **prototipo evolutivo**:

- El sistema se construyó en 13 etapas chicas. Cada una agrega una capacidad completa y usable
  (por ejemplo, "subir documentos" o "responder con citas"), desde la base de datos hasta la
  pantalla.
- Cada etapa tiene, **antes de programar**, un archivo con su objetivo, sus tareas, lo que queda
  fuera y sus **criterios de terminado** medibles ([`docs/etapas/`](../docs/etapas/)).
- Al cerrar cada etapa, el sistema queda funcionando y se prueba en el navegador; lo aprendido se
  anota en la sección "Resultado" de la etapa y alimenta la siguiente.
- Dentro de cada etapa se trabaja como una pequeña cascada: plan → tests → código → revisión →
  prueba manual → documentación.

```mermaid
flowchart LR
    P["Plan de la etapa<br/>objetivo, tareas,<br/>criterios de terminado"] --> T["Tests primero<br/>(lógica crítica)"]
    T --> C["Código en<br/>pasos chicos"]
    C --> R["Revisión: linters,<br/>tipos, tests, CI"]
    R --> M["Prueba en el<br/>navegador"]
    M --> D["Resultado y<br/>decisiones (ADR)"]
    D -->|"siguiente etapa"| P
```

### Por qué esta metodología

- **Reduce el riesgo**: la parte más incierta (la calidad de la IA en un servidor sin GPU) se midió
  temprano, con un conjunto de preguntas propio, antes de construir encima.
- **Siempre hay un sistema funcionando**: cada etapa termina con algo que se puede usar.
- **"Medir antes de optimizar"**: una mejora de IA (reranking, otro parser, otro tamaño de
  fragmento) solo se queda si mejora una métrica; lo descartado también se documenta
  ([`docs/evaluation/`](../docs/evaluation/)).
- **Deja documentación en cada etapa**, como la cascada, sin esperar al final.

### Etapas de investigación y desarrollo

| Etapa | Actividad | Resultado principal |
|---|---|---|
| 0 | Preparación | Repositorio, herramientas de calidad, prueba de humo de Ollama |
| 1 | Esqueleto del backend | API con módulos y capas, base de datos, logs, salud del servicio |
| 2 | Autenticación y multi-tenancy | Usuarios, sesiones, organizaciones, roles, invitaciones, RLS |
| 3 | Despliegue | Producción en el VPS detrás de Cloudflare Tunnel |
| 4 | Upload seguro | Validación del tipo real, versiones, duplicados, borrado lógico |
| 5 | Procesamiento | Workers, extracción, OCR, normalización, fragmentos |
| 6 | Búsqueda | Dataset de evaluación (12 leyes, 79 preguntas), embeddings, búsqueda híbrida |
| 7 | Respuestas | RAG con citas validadas y streaming |
| 8 | Conversaciones | Historial, seguimientos, alcance por documentos, visor de PDF |
| 9 | Seguridad de IA | Defensas contra *prompt injection*, evaluación continua |
| 10 | Observabilidad | Métricas, Grafana, alertas, analíticas por organización |
| 11 | Producción robusta | Backups cifrados, despliegue y rollback por versiones, runbook |
| 12 | Entrega | Demo pública, README, artículo técnico |

## Especificación de requerimientos

### Requerimientos del usuario

#### Owner y Admin

| Módulo | Acción | Descripción |
|---|---|---|
| Acceso | Iniciar sesión | Ingresar con email y contraseña; la sesión se renueva sola |
| Organizaciones | Crear organización | Crear una organización nueva y quedar como owner |
| Organizaciones | Cambiar de organización | Elegir con cuál de sus organizaciones trabajar |
| Miembros | Invitar | Generar una invitación por email con un rol (link de un solo uso, vence) |
| Miembros | Revocar invitación | Anular una invitación pendiente |
| Miembros | Cambiar rol / quitar | Cambiar el rol o quitar a miembros de rango menor (el owner, a cualquiera; siempre queda al menos un owner) |
| Documentos | Subir, versionar, borrar | Subir archivos, agregar versiones nuevas, borrar cualquier documento |
| Documentos | Reprocesar | Volver a procesar un documento que falló |
| Consulta | Buscar y preguntar | Igual que un member |
| Analíticas | Ver panel | Preguntas por día, documentos procesados, preguntas sin respuesta, valoraciones |

#### Member

| Módulo | Acción | Descripción |
|---|---|---|
| Documentos | Subir | Subir PDF, DOCX, TXT o Markdown de hasta 25 MB y seguir su procesamiento |
| Documentos | Versionar | Subir una versión nueva de un documento |
| Documentos | Borrar los propios | Borrar los documentos que subió |
| Documentos | Ver y descargar | Ver la lista, el detalle, los fragmentos y descargar el archivo |
| Búsqueda | Buscar | Buscar fragmentos por significado y por palabras |
| Preguntar | Conversar | Preguntar, seguir preguntando, detener una respuesta, elegir sobre qué documentos |
| Preguntar | Ver la fuente | Abrir una cita: documento, páginas, fragmento y PDF con el texto resaltado |
| Preguntar | Valorar | Marcar una respuesta como útil o no útil |
| Preguntar | Historial | Ver, renombrar y borrar sus conversaciones (son privadas) |
| Miembros | Ver | Ver quiénes son los miembros |

#### Viewer

Lo mismo que un member en **Búsqueda**, **Preguntar** y **Miembros**, y en Documentos solo **ver y
descargar**.

#### Visitante de la demo

| Módulo | Acción | Descripción |
|---|---|---|
| Acceso | Probar la demo | Entrar sin registrarse con un botón |
| Consulta | Buscar y preguntar | Sobre las leyes de la demo, con límite de preguntas por minuto y por día |
| Historial | Conversaciones | Privadas por navegador; se borran cada noche |

### Requerimientos funcionales

| Código | El sistema permitirá... |
|---|---|
| RF-01 | Registrar usuarios (cuando el registro está abierto) e iniciar y cerrar sesión |
| RF-02 | Mantener la sesión abierta de forma segura, renovándola sin pedir la contraseña |
| RF-03 | Crear organizaciones y pertenecer a varias, con un rol en cada una |
| RF-04 | Invitar personas por email con un rol, y aceptar, revocar y vencer invitaciones |
| RF-05 | Cambiar roles y quitar miembros según las reglas de rango |
| RF-06 | Subir documentos PDF, DOCX, TXT y Markdown de hasta 25 MB y 500 páginas |
| RF-07 | Rechazar archivos cuyo contenido no coincide con su extensión, vacíos, dañados o con contraseña |
| RF-08 | Detectar un documento ya subido (mismo contenido) en la organización |
| RF-09 | Guardar versiones de un documento y descargar el archivo original |
| RF-10 | Procesar los documentos en segundo plano y mostrar el avance por etapa y por página |
| RF-11 | Aplicar OCR a las páginas escaneadas |
| RF-12 | Reprocesar un documento |
| RF-13 | Borrar documentos (borrado lógico) y purgar el archivo a los 30 días |
| RF-14 | Buscar fragmentos por significado, por palabras o de forma híbrida |
| RF-15 | Responder preguntas en streaming, citando cada dato con `[n]` |
| RF-16 | Mostrar por cada cita el documento, las páginas y el fragmento que la respalda, y abrir el PDF en esa página con el texto resaltado |
| RF-17 | Responder "no encontré evidencia" cuando los documentos no alcanzan, sin llamar al modelo |
| RF-18 | Mantener conversaciones con preguntas de seguimiento y un alcance de documentos |
| RF-19 | Detener una respuesta en curso |
| RF-20 | Valorar una respuesta como útil o no útil |
| RF-21 | Mostrar analíticas de uso a owners y admins |
| RF-22 | Ofrecer una demo pública de solo lectura que se restablece cada noche |
| RF-23 | Registrar en una auditoría las acciones sensibles (logins fallidos, cambios de rol, borrados) |

### Requerimientos no funcionales

Siguiendo la guía de arquitectura, los requisitos de velocidad se escriben con **percentiles**: "p95
menor a X" significa que el 95 % de las veces tarda X o menos (el promedio esconde los casos lentos).

| Código | Atributo de calidad | Requisito | Medido |
|---|---|---|---|
| RNF-01 | Seguridad (aislamiento) | Ninguna organización puede ver datos de otra, aunque el código olvide filtrar | Tests de seguridad con y sin filtro del backend; RLS en PostgreSQL |
| RNF-02 | Seguridad (sesiones) | Contraseñas con Argon2id; acceso de 15 min; renovación rotativa; reuso de un token rotado cierra todas las sesiones de esa familia | Tests de integración |
| RNF-03 | Seguridad (abuso) | Límites: 20 logins por IP por minuto, 10 registros por IP por hora, 10 preguntas por usuario por minuto (demo: 3 por minuto y 20 por día por IP, 200 por día en total) | Tests y configuración |
| RNF-04 | Seguridad de IA | Los documentos son datos, no instrucciones; la salida no puede contener HTML ni imágenes | 8 de 8 ataques resistidos |
| RNF-05 | Privacidad | Los documentos y las preguntas no salen del servidor; ninguna API de IA comercial | Arquitectura (Ollama local) |
| RNF-06 | Rendimiento (búsqueda) | p95 de la búsqueda menor a 300 ms | p95 = 95 ms (PC de desarrollo, corpus completo) |
| RNF-07 | Rendimiento (respuesta) | Mostrar el progreso desde el primer segundo y la posición en la cola | Eventos `queued` y mensajes de espera |
| RNF-08 | Rendimiento (primera palabra) | Objetivo: primera palabra en menos de 20–30 s de forma consistente | En la PC: p50 = 16,8 s. En el VPS sin GPU: ~15 s con el modelo cargado y hasta ~1 min o más en frío (en mejora) |
| RNF-09 | Calidad de respuestas | Abstenerse cuando no hay evidencia; citas inválidas = 0 | Abstención 11/11; 0 citas inválidas |
| RNF-10 | Disponibilidad | Copias de seguridad diarias cifradas; volver a la versión anterior en segundos | restic (7 diarias, 4 semanales); `rollback.sh` |
| RNF-11 | Mantenibilidad | Linters, tipos estrictos y tests en cada cambio; cada decisión con su ADR | CI en GitHub Actions; 15 ADR |
| RNF-12 | Usabilidad | Interfaz en español, sin capacitación: un chat con fuentes | Demo pública usada sin instrucciones |
| RNF-13 | Costo | Costo adicional de operación cero | Ver factibilidad económica |
| RNF-14 | Portabilidad | Corre igual en la PC (Podman) y en el servidor (Docker) | `compose.yaml` y `compose.prod.yaml` |

## Procesos de negocio

### Proceso de consulta con el sistema

El recuadro marca la parte que el sistema reemplaza respecto del proceso manual del
[capítulo 2](02-marco-general.md#procesos-actuales-en-una-organización-sin-el-sistema).

```mermaid
flowchart TD
    A([Surge una duda]) --> B[Escribe la pregunta<br/>en DocuMind]
    subgraph S [Lo hace el sistema]
        B --> C[Busca por significado<br/>y por palabras en todos<br/>los documentos]
        C --> D{¿Hay evidencia<br/>suficiente?}
        D -- No --> E[Responde<br/>'no encontré evidencia']
        D -- Sí --> F[Redacta la respuesta<br/>citando cada dato]
        F --> G[Guarda la conversación<br/>y las citas]
    end
    G --> H[Lee la respuesta]
    H --> I{¿Quiere comprobarla?}
    I -- Sí --> J[Abre la cita: PDF en la<br/>página, texto resaltado]
    I -- No --> K
    J --> K([Duda resuelta,<br/>con fuente registrada])
    E --> L([Sabe que el dato no está<br/>en los documentos cargados])
```

### Proceso de carga de un documento

```mermaid
flowchart TD
    A([Hay un documento nuevo]) --> B[Member o admin<br/>lo sube]
    B --> C{¿Tipo real válido,<br/>tamaño y páginas OK?}
    C -- No --> D([Mensaje claro:<br/>tipo no permitido, dañado,<br/>con contraseña...])
    C -- Sí --> E{¿Ya existe el<br/>mismo contenido?}
    E -- Sí --> F([Avisa que es un duplicado])
    E -- No --> G[Se guarda y queda<br/>'pendiente']
    G --> H[El worker extrae el texto,<br/>OCR si hace falta,<br/>fragmentos y embeddings]
    H --> I{¿Terminó bien?}
    I -- No --> J([Queda 'falló' con el error,<br/>se puede reprocesar])
    I -- Sí --> K([Queda 'listo' para<br/>buscar y preguntar])
```

## Diagramas de casos de uso

### Definición de casos de uso

Vista general del sistema. Las flechas punteadas indican que un actor hereda lo que puede hacer el
de abajo (un admin puede todo lo de un member, etc.).

```mermaid
flowchart LR
    V(["👤 Visitante"])
    VW(["👤 Viewer"])
    MB(["👤 Member"])
    AD(["👤 Admin"])
    OW(["👤 Owner"])
    DM(["👤 Visitante<br/>de la demo"])
    W(["⚙️ Worker<br/>(sistema)"])

    MB -.-> VW
    AD -.-> MB
    OW -.-> AD

    subgraph SIS [DocuMind AI]
        UC1((Registrarse))
        UC2((Iniciar sesión))
        UC3((Entrar a la demo))
        UC4((Aceptar invitación))
        UC5((Buscar))
        UC6((Preguntar))
        UC7((Ver la fuente<br/>de una cita))
        UC8((Valorar respuesta))
        UC9((Gestionar<br/>conversaciones))
        UC10((Subir documento))
        UC11((Versionar / borrar<br/>documento))
        UC12((Invitar miembro))
        UC13((Gestionar miembros))
        UC14((Ver analíticas))
        UC15((Crear organización))
        UC16((Procesar documento))
    end

    V --- UC1
    V --- UC2
    V --- UC3
    V --- UC4
    DM --- UC5
    DM --- UC6
    VW --- UC5
    VW --- UC6
    VW --- UC7
    VW --- UC8
    VW --- UC9
    MB --- UC10
    MB --- UC11
    AD --- UC12
    AD --- UC13
    AD --- UC14
    OW --- UC15
    W --- UC16
```

### Descripción de casos de uso

#### CU-01 Iniciar sesión

| Campo | Descripción |
|---|---|
| Breve descripción | La persona se identifica con email y contraseña y obtiene una sesión |
| Actores | Visitante |
| Precondiciones | La cuenta existe y está activa |
| Flujo principal | 1. Ingresa email y contraseña. 2. El sistema verifica la contraseña (Argon2id). 3. Crea un token de acceso de 15 minutos y un token de renovación, en cookies seguras. 4. Muestra la organización activa |
| Flujos alternativos | 2a. Datos incorrectos: "Email o contraseña incorrectos" y se registra en la auditoría. 2b. Más de 20 intentos por minuto desde la misma IP: se rechaza hasta el minuto siguiente |
| Postcondiciones | Sesión abierta; se renueva sola mientras se use (14 días como máximo sin uso) |

#### CU-02 Entrar a la demo

| Campo | Descripción |
|---|---|
| Breve descripción | Un visitante prueba el sistema sin registrarse |
| Actores | Visitante |
| Precondiciones | La demo está habilitada en el servidor |
| Flujo principal | 1. Pulsa "Probar la demo sin registrarte". 2. El sistema abre una sesión con la cuenta de demo, en solo lectura. 3. Le asigna un identificador de visitante para que su historial sea privado |
| Flujos alternativos | 3a. Intenta subir, borrar o invitar: "La cuenta de demostración es de solo lectura" |
| Postcondiciones | El visitante puede buscar y preguntar con límites; su historial se borra cada noche |

#### CU-03 Subir documento

| Campo | Descripción |
|---|---|
| Breve descripción | Un miembro carga un archivo para que se pueda consultar |
| Actores | Member, Admin, Owner |
| Precondiciones | Sesión abierta con permiso de carga |
| Flujo principal | 1. Elige el archivo. 2. El sistema verifica tamaño (≤ 25 MB), páginas (≤ 500) y el **tipo real** por su firma. 3. Calcula el SHA-256 y verifica que no exista. 4. Guarda el archivo con un nombre aleatorio. 5. Responde enseguida con estado "pendiente" y encola el procesamiento |
| Flujos alternativos | 2a. Tipo no permitido, contenido que no coincide con la extensión, vacío, dañado o con contraseña: mensaje específico. 3a. Duplicado: avisa cuál es el documento existente |
| Postcondiciones | Documento "pendiente"; un worker lo procesa (CU-04) |

#### CU-04 Procesar documento

| Campo | Descripción |
|---|---|
| Breve descripción | El sistema prepara un documento para la búsqueda |
| Actores | Worker (sistema) |
| Precondiciones | Hay un trabajo pendiente en la cola |
| Flujo principal | 1. Verifica que el documento sea de la organización de la tarea. 2. Extrae el texto por página. 3. Aplica OCR a las páginas con poco texto. 4. Normaliza el texto. 5. Lo divide en fragmentos por títulos y párrafos (~450 tokens, con un pequeño solapamiento), guardando páginas y sección. 6. Calcula los embeddings por lotes. 7. Indexa vectores y texto. 8. Marca el documento "listo" |
| Flujos alternativos | Error en cualquier paso: reintenta; si no se recupera, queda "falló" con el error guardado |
| Postcondiciones | Los fragmentos del documento aparecen en la búsqueda y en el chat |

#### CU-05 Preguntar

| Campo | Descripción |
|---|---|
| Breve descripción | La persona hace una pregunta y recibe una respuesta citada |
| Actores | Viewer, Member, Admin, Owner, Visitante de la demo |
| Precondiciones | Sesión abierta; hay documentos listos |
| Flujo principal | 1. Escribe la pregunta (en una conversación nueva o existente). 2. El sistema guarda la pregunta y la usa como título si es la primera. 3. Busca los mejores fragmentos (si es un seguimiento, suma la pregunta anterior). 4. Si hay evidencia suficiente, arma el contexto con fragmentos numerados. 5. Espera su turno en la cola de generación (muestra la posición). 6. El modelo redacta la respuesta, que llega palabra por palabra. 7. Se validan las citas y se muestran sus fuentes. 8. Se guarda la respuesta con sus citas |
| Flujos alternativos | 4a. Sin evidencia: "No encontré evidencia en los documentos", sin llamar al modelo. 6a. La persona pulsa "Detener": se guarda lo escrito hasta ahí. 6b. Falla el modelo: se informa el error y se guarda como fallida. 7a. El modelo cita un número que no existe: la cita se borra del texto |
| Postcondiciones | Pregunta y respuesta guardadas en la conversación, con sus citas |

#### CU-06 Ver la fuente de una cita

| Campo | Descripción |
|---|---|
| Breve descripción | La persona comprueba de dónde sale un dato |
| Actores | Cualquier usuario con sesión |
| Precondiciones | Hay una respuesta con citas |
| Flujo principal | 1. Pulsa una cita `[n]`. 2. Se abre un panel con el documento, las páginas y el fragmento citado (las oraciones que respaldan la respuesta). 3. Si es un PDF, se descarga por la API, se abre en la página del chunk donde está el fragmento y se resalta el texto |
| Flujos alternativos | 3a. El documento se borró: se muestra el fragmento guardado. 3b. No es PDF: se muestra solo el fragmento |
| Postcondiciones | Ninguna (solo lectura) |

#### CU-07 Invitar miembro

| Campo | Descripción |
|---|---|
| Breve descripción | Un admin suma a una persona a la organización |
| Actores | Admin, Owner |
| Precondiciones | Sesión con permiso de invitar |
| Flujo principal | 1. Ingresa email y rol (solo roles por debajo del propio, salvo el owner). 2. El sistema crea un token aleatorio, guarda solo su hash y fija el vencimiento. 3. Envía el email (o muestra el link para copiarlo). 4. La persona abre el link, inicia sesión o se registra, y acepta |
| Flujos alternativos | 1a. Ya es miembro o ya tiene una invitación pendiente: aviso. 4a. Venció, se usó o se revocó: "pedí una nueva". 4b. El email no coincide: se rechaza |
| Postcondiciones | La persona es miembro con el rol indicado; queda en la auditoría |

#### CU-08 Ver analíticas

| Campo | Descripción |
|---|---|
| Breve descripción | Un admin ve cómo se usa el sistema en su organización |
| Actores | Admin, Owner |
| Precondiciones | Sesión con permiso de analíticas |
| Flujo principal | 1. Abre "Analíticas". 2. El sistema muestra preguntas por día, documentos procesados, preguntas sin respuesta y valoraciones útil / no útil |
| Postcondiciones | Ninguna |

### Construcción de diagramas por subsistema

#### Subsistema de acceso

```mermaid
flowchart LR
    V(["👤 Visitante"]) --- R((Registrarse))
    V --- L((Iniciar sesión))
    V --- D((Entrar a la demo))
    V --- A((Aceptar invitación))
    U(["👤 Usuario con sesión"]) --- S((Cerrar sesión))
    U --- RN((Renovar sesión))
    L -. incluye .-> RN
```

#### Subsistema de documentos

```mermaid
flowchart LR
    M(["👤 Member"]) --- S((Subir documento))
    M --- V((Subir versión))
    M --- B((Borrar los propios))
    A(["👤 Admin"]) --- BA((Borrar cualquiera))
    A --- RP((Reprocesar))
    VW(["👤 Viewer"]) --- L((Ver y descargar))
    W(["⚙️ Worker"]) --- P((Procesar documento))
    S -. incluye .-> VT((Validar tipo real))
    S -. dispara .-> P
```

#### Subsistema de consulta

```mermaid
flowchart LR
    U(["👤 Viewer / Member /<br/>Admin / Owner / Demo"]) --- B((Buscar))
    U --- P((Preguntar))
    U --- C((Ver fuente))
    U --- VA((Valorar))
    U --- H((Gestionar<br/>conversaciones))
    P -. incluye .-> BH((Búsqueda híbrida))
    P -. extiende .-> SE((Responder<br/>'sin evidencia'))
```

#### Subsistema de organización

```mermaid
flowchart LR
    O(["👤 Owner"]) --- C((Crear organización))
    A(["👤 Admin"]) --- I((Invitar))
    A --- RV((Revocar invitación))
    A --- CR((Cambiar rol))
    A --- Q((Quitar miembro))
    A --- AN((Ver analíticas))
    VW(["👤 Viewer"]) --- VM((Ver miembros))
```
