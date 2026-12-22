# Capítulo 2 — Marco general del proyecto

## A quién va dirigido

DocuMind AI no se hizo para una única empresa: es una **plataforma multi-organización**. Cada
organización que se registra tiene su propio espacio, aislado de las demás, con sus documentos,
sus miembros y sus conversaciones.

Está pensada para organizaciones chicas y medianas que trabajan con mucho texto y necesitan
encontrar rápido "qué dice el documento" con la fuente a la vista, por ejemplo:

| Tipo de organización | Documentos típicos | Pregunta típica |
|---|---|---|
| Estudio contable o jurídico | Leyes, decretos, convenios colectivos, contratos | "¿Cuántos días de vacaciones corresponden con 12 años de antigüedad?" |
| Área de recursos humanos | Convenio, reglamento interno, políticas | "¿Qué dice el reglamento sobre el teletrabajo?" |
| Pyme con proveedores | Contratos, pliegos, condiciones comerciales | "¿Qué plazo de preaviso fija el contrato con el proveedor X?" |
| Equipo técnico | Manuales, procedimientos, especificaciones | "¿Cuál es el procedimiento para dar de baja un equipo?" |

La **demo pública** usa una organización de ejemplo, *Demo · Leyes argentinas*, con cuatro leyes
(entre ellas la Ley de Contrato de Trabajo 20.744 y la Ley de Teletrabajo 27.555). Cualquier
visitante puede entrar sin registrarse, en modo solo lectura.

## Misión

Que cualquier persona de una organización pueda obtener, en segundos y en su idioma, la respuesta
a una pregunta sobre sus propios documentos, **con la cita exacta que la respalda**, sin que esos
documentos salgan de la organización.

## Visión

Ser una herramienta de consulta documental confiable y de costo cero de operación, que demuestre
que se puede aplicar inteligencia artificial de forma segura y verificable con software libre y un
servidor modesto.

## Objetivo general del proyecto

Desarrollar y poner en producción una plataforma web de consulta documental con inteligencia
artificial local, multi-organización, con respuestas citadas y verificables.

## Objetivos específicos del proyecto

1. Aislar completamente los datos de cada organización, con dos barreras independientes (código y
   base de datos).
2. Procesar documentos PDF (con texto o escaneados), DOCX, TXT y Markdown de hasta 25 MB.
3. Responder preguntas en español citando documento, página y fragmento, y decir "no encontré
   evidencia" cuando los documentos no responden.
4. Medir la calidad de la búsqueda y de las respuestas con un conjunto de preguntas propio, y
   aceptar mejoras solo si mejoran esas métricas.
5. Operar con **costo adicional cero**: software libre sobre un servidor y un dominio ya pagos.
6. Documentar cada decisión técnica para poder defenderla (registros de decisiones, ADR).

## Recursos con los que se cuenta

| Recurso | Descripción |
|---|---|
| Servidor (VPS) | Contabo Cloud VPS: 4 vCPU, 8 GB de RAM, 96 GB de disco, Ubuntu 24.04, **sin GPU**. Compartido con otros proyectos del autor. Ya pago. |
| Dominio | `esteban-russo.com`, administrado en Cloudflare (plan gratuito). Ya pago. |
| PC de desarrollo | Linux (Fedora) con 32 GB de RAM y GPU AMD RX 6600, donde se desarrolla y se prueban modelos más grandes. |
| Servicios gratuitos | GitHub (repositorio público, Actions, Dependabot) y Cloudflare Tunnel. |
| Conocimientos | PHP, JavaScript, Next.js; Python en aprendizaje. |

## Procesos actuales en una organización (sin el sistema)

Hoy, cuando alguien necesita un dato que está en un documento, el proceso suele ser este:

```mermaid
flowchart TD
    A([Surge una duda]) --> B{¿Sabe en qué<br/>documento está?}
    B -- No --> C[Pregunta a un compañero<br/>o busca en carpetas compartidas]
    C --> B
    B -- Sí --> D[Abre el PDF o el Word]
    D --> E[Busca con Ctrl+F<br/>usando las palabras que cree]
    E --> F{¿Lo encuentra?}
    F -- No: el documento usa<br/>otras palabras --> G[Lee el índice o<br/>el documento entero]
    G --> F
    F -- Sí --> H[Lee el artículo o la cláusula]
    H --> I{¿Es un PDF escaneado?}
    I -- Sí: Ctrl+F no funciona --> G
    I -- No --> J([Responde la duda<br/>sin dejar registro de la fuente])
```

### Problemas de ese proceso

- **Depende de saber dónde buscar.** Quien no conoce los documentos depende de quien sí.
- **Ctrl+F busca palabras, no ideas.** Si la ley dice "compensación por gastos de conectividad" y
  la persona busca "internet", no lo encuentra.
- **Los PDF escaneados no se pueden buscar**: son imágenes.
- **No queda registro** de la respuesta ni de su fuente, así que la misma duda se vuelve a
  investigar.
- **Las herramientas de IA comerciales** (chatbots en la nube) resuelven parte de esto, pero obligan
  a subir documentos internos a un tercero, tienen costo por uso y pueden inventar respuestas sin
  mostrar de dónde salen.

## Organización de los usuarios dentro de cada organización

Cada organización del sistema se organiza con cuatro roles, de mayor a menor permiso:

```mermaid
flowchart TD
    O["Owner (propietario)<br/>crea la organización, hace todo"] --> A["Admin (administrador)<br/>invita, maneja miembros, ve analíticas"]
    A --> M["Member (miembro)<br/>sube documentos y consulta"]
    M --> V["Viewer (lector)<br/>solo consulta"]
```

Una persona puede pertenecer a varias organizaciones, con un rol distinto en cada una.
