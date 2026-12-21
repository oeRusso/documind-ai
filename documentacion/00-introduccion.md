# Introducción

Este documento reúne la información de cada etapa del desarrollo de **DocuMind AI**, un sistema
web para consultar documentos: cada organización sube sus documentos (contratos, normativa,
manuales, leyes) y les hace preguntas en español. El sistema responde con **citas verificables**
(documento, página y fragmento) y con un clic abre el PDF en la página citada, con el texto
resaltado.

Toda la inteligencia artificial corre **en el propio servidor**, con modelos de código abierto
(Ollama), sin enviar los documentos a servicios externos y sin costos por uso. El sistema está en
producción en <https://documind.esteban-russo.com>, con una demo pública de solo lectura cargada
con leyes argentinas.

El documento contiene:

1. La **identificación** del proyecto y de quienes participan.
2. El **marco general**: qué problema tienen las organizaciones con su documentación y cómo lo
   resuelven hoy.
3. La **investigación preliminar**: la propuesta, sus objetivos, alcance y limitaciones, la
   factibilidad técnica, operativa y económica, los recursos y la calendarización.
4. El **análisis**: la metodología, los requerimientos por tipo de usuario, los requerimientos
   funcionales y no funcionales, los procesos de negocio y los casos de uso.
5. La **arquitectura**: el estilo elegido (monolito modular con capas y puertos y adaptadores) y
   por qué, con sus ventajas y lo que se resignó.
6. El **diseño**: modelo ambiental, diagramas de contexto y de flujo de datos, modelo de datos y
   diccionario, diagramas de secuencia, de estados, de componentes y de red, vistas y módulos.
7. Las **pruebas**: tests automáticos y la evaluación de la calidad de las respuestas de la IA.
8. La **implementación y operación**: despliegue, copias de seguridad, monitoreo y mantenimiento.
9. Los **anexos**: lista de endpoints de la API, configuración, glosario y referencias.

## Cómo leerlo

- Si buscás **qué hace** el sistema: capítulos 3 y 4.
- Si buscás **cómo está hecho**: capítulos 5 y 6.
- Si buscás **cómo se sabe que funciona**: capítulo 7.
- Las palabras técnicas se explican en el [glosario](09-anexos.md#glosario).
