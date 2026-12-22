# DocuMind AI — Documentación del proyecto

Documentación formal del sistema, con la estructura clásica de una carpeta de proyecto de
**análisis de sistemas** (identificación, marco general, investigación preliminar, análisis, diseño y anexos).
La parte de arquitectura sigue la guía *Arquitectura de software desde cero* (monolito modular,
capas, arquitectura hexagonal, acoplamiento y cohesión, percentiles).

Esta carpeta es para **leer el sistema de punta a punta**. La documentación técnica del día a día
(planes, etapas, ADR, informes de evaluación, runbook) sigue en [`docs/`](../docs/), y esta carpeta
la enlaza cuando hace falta el detalle.

> Los diagramas están en [Mermaid](https://mermaid.js.org/): GitHub y la mayoría de los editores
> de Markdown los dibujan solos. Los datos (modelos, endpoints, estados, métricas) salen del
> código y de los informes del repositorio al 21/12/2026.

## Versión en PDF

Todo el documento, con portada, índice y diagramas dibujados, está en
[`DocuMind-AI-Documentacion.pdf`](DocuMind-AI-Documentacion.pdf). Después de cambiar un capítulo se
vuelve a generar (necesita `google-chrome` y `npm`):

```bash
cd backend && uv run --no-project --with markdown-it-py --with websockets \
    python ../documentacion/generar_pdf.py
```

## Índice

| Capítulo | Contenido |
|---|---|
| [Introducción](00-introduccion.md) | Qué es este documento y cómo está organizado |
| [1. Identificación del proyecto](01-identificacion-del-proyecto.md) | Nombre, siglas, autor, participantes |
| [2. Marco general](02-marco-general.md) | El problema en las organizaciones, a quién va dirigido, procesos actuales |
| [3. Investigación preliminar](03-investigacion-preliminar.md) | Problemática, propuesta, objetivos, alcance, factibilidad, recursos, calendarización, usuarios |
| [4. Análisis del sistema](04-analisis-del-sistema.md) | Metodología, requerimientos, procesos de negocio, casos de uso |
| [5. Arquitectura del sistema](05-arquitectura.md) | Estilo de arquitectura, módulos, capas, puertos y adaptadores, decisiones |
| [6. Diseño del sistema](06-diseno-del-sistema.md) | Modelo ambiental, DFD, DER, diccionario de datos, secuencias, estados, componentes, red, vistas, módulos |
| [7. Pruebas y calidad](07-pruebas-y-calidad.md) | Tipos de pruebas, evaluación de la IA, métricas |
| [8. Implementación y operación](08-implementacion-y-operacion.md) | Despliegue, backups, monitoreo, mantenimiento |
| [9. Anexos](09-anexos.md) | API, variables de entorno, glosario, referencias |
