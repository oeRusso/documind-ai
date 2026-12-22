# 0016 — Búsqueda híbrida ponderada: las palabras pesan menos que el significado

- **Estado:** aceptada (ajusta la fusión de [0008](0008-busqueda-hibrida.md))
- **Fecha:** 2026-12-21
- **Etapa:** mejoras después del despliegue

## Contexto

En la demo, «¿la empresa tiene que pagarme los gastos de internet y luz?» respondió «No encontré
evidencia», aunque el art. 10 de la ley de teletrabajo lo contesta con otras palabras. Por
significado ese artículo salía 1.º; la búsqueda por palabras (une todas con O) traía otros
fragmentos con «empresa», «pagar» o «gastos», y la fusión RRF con pesos iguales los subía: quedaba
7.º, fuera de los ≈ 3 fragmentos que entran en el contexto del modelo. La ADR 0008 ya dejaba
«RRF con pesos» como candidato a medir.

## Opciones consideradas

1. **Reformular la pregunta con el LLM** antes de buscar: entiende sinónimos, pero suma una
   llamada al modelo por pregunta, en un VPS donde la primera palabra ya tarda ≈ 70 s.
2. **Más fragmentos en el contexto**: el modelo lee más texto (más lento) y se pierde con
   contextos largos (ADR 0009).
3. **RRF ponderado**: bajar el peso del ranking por palabras. Sin costo de tiempo.

## Decisión

RRF ponderado con `SEARCH_TEXT_WEIGHT=0.05` (el significado pesa 1), elegido barriendo 1, 0,5,
0,3, 0,1, 0,05 y 0,02 en el dataset.

## Consecuencias

- Las palabras siguen sumando cuando las dos búsquedas coinciden y desempatan. Los términos exactos
  («art. 245», «art 92 bis», «ley 11.544») siguen saliendo primeros, y «artículo 172» sube del 4.º
  al 1.º. **Costo:** «ILT prestación mensual» (q075, una sigla) baja del 5.º al 7.º, así que el
  recall@5 de las 8 preguntas por términos exactos pasa de 1,000 a 0,875 (igual que solo
  significado). Si las siglas resultan frecuentes en el uso real, es lo primero a revisar.
- Con k = 60, la coincidencia entre listas pesa mucho: un peso como 0,3 casi no cambia el orden
  (está explicado en el test de la fusión). Por eso el valor es tan bajo.
- El umbral de «no encontré evidencia» no cambia: usa la similitud por significado.
- El dataset ganó la métrica «en contexto» y 3 preguntas en paráfrasis (q080–q082). Si se cambia el
  modelo de embeddings o el tamaño del contexto, hay que volver a barrer el peso.

## Evidencia

[`docs/evaluation/README.md`](../evaluation/README.md#peso-de-las-palabras-en-la-búsqueda-híbrida-2026-12-21)
y [retrieval-2026-12-21](../evaluation/retrieval-2026-12-21.md): recall@5 0,901 → 0,930,
MRR 0,703 → 0,808, «en contexto» 0,746 → 0,859.
