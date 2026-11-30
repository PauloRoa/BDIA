# Decision de personalizacion: proponer_relaciones

## 1. El problema
La tarea `proponer_relaciones` recibe las entidades de un negocio y debe devolver las relaciones entre ellas, cada una con `origen`, `destino` y un `tipo` entre `1:1`, `1:N` y `N:M`. Revisé 20 respuestas reales (20 conjuntos distintos de 4 entidades) con una lista fija de criterios: JSON válido con la clave `relaciones`; exactamente las claves `origen`, `destino` y `tipo`; `tipo` permitido; origen y destino presentes en la entrada; sin autorrelaciones ni relaciones repetidas. 19 cumplieron (95 %) y 1 (5 %) devolvió el tipo `N:1`, que el contrato no permite (entrada: Socio, Plan, Clase, Entrenador). El detalle queda en un registro local, no versionado. Con solo 20 respuestas, el porcentaje real de fallas podría llegar a cerca de 25 % (intervalo binomial exacto al 95 %).

## 2. Resultado del metodo de decision
- RAG: 2 puntos
- PEFT: 1 punto
- Fine-tuning completo: 0 puntos

Ganadora: RAG, sin empate. Respuestas y evidencia:
- Información cambia seguido: False. La entrada es solo la lista de entidades; el corpus de apoyo tiene 7 documentos y todos tienen como última modificación el 16 de noviembre.
- Problema de formato o tono: False. 1 de 20 respuestas (5 %) incumplió; el umbral es 3 o más.
- Dataset grande y de calidad: False. 16 ejemplos etiquetados frente a 200.
- Presupuesto limitado o iterar rápido: True. Necesito ver el efecto de un cambio el mismo día y el plazo de entrega no permite esperar. No es una restricción de dinero: hay crédito disponible y entrenar cuesta del orden de centavos (estimación, no medida).
- Múltiples variantes: False. Una tarea, un idioma y un tipo de usuario.

Segunda corrida, cambiando solo la respuesta de presupuesto a False: RAG 0, PEFT 0, fine-tuning completo 0, empate triple. El puntaje de RAG (2) y su ventaja sobre PEFT (1) vienen solo de esa respuesta: sin urgencia, el método no recomienda ninguna técnica para este caso.

## 3. Tecnica elegida y por que
Elijo RAG. El puntaje dio un ganador claro (2 contra 1), y lo decide una sola respuesta, la de iterar rápido; por eso lo reviso con criterio propio. RAG tiene sentido aquí por costos reales: no exige etiquetar ejemplos (PEFT necesitaría 184 más, unas 15,3 horas a 5 minutos cada uno); un cambio en el corpus se ve el mismo día, al reindexar y volver a medir; y reutiliza lo ya construido (corpus, indexación con `indexar_corpus.py` y recuperación con `recuperacion.py`). Además, la única falla observada (`N:1`) es de tipo y convención de relación, y el corpus no cubre hoy ese tema: una búsqueda de "uno a uno", "uno a muchos", "1:1", "1:N", "1 a N" y "one-to" no encuentra nada sobre relaciones 1:1 o 1:N en los 7 documentos; la única coincidencia es el documento de relaciones N:M.

Descarto el fine-tuning completo y PEFT por ahora: con 16 ejemplos frente a 200 faltaría reunir datos antes de entrenar, y el problema medido es pequeño. PEFT sería la alternativa si, con RAG, el formato fallara en 3 o más de 20 respuestas.

Límites de esta decisión: la muestra es de 20 respuestas y la falla es de un solo caso. Una alternativa más simple, no probada, sería restringir `tipo` con un `enum` en el `response_schema`, que hoy lo deja como texto libre. Tampoco he verificado que agregar contexto recuperado reduzca la falla; es una hipótesis que se mide en la sección 4.

## 4. Que necesitarias para ejecutarla
Técnica elegida: RAG.
- Corpus actual: 7 documentos en `corpus/` (4.810 bytes en total; entre 604 y 731 bytes cada uno). Ninguno menciona "uno a uno", "uno a muchos", "1:1" ni "1:N" (búsqueda con grep: 0 coincidencias en los 7).
- Corpus faltante: 1 documento nuevo sobre relaciones 1:1 y 1:N, con la convención de dirección (el origen es el lado "1"). Quedarían 8 documentos. Tamaño similar a los actuales (unos 700 bytes). Tiempo de redacción estimado: 10 minutos (supuesto mío).
- Ejemplos etiquetados: 0 que etiquetar (con PEFT serían 184 más, unas 15,3 horas a 5 minutos cada uno).
- Pasos: reindexar el corpus (1 ejecución del indexador), agregar el contexto recuperado al prompt de `proponer_relaciones` y repetir las mismas 20 entradas. Criterio de éxito: 1 falla o menos de 20, igualando o mejorando el resultado actual (1 de 20) y quedando bajo el umbral de 3.