# Capítulo 3 — Investigación preliminar

## Problemática general

Las organizaciones guardan cada vez más conocimiento en documentos (leyes, contratos, convenios,
manuales), pero **consultarlos es lento y depende de las personas**: hay que saber en qué archivo
está el dato, adivinar con qué palabras está escrito y leer hasta encontrarlo. Los documentos
escaneados ni siquiera se pueden buscar. Las respuestas no quedan registradas y la misma duda se
investiga una y otra vez.

Las herramientas de inteligencia artificial en la nube ayudan, pero traen tres problemas:

1. **Confidencialidad**: hay que subir documentos internos a un tercero.
2. **Costo**: se paga por uso, y el costo crece con cada pregunta.
3. **Confianza**: pueden "inventar" una respuesta convincente sin mostrar de dónde sale.

## Propuesta para el sistema

Desarrollar un sistema web, **DocuMind AI**, donde cada organización suba sus documentos y les
pregunte en lenguaje natural. El sistema:

- procesa cada documento una sola vez (extrae el texto, aplica OCR a las páginas escaneadas, lo
  divide en fragmentos y calcula su "significado" numérico);
- ante cada pregunta, busca los fragmentos más relevantes **por significado y por palabras**;
- le pide a un modelo de lenguaje local que responda **solo con esos fragmentos** y que cite cada
  dato con `[1]`, `[2]`...;
- valida las citas, muestra la respuesta mientras se escribe y permite abrir la página exacta del
  documento con el texto resaltado;
- si los documentos no responden la pregunta, lo dice, en lugar de inventar.

Esta técnica se llama **RAG** (*Retrieval-Augmented Generation*, generación aumentada con
recuperación): primero se recupera la información y después se genera la respuesta con ella.

## Justificación de la propuesta

- **Ahorra tiempo**: una pregunta reemplaza la búsqueda manual en varios documentos.
- **Es verificable**: cada respuesta trae su fuente; la persona puede comprobarla en un clic.
- **Es privada**: los documentos y las preguntas no salen del servidor de la organización.
- **No tiene costo por uso**: los modelos de IA son de código abierto y corren en el propio servidor.
- **Encuentra lo que Ctrl+F no encuentra**: la búsqueda por significado relaciona "internet" con
  "conectividad".

## Importancia y beneficios

- Respuestas en segundos (o en un minuto en un servidor sin GPU), con su cita.
- Búsqueda en documentos escaneados gracias al OCR.
- Historial de conversaciones por persona, con preguntas de seguimiento ("¿y si tengo más de diez
  años de antigüedad?").
- Roles y permisos por organización; invitaciones por email.
- Analíticas para administradores: preguntas por día, preguntas sin respuesta, respuestas
  marcadas como útiles o no útiles.
- Seguridad frente a documentos maliciosos (*prompt injection*: texto escondido en un documento que
  intenta darle órdenes a la IA).

## Objetivo general del sistema

Permitir que los miembros de una organización consulten en lenguaje natural sus propios documentos
y obtengan respuestas citadas y verificables, con inteligencia artificial que corre en el servidor
propio.

## Objetivos específicos del sistema

1. Gestionar organizaciones, miembros, roles e invitaciones.
2. Subir, versionar, listar, descargar y borrar documentos, validando su tipo real.
3. Procesar los documentos en segundo plano: texto, OCR, fragmentos e índices de búsqueda.
4. Buscar fragmentos por significado y por palabras, y combinar ambos resultados.
5. Responder preguntas en streaming, con citas validadas que abren la página del PDF.
6. Guardar conversaciones privadas, con seguimiento y valoración de cada respuesta.
7. Mostrar analíticas de uso a los administradores.
8. Proteger los datos: aislamiento entre organizaciones, sesiones seguras, límites de uso y
   auditoría de acciones sensibles.

## Alcance de la propuesta

| Incluido | Fuera del alcance (versiones futuras) |
|---|---|
| Registro, login, organizaciones con roles owner, admin, member y viewer | Inicio de sesión con Google u otros proveedores (SSO) |
| Upload de PDF (con texto o escaneado), DOCX, TXT y Markdown, hasta 25 MB | Planillas, imágenes sueltas, correos, audio |
| Procesamiento asíncrono: extracción, OCR, fragmentos, embeddings | Edición de documentos dentro del sistema |
| Búsqueda híbrida (por significado y por palabras) | Búsqueda entre organizaciones |
| Chat con streaming y citas que abren el PDF en la página | Agentes que ejecutan acciones |
| Evaluación con preguntas propias y métricas publicadas | Entrenamiento propio de modelos |
| Analíticas por organización y panel técnico (Grafana) | Aplicación móvil nativa |
| Demo pública de solo lectura | Integración con Dolibarr (primera extensión prevista) |

## Limitaciones de la propuesta

- **Velocidad**: el servidor no tiene GPU. Una pregunta nueva tarda alrededor de **un minuto**
  hasta la primera palabra; el modelo lee el contexto a ~26 tokens por segundo y escribe a ~6,5.
  Se atiende **una respuesta por vez** (las demás esperan en una cola y ven su posición).
- **Tamaño del modelo**: con 8 GB de RAM compartidos se usa un modelo chico (`llama3.2:3b`), que a
  veces cita la página equivocada o redacta con menos precisión que un modelo grande. Por eso cada
  respuesta muestra sus fuentes.
- **Idioma**: está optimizado para español (búsqueda por palabras con el diccionario español de
  PostgreSQL).
- **Registro cerrado en producción**: por ahora las cuentas las crea el administrador del sistema;
  el público usa la demo.
- **Sin correo en producción** por ahora (las invitaciones muestran el link para copiarlo).

## Factibilidad del sistema

### Factibilidad técnica

Todo el software es libre y está probado en producción. El hardware necesario es el que ya existe:

| Componente | Requisito | Disponible |
|---|---|---|
| Servidor | 4 vCPU, 8 GB de RAM, ~10 GB de disco para modelos e imágenes | VPS Contabo de 4 vCPU, 8 GB, 96 GB (compartido; DocuMind usa ~5 GB de RAM con los modelos cargados) |
| Modelos de IA | Embeddings multilingües y un LLM de 1–3B cuantizado | `bge-m3` (1,2 GB) y `llama3.2:3b` (2,6 GB) en Ollama |
| Red | Publicación HTTPS sin abrir puertos | Cloudflare Tunnel (gratuito) |
| Cliente | Navegador moderno (Chrome, Firefox, Edge, Safari) | Cualquier PC o celular |

**Conclusión:** el sistema es técnicamente factible; está desplegado y funcionando desde el
16/11/2026.

### Factibilidad operativa

El uso es el de un chat: escribir una pregunta y leer la respuesta. No requiere capacitación
especial. Los administradores necesitan saber invitar miembros y subir documentos, tareas con
pantallas guiadas. La operación del servidor (despliegue, backups, restauración) está escrita paso a
paso en el [runbook](../docs/operations/runbook.md) y automatizada con scripts.

**Conclusión:** operativamente factible; la demo pública la usan visitantes sin ninguna explicación
previa.

### Factibilidad económica

La regla del proyecto es **costo adicional cero**: solo software libre y planes gratuitos.

| Concepto | Herramienta | Costo adicional |
|---|---|---|
| Servidor | VPS Contabo (ya pago, compartido con otros proyectos) | $0 (costo existente: [completar]) |
| Dominio y DNS | Cloudflare, plan Free (dominio ya pago) | $0 (costo existente: [completar]) |
| Publicación HTTPS | Cloudflare Tunnel | $0 |
| Modelos de IA | Ollama + `bge-m3` (MIT) + `llama3.2:3b` (Llama 3.2 Community License) | $0, sin costo por pregunta |
| Base de datos, cola, proxy | PostgreSQL, pgvector, Valkey, Caddy | $0 |
| Integración continua | GitHub Actions (repositorio público) | $0 |
| Monitoreo | Prometheus y Grafana en el mismo servidor | $0 |
| Backups | restic (copias cifradas que la PC descarga por `rsync`) | $0 |
| **Total adicional** | | **$0** |

Como comparación, una solución con una API de IA comercial cobra por cada pregunta y cada documento
procesado, además de exponer los documentos a un tercero.

**Conclusión:** económicamente factible: el sistema no agrega costos a los recursos que ya existían.

## Recursos preliminares requeridos

### Recursos humanos

| Para | Quién |
|---|---|
| Desarrollo del sistema | Un desarrollador (el autor), con un asistente de programación con IA |
| Operación del sistema | El mismo autor: despliegues, backups y monitoreo, con el runbook |
| Uso del sistema | Miembros de cada organización; no necesitan conocimientos técnicos |

### Recursos de software (para el desarrollo)

| Software | Utilizado para |
|---|---|
| Python 3.12 + uv | Lenguaje y gestor de paquetes del backend |
| FastAPI, Pydantic, SQLAlchemy, Alembic | API, validación, acceso a datos, migraciones |
| Celery + Valkey | Cola de tareas en segundo plano |
| PostgreSQL 16 + pgvector | Base de datos, búsqueda de texto y de vectores |
| PyMuPDF, python-docx, OCRmyPDF, Tesseract | Lectura de documentos y OCR |
| Ollama | Ejecución local de los modelos de IA |
| Next.js, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, pdf.js | Interfaz web y visor de PDF |
| Podman / Docker Compose, Caddy, Cloudflare Tunnel | Contenedores, proxy interno y publicación |
| Prometheus, Grafana, restic | Monitoreo, alertas y backups |
| Git, GitHub, GitHub Actions | Versionado, revisión y pruebas automáticas |
| Ruff, Mypy, Pytest, ESLint, Vitest, Trivy, Bandit, pip-audit | Calidad, tipos, pruebas y seguridad |
| Claude Code | Asistencia de programación |

### Recursos de hardware

| Equipo | Uso |
|---|---|
| PC de desarrollo (Linux, 32 GB de RAM, GPU AMD RX 6600) | Desarrollo, pruebas, evaluación de modelos |
| VPS Contabo (4 vCPU, 8 GB de RAM, 96 GB) | Producción |

## Descripción de la asignación de tareas

El desarrollo se dividió en **13 etapas** (de 0 a 12), cada una con su objetivo, sus tareas y sus
criterios de terminado escritos antes de programar ([`docs/etapas/`](../docs/etapas/)). Las etapas
se agrupan en cuatro fases:

| Fase | Etapas | Resultado |
|---|---|---|
| A — Base | 0 a 3 | Esqueleto, autenticación, organizaciones, despliegue |
| B — Documentos | 4 y 5 | Upload seguro, procesamiento, OCR y fragmentos |
| C — IA | 6 a 9 | Búsqueda híbrida, respuestas con citas, conversaciones, seguridad de IA |
| D — Producción | 10 a 12 | Monitoreo, operación robusta, demo pública |

## Calendarización

Fechas reales del historial del repositorio (83 commits hasta el 21/12/2026). El despliegue (etapa 3)
se postergó al final por decisión del autor, para hacerlo junto con la preparación del servidor.

```mermaid
gantt
    title DocuMind AI — desarrollo por etapas (2026)
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Fase A — Base
    Etapa 0 · preparación           :done, e0, 2026-11-05, 1d
    Etapa 1 · esqueleto del backend :done, e1, 2026-11-05, 2d
    Etapa 2 · autenticación y organizaciones :done, e2, 2026-11-06, 3d
    section Fase B — Documentos
    Etapa 4 · upload seguro          :done, e4, 2026-11-08, 1d
    Etapa 5 · workers, OCR, chunking :done, e5, 2026-11-08, 2d
    section Fase C — IA
    Etapa 6 · evaluación y búsqueda híbrida :done, e6, 2026-11-10, 2d
    Etapa 7 · RAG con citas          :done, e7, 2026-11-12, 1d
    Etapa 8 · conversaciones         :done, e8, 2026-11-13, 3d
    Etapa 9 · seguridad de IA        :done, e9, 2026-11-15, 1d
    section Fase D — Producción
    Etapa 10 · observabilidad        :done, e10, 2026-11-15, 1d
    Etapa 11 · producción robusta    :done, e11, 2026-11-15, 1d
    Etapa 12 · demo pública          :done, e12, 2026-11-15, 1d
    Etapa 3 · primer despliegue      :done, e3, 2026-11-16, 1d
    section Mejoras
    Mejoras tras el uso real         :active, m1, 2026-12-21, 1d
```

## Descripción de usuarios

| Usuario | Descripción | Puede |
|---|---|---|
| **Visitante** | Persona sin cuenta | Registrarse (si el registro está abierto), iniciar sesión, entrar a la demo |
| **Owner** | Quien creó la organización | Todo: incluso cambiar el rol de cualquier miembro y administrar la organización |
| **Admin** | Administrador designado | Invitar, cambiar roles y quitar miembros de rango menor, borrar cualquier documento, ver analíticas |
| **Member** | Miembro con permiso de carga | Subir documentos y versiones, borrar los propios, buscar, preguntar, ver miembros |
| **Viewer** | Lector | Buscar, preguntar, ver documentos y miembros; no sube ni borra |
| **Visitante de la demo** | Usuario compartido de solo lectura | Preguntar y buscar en la organización de demo, con un límite de preguntas; su historial es privado por navegador y se borra cada noche |
| **Administrador del sistema** | Quien opera el servidor | Desplegar, hacer backups, crear cuentas mientras el registro está cerrado |

Regla general de permisos: un recurso de otra organización responde **404** (como si no
existiera), y la falta de permiso por rol dentro de la propia organización responde **403**.
