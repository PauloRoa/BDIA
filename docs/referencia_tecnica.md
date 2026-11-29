# Referencia técnica

Detalle del funcionamiento de cada módulo de Proyecto BDIA. La instalación y los comandos principales están en el [README](../README.md).

## Índice

1. [Alcance](#alcance)
2. [Ejecución de los scripts](#ejecución-de-los-scripts)
3. [Pruebas](#pruebas)
4. [Módulo `src/consumir_gemini.py`](#módulo-srcconsumir_geminipy)
5. [Cliente `src/cliente.py`](#cliente-srcclientepy)
6. [Flujo orquestado `src/enrutamiento.py` y `src/cadena_tres_pasos.py`](#flujo-orquestado-srcenrutamientopy-y-srccadena_tres_pasospy)
7. [Agente `src/agente_con_herramientas.py` y `src/agente_con_memoria.py`](#agente-srcagente_con_herramientaspy-y-srcagente_con_memoriapy)
8. [Indexación `src/indexar_corpus.py`](#indexación-srcindexar_corpuspy)
9. [Recuperación `src/recuperacion.py`](#recuperación-srcrecuperacionpy)
10. [Evaluación `src/evaluacion_recuperacion.py`](#evaluación-srcevaluacion_recuperacionpy)
11. [Registro de latencia y costo `src/registro_rag.py`](#registro-de-latencia-y-costo-srcregistro_ragpy)
12. [Logging y filtro de inyección `src/logging_rag.py`](#logging-y-filtro-de-inyección-srclogging_ragpy)
13. [Dataset de personalización `src/dataset_tuning.py`](#dataset-de-personalización-srcdataset_tuningpy)
14. [Manejo de errores](#manejo-de-errores)
15. [Contenido de `docs/`](#contenido-de-docs)

## Alcance

Repositorio del proyecto de la especialización en IA avanzada (Skillnest / Accenture). Contiene un cliente Python para la API de Google Gemini que arma las peticiones, clasifica los errores del proveedor, reintenta automáticamente los que son momentáneos con backoff exponencial y registra el costo de cada operación. Incluye además un flujo orquestado con LangChain que clasifica cada solicitud según el alcance del servicio y, si describe un negocio, genera en tres pasos encadenados el script de creación de una base de datos PostgreSQL nueva, con respaldos ante fallos en cada ruta. Un agente con herramientas y memoria por sesión responde consultas de modelado, con aprobación humana para su única acción de riesgo alto y un registro de trazas de cada interacción. Un índice vectorial de buenas prácticas de modelado en PostgreSQL, con los documentos divididos en chunks y sus embeddings de Gemini, se guarda en Chroma. Un flujo de recuperación consulta ese índice, arma un prompt con los fragmentos más relevantes numerados y obtiene una respuesta que cita su fuente. Un conjunto de preguntas con sus fragmentos relevantes etiquetados mide la precisión y el recall de esa recuperación y guarda el registro de cada corrida. Otro script mide la latencia de cada etapa del flujo RAG completo y registra los tokens y el costo reales de cada consulta. Un módulo de instrumentación registra cada consulta del flujo RAG como eventos JSON con un identificador de traza, registra el consumo de tokens, descarta del contexto los documentos con intentos de inyección de prompt y bloquea las preguntas con esos intentos. Un conjunto de ejemplos de entrada y salida para personalizar un modelo con PEFT, con su balance por tipo de relación y su validación, se prepara sin llamadas a la API. Completan el repositorio un pipeline de limpieza y tokenización de texto con métricas de precisión, cobertura y F1 para comparar las respuestas del modelo con referencias propias, una revisión manual de esas respuestas con sus límites documentados, la comparación de modelos candidatos, el registro de la decisión de arquitectura sobre el modelo utilizado y un banco de prompts de sistema con salida JSON estructurada, validado por consistencia.

## Ejecución de los scripts

Con el entorno activo, desde la raíz del repositorio:

```
python src/cliente.py
```

Envía una pregunta fija al modelo a través de `consultar_modelo`, el punto de entrada del cliente, y muestra el costo de la operación y el texto generado. Si el proveedor falla de forma momentánea, el cliente reintenta automáticamente. La respuesta varía en cada ejecución, porque proviene de un modelo generativo. Para cambiar la pregunta, se edita la llamada final del archivo.

```
python src/consumir_gemini.py
```

Envía una pregunta fija al modelo `gemini-3.1-flash-lite` (constante `MODELO`) directamente, sin reintentos, y muestra el texto generado.

```
python src/enrutamiento.py
```

Procesa tres solicitudes de ejemplo con el flujo orquestado: la descripción de un negocio, un pedido para modificar una base existente y una pregunta conceptual. Clasifica cada una y la dirige a su ruta: genera el script de creación, rechaza la solicitud por estar fuera de alcance o pide una descripción del negocio. Muestra la respuesta de cada solicitud y el registro de cada petición. Realiza 8 peticiones por ejecución: 4 para la descripción de negocio y 2 para cada una de las otras.

```
python src/cadena_tres_pasos.py
```

Genera, sin clasificación previa, el script de creación para la descripción de negocio de ejemplo (constante `DESCRIPCION_NEGOCIO`). Realiza 3 peticiones por ejecución.

```
python src/agente_con_herramientas.py
```

Ejecuta el agente con tres consultas de verificación (`VERIFICACIONES`): una que debe usar `consultar_buenas_practicas`, una que debe usar `verificar_sentencias_permitidas` y una pregunta general que no debe usar ninguna herramienta. Muestra la respuesta y las herramientas usadas en cada una, y comprueba que coincidan con lo esperado. Ninguna de las tres consultas pide guardar un borrador, por lo que no se solicita aprobación humana. El número de peticiones varía, porque el agente decide cuántas llamadas al modelo necesita.

```
python src/agente_con_memoria.py
```

Ejecuta el agente con memoria en una misma sesión (`supervision_riesgos`) con cuatro consultas: una por cada herramienta de riesgo bajo y dos de `guardar_borrador`, la herramienta de riesgo alto. En esas dos últimas, el programa se detiene y pide por consola la aprobación humana (`s` para aprobar, cualquier otra respuesta rechaza; se espera hasta 60 segundos). Cada ejecución agrega líneas a `docs/trazas_agente.jsonl` y, si se aprueba, crea archivos en `docs/borradores/`. Al terminar imprime las decisiones de aprobación registradas. Como `docs/trazas_agente.jsonl` está versionado como evidencia, cada ejecución lo modifica; para conservar la evidencia original se puede restaurar con `git restore docs/trazas_agente.jsonl`.

```
python src/indexar_corpus.py
```

Lee los documentos `.md` de `corpus/`, los divide en chunks de hasta 500 caracteres con un traslape de 75, calcula un embedding por chunk con `models/gemini-embedding-001` (consume tokens) y los guarda en `vectorstore/`. Al terminar se reconecta al índice guardado y muestra cuántos chunks contiene. Con el corpus actual son 14 chunks de 7 documentos. Si se vuelve a ejecutar, actualiza los chunks que ya existían sin duplicarlos, elimina los que ya no corresponden al corpus y calcula de nuevo los embeddings de todos los chunks. Si falla, muestra el motivo, termina con código 1 y no modifica el índice anterior.

```
python src/recuperacion.py
```

Hace tres preguntas de ejemplo (`PREGUNTAS_DE_PRUEBA`): dos que el corpus responde y una de PostgreSQL que no está en él. Para cada una recupera los 3 chunks más parecidos del índice guardado en `vectorstore/`, arma el prompt con el contexto numerado, lo envía al modelo con `consultar_modelo` y muestra las fuentes recuperadas, la respuesta y la fuente de cada cita. Requiere haber ejecutado antes `python src/indexar_corpus.py`. Realiza 3 cálculos de embeddings y 3 peticiones al modelo por ejecución, sin contar reintentos, y muestra el costo de cada operación del modelo. Si falla, muestra el tipo de la excepción y su detalle técnico, y termina con código 1.

```
python src/evaluacion_recuperacion.py
```

Evalúa la recuperación con 11 preguntas (`CASOS_EVALUACION`): 10 con sus chunks relevantes etiquetados y una que el corpus no puede responder. Antes de consultar comprueba que los ids relevantes existan en el índice. Para cada pregunta recupera del índice guardado en `vectorstore/` los k chunks más parecidos, con k igual a `K_POR_DEFECTO` (3), y calcula la precisión y el recall. Muestra cada pregunta con sus ids relevantes y recuperados, y los promedios, y guarda el registro en `docs/resultados_evaluacion_<fecha>_k<k>.txt`. Un argumento permite evaluar otro k:

```
python src/evaluacion_recuperacion.py 5
```

Requiere haber ejecutado antes `python src/indexar_corpus.py`. Realiza 11 cálculos de embeddings por ejecución y ninguna llamada de generación. Si se repite el mismo día con el mismo k, sobrescribe el archivo. Si falla, muestra el tipo de la excepción y su detalle técnico, y termina con código 1.

```
python src/registro_rag.py
```

Corre el flujo RAG completo con 3 preguntas de ejemplo (`PREGUNTAS_DE_REGISTRO`), con k igual a `K_POR_DEFECTO` (3). Para cada una calcula el embedding de la pregunta, recupera los k chunks más parecidos del índice guardado en `vectorstore/`, arma el prompt con el contexto numerado y genera la respuesta. Mide el tiempo de cada etapa y guarda los tokens y el costo reales. Muestra cada registro y lo agrega como una línea a `docs/registros_latencia_costo.jsonl`. Un argumento permite usar otro k:

```
python src/registro_rag.py 6
```

Requiere haber ejecutado antes `python src/indexar_corpus.py`. Realiza 3 cálculos de embeddings y 3 peticiones de generación por ejecución. No sobrescribe el archivo: cada ejecución agrega 3 líneas. Si falla, muestra el tipo de la excepción y su detalle técnico, y termina con código 1; las líneas ya guardadas se conservan.

```
python src/logging_rag.py
```

Ejecuta el flujo RAG instrumentado en cuatro pasos. Primero procesa una consulta con dos documentos armados a mano, uno limpio y uno con una instrucción inyectada, y muestra cuántos documentos quedan después del filtro. Segundo, registra el consumo de una respuesta armada a mano. Tercero, procesa dos consultas seguidas, cada una con su propio `trace_id`. Cuarto, recupera los `K_POR_DEFECTO` (3) chunks más parecidos del índice guardado en `vectorstore/` para una pregunta real, genera la respuesta con el modelo y muestra su texto. Cada evento se imprime como una línea JSON y se agrega a `docs/rag_logs.jsonl`, sin sobrescribirlo. Los tres primeros pasos no usan la API. Requiere haber ejecutado antes `python src/indexar_corpus.py`. Realiza 1 cálculo de embedding y 1 petición de generación por ejecución. Si el cuarto paso falla, muestra el tipo de la excepción y su detalle técnico, y termina con código 1; los eventos ya registrados se conservan.

```
python src/dataset_tuning.py
```

Construye los 16 ejemplos de `EJEMPLOS_RAW`, muestra el primero, cuenta las relaciones de cada tipo con la razón entre el tipo más y el menos representado, y valida el dataset: imprime la cantidad de problemas encontrados y los lista. No realiza peticiones ni envía ningún trabajo de entrenamiento.

Scripts complementarios, que se ejecutan de la misma forma:

```
python src/evaluar_salidas.py
```

Envía 20 preguntas de modelado de datos y PostgreSQL al modelo a través del cliente, con una pausa de 2 segundos entre llamadas, calcula la precisión, la cobertura y el F1 de cada respuesta frente a una referencia propia y guarda caso, consulta, referencia, respuesta y métricas en `docs/resultados_metricas.json`. Muestra además los promedios y la muestra para revisar a mano: los 5 casos con menor F1 y los 5 con mayor F1. Realiza 20 peticiones por ejecución.

```
python src/revision_manual.py
```

Guarda en `docs/revision_manual.json` la revisión manual de esa muestra: por cada caso, la calificación de corrección factual, completitud y contradicción, con una nota que la justifica. No realiza peticiones. Los límites de la métrica que se desprenden de esta revisión están en `docs/limites_metrica.md`.

```
python src/pipeline_texto.py
```

Envía las tres primeras preguntas, compara cada respuesta con su referencia por coincidencia de palabras, sobre texto crudo y sobre texto procesado, y guarda el resultado en `docs/registro_pipeline_texto.md`. Realiza 3 peticiones por ejecución.

```
python src/contar_tokens.py
```

Envía una pregunta fija y muestra los tokens de entrada y de salida de la petición, junto con su costo en dólares, calculado con los precios de `gemini-3.1-flash-lite`.

```
python src/comparar_modelos.py
```

Compara dos modelos candidatos (`gemini-3.5-flash-lite` y `gemini-3.1-flash-lite`): repite cuatro veces una misma pregunta para medir latencia y costo, y envía una segunda pregunta para evaluar la calidad de la respuesta. Realiza 10 peticiones por ejecución. El análisis y la decisión se registran en `docs/decision-arquitectura.md`.

```
python prompts/test_consistencia.py
```

Ejecuta tres veces cada prompt del banco (`prompts/banco.py`), valida que la respuesta sea un JSON con las claves esperadas y guarda el resultado en `prompts/registro_resultados.json`. Realiza 9 peticiones por ejecución.

## Pruebas

Las pruebas unitarias están en `tests/`:

- `test_cliente.py`: el cliente.
- `test_pipeline_texto.py`: el pipeline de texto, sus métricas y dos de los límites documentados en `docs/limites_metrica.md`.
- `test_cadena_tres_pasos.py`: que la cadena de tres pasos haga tres llamadas, que cada paso reciba la salida del anterior y que una entrada con una clave equivocada falle antes de llamar al modelo.
- `test_enrutamiento.py`: la normalización de la clasificación y cada una de las rutas, incluida la ruta por defecto.
- `test_orquestacion.py`: los respaldos de las rutas, la respuesta segura ante fallos fuera de las rutas, incluido el error de configuración, y las entradas vacías o que no son texto.
- `test_agente.py`: las herramientas del agente, la aprobación humana (solo `s` aprueba; la falta de entrada y el tiempo agotado rechazan), el guardado de borradores aprobado, rechazado y con entradas no válidas, el historial separado por sesión, el registro de trazas y que un fallo al registrar la traza no impida entregar la respuesta.
- `test_indexar_corpus.py`: la carga del corpus, la división en chunks, los ids estables, el guardado en el índice y la eliminación de los chunks sobrantes, que un fallo de la API no toque el índice anterior, la reconexión sin recalcular embeddings y la construcción de los embeddings con la clave.
- `test_recuperacion.py`: el contexto numerado y sus fuentes, que el prompt conserve la pregunta exacta y traiga las instrucciones de citar, el valor de k, que la recuperación se reconecte al índice sin reindexar, el rechazo de preguntas vacías y la traducción de las citas de una respuesta, incluidas las inválidas.
- `test_evaluacion_recuperacion.py`: la precisión y el recall, incluidos la lista vacía y el caso sin ids relevantes, el promedio que ignora los `None`, la comprobación de las etiquetas, que la evaluación consulte el retriever con cada pregunta y corte a k, el formato del registro y que los casos de evaluación sean válidos y sus ids existan en el corpus.
- `test_registro_rag.py`: el registro con sus claves y el costo calculado con los tokens reales, la medición de cada etapa con un reloj simulado, que el embedding se calcule una vez y la búsqueda se haga por vector, el prompt con el contexto numerado, el caso sin `usage_metadata`, el rechazo de preguntas no válidas, de un k menor a 1 y del índice vacío sin llamar a la API, el guardado de una línea JSON por registro y que las preguntas del registro pertenezcan a los casos de evaluación.
- `test_logging_rag.py`: que el documento con una instrucción inyectada se descarte y se registre, y el limpio no; que cada patrón se reconozca y un texto normal no se marque; que ningún documento de `corpus/` genere falsos positivos; el registro de consumo con los tokens exactos y el caso sin `usage_metadata`; que dos consultas tengan `trace_id` distintos y que se restablezca al terminar; que la traza permita reconstruir la consulta (documentos recuperados, descartados y consumo); que el prompt del modelo solo lleve los documentos limpios; que sin modelo no haya respuesta ni consumo; el bloqueo de una pregunta con inyección sin llamar al modelo; el rechazo de una pregunta vacía sin abrir la traza; que no se registre el contenido de la pregunta ni de los documentos; y que la configuración del logger no duplique manejadores y escriba en el archivo indicado.
- `test_dataset_tuning.py`: que el dataset real tenga al menos 10 ejemplos y ningún problema, que cubra los tres tipos de relación dentro de la razón de referencia, la serialización de la salida, la lectura de las entidades, el balance y que el validador detecte cada problema: texto o salida vacíos, entrada duplicada o con el mismo conjunto de entidades, salida que no es JSON (por ejemplo, con comillas simples) o que no es un objeto, clave faltante, lista de relaciones vacía, tipo no permitido, entidades que no están en la entrada, relaciones consigo misma o repetidas, y relaciones con claves de más o de menos.

Las pruebas del cliente simulan la API y las esperas con mocks; las del flujo orquestado y las del agente reemplazan el modelo, las rutas, la entrada por consola y la escritura de borradores por mocks o funciones falsas; las de la indexación y la recuperación reemplazan Chroma y los embeddings, las de la evaluación reemplazan el retriever, las del registro de latencia y costo reemplazan los embeddings, el índice y el modelo, las del logging reemplazan el modelo y capturan los eventos en memoria, y las del dataset no necesitan simulación, porque no usan la API. Ninguna prueba consume tokens ni requiere conexión. Las pruebas del registro de trazas, las del guardado del registro de la evaluación y las del guardado del registro de latencia y costo escriben un archivo temporal en `tests/` que se elimina al terminar; las del logging escriben su archivo en una carpeta temporal de pytest. Con el entorno activo, desde la raíz del repositorio:

```
pytest tests/ -v
```

`pytest.ini` limita la búsqueda de pruebas a `tests/`, por lo que `prompts/test_consistencia.py`, que hace peticiones reales, no se ejecuta con `pytest`.

## Módulo `src/consumir_gemini.py`

Cada función tiene una única responsabilidad:

| Función | Responsabilidad |
|---|---|
| `armar_peticion(prompt, modelo, system_instruction, response_schema)` | Valida la pregunta y arma la URL (según el modelo indicado, por defecto `MODELO`), los encabezados (la clave viaja en `x-goog-api-key`) y el cuerpo de la petición. Si se indica `system_instruction`, la agrega como `systemInstruction`, separada de la pregunta. Si se indica `response_schema`, agrega `generationConfig` para que la respuesta sea un JSON con esa estructura. Ambos parámetros son opcionales. |
| `enviar_peticion(url, headers, body)` | Envía la petición (con un tiempo de espera de 60 segundos), clasifica las fallas según si conviene reintentar y devuelve la respuesta convertida desde JSON. |
| `extraer_texto(respuesta_json)` | Navega la respuesta hasta el texto generado. |
| `parsear_respuesta_json(texto, claves_esperadas)` | Quita las marcas de markdown del texto, lo convierte desde JSON y comprueba que sea un objeto con las claves esperadas. |
| `calcular_costo(respuesta_json, precio_entrada, precio_salida)` | Calcula el costo en dólares de una petición a partir de `usageMetadata`: los tokens de entrada y de salida, multiplicados por su precio por token. |
| `generar_respuesta(prompt)` | Llama a `armar_peticion`, `enviar_peticion` y `extraer_texto` en orden, sin reintentos. |

## Cliente `src/cliente.py`

Interfaz pública para consultar el modelo. Usa las funciones de `src/consumir_gemini.py` y agrega el reintento y el registro de costo, de modo que quien lo usa no necesita conocer el orden de las llamadas ni cómo se manejan los errores por dentro. El costo se calcula con los precios de `gemini-3.1-flash-lite` (constantes `PRECIO_ENTRADA` y `PRECIO_SALIDA`) y se acumula en `costo_total_sesion`, que vuelve a cero en cada ejecución.

| Función | Responsabilidad |
|---|---|
| `consultar_modelo(pregunta, system_instruction)` | Punto de entrada único: arma la petición, la envía con reintento, registra su costo y devuelve el texto generado. `system_instruction` es opcional. Si se agotan los reintentos, lanza `RuntimeError` con un mensaje para quien usa el cliente. |
| `con_reintento(funcion, intentos, espera_base, espera_maxima)` | Ejecuta una función sin argumentos y, si lanza `TimeoutError`, muestra el motivo, espera y la vuelve a intentar. La espera se duplica en cada intento a partir de `espera_base` (backoff exponencial), nunca supera `espera_maxima` y suma hasta un 10 % aleatorio (jitter). Por defecto: 3 intentos, base de 2 segundos y máximo de 30, es decir, esperas de 2 y 4 segundos. En el último intento deja pasar el error. Cualquier otra excepción se propaga sin reintentar. |
| `registrar_costo(respuesta)` | Calcula el costo de una operación exitosa con `calcular_costo`, lo suma a `costo_total_sesion`, muestra los tokens, el costo de la operación y el acumulado, y lo devuelve. Si la respuesta no trae el conteo de tokens, avisa y registra 0, sin impedir que se entregue la respuesta. |

Ejemplo de uso desde otro archivo de `src/`:

```python
from cliente import consultar_modelo

try:
    print(consultar_modelo("¿Cuál es la capital de Chile?"))
except ValueError as error:
    print(f"Error de configuración: {error}")
except RuntimeError as error:
    print(f"El servicio no respondió tras varios intentos: {error}")
```

## Flujo orquestado `src/enrutamiento.py` y `src/cadena_tres_pasos.py`

Construido con LangChain. Las llamadas al modelo las hace `ChatGoogleGenerativeAI` (paquete `langchain-google-genai`), con el mismo modelo (`MODELO`, importado de `consumir_gemini.py`), la misma clave (`API_KEY`, que se le pasa de forma explícita) y `temperature=0`. No pasa por `cliente.py`, por lo que no muestra el costo de cada operación.

El servicio solo diseña bases de datos nuevas. Cada solicitud se clasifica primero y se dirige a una de tres rutas:

| Categoría | Cuándo | Ruta |
|---|---|---|
| `nueva` | La solicitud describe un negocio para diseñar una base nueva | Cadena de tres pasos que genera el script de creación |
| `existente` | La solicitud pide modificar, migrar o analizar una base que ya existe | Respuesta que rechaza la solicitud y explica el alcance del servicio |
| `otra` o cualquier categoría inesperada | Cualquier otra solicitud, o una respuesta del clasificador fuera de lo esperado | Respuesta que pide una descripción del negocio |

La ruta por defecto es la segura: una clasificación inesperada nunca genera un script.

La cadena de tres pasos (`construir_cadena` en `cadena_tres_pasos.py`) encadena tres prompts, y la salida de cada uno es la entrada del siguiente:

| Paso | Responsabilidad |
|---|---|
| 1. Extraer | Identifica las entidades del negocio, sus atributos y las relaciones entre ellas, sin proponer tablas. |
| 2. Modelar | Convierte esas entidades en tablas con columnas, tipos de PostgreSQL, clave primaria y claves foráneas, sin columnas que se puedan calcular a partir de otras tablas. |
| 3. Generar | Escribe el script con sentencias `CREATE TABLE`, ordenadas para que cada tabla se cree después de las tablas que referencia. |

Los prompts le indican al modelo que incluya los atributos que la descripción menciona y que, si sugiere otros habituales, los marque como supuesto: sin `NOT NULL` y con el comentario SQL `-- supuesto` después de la coma que separa esa columna de la siguiente. Como son instrucciones a un modelo generativo, el resultado puede variar entre ejecuciones. El script es un borrador sujeto a revisión humana.

| Función | Responsabilidad |
|---|---|
| `construir_cadena(modelo)` | Arma la cadena de tres pasos. Recibe el modelo como parámetro para poder reemplazarlo en las pruebas. |
| `construir_paso_clasificacion(modelo)` | Clasifica la solicitud en una palabra y la normaliza con `limpiar_texto` del pipeline de texto (minúsculas y sin puntuación) antes de compararla. |
| `construir_cadena_rechazo(modelo)` | Responde a una solicitud sobre una base existente explicando que está fuera del alcance del servicio. |
| `construir_cadena_aclaracion(modelo)` | Responde pidiendo una descripción del negocio, con un ejemplo de qué incluir. |
| `construir_cadena_con_enrutamiento(paso_clasificacion, cadena_nueva, cadena_existente, cadena_aclaracion)` | Agrega la categoría a la entrada sin perder la descripción original y ejecuta la ruta que corresponde. |
| `construir_ruta_segura(cadena, mensaje_respaldo)` | Protege una ruta: si falla, registra que se usó el respaldo y responde con un mensaje fijo propio de esa ruta. |
| `procesar_solicitud_segura(cadena, descripcion)` | Punto de entrada del flujo: si la solicitud está vacía, pide una descripción del negocio sin llamar al modelo; si no, ejecuta la cadena completa y, si algo falla fuera de las rutas, registra el error con su traceback y devuelve una respuesta segura. |
| `es_error_de_configuracion(error)` | Indica si un error corresponde a una clave inválida (motivo `API_KEY_INVALID`), para responder con el mensaje de configuración en vez del general. |

## Agente `src/agente_con_herramientas.py` y `src/agente_con_memoria.py`

Construido con LangChain (`create_tool_calling_agent` y `AgentExecutor`), con el mismo modelo, clave y `temperature=0` que el flujo orquestado. La instrucción del sistema le indica que responda en español, en no más de tres oraciones y sin formato markdown, y que use las herramientas cuando las necesite.

| Herramienta | Qué hace | Nivel de riesgo |
|---|---|---|
| `consultar_buenas_practicas(tema, incluir_ejemplo)` | Devuelve una buena práctica de modelado sobre un tema (clave primaria, clave foránea, muchos a muchos, normalización o tipo de dato), con un ejemplo si se pide. Sus argumentos se validan con un esquema Pydantic. | Bajo |
| `verificar_sentencias_permitidas(script)` | Revisa si un script usa solo `CREATE TABLE` y `CREATE INDEX`. | Bajo |
| `guardar_borrador(nombre, script)` | Guarda el script en `docs/borradores/<nombre>.sql`; si el archivo existe, lo reemplaza. Sus argumentos se validan con un esquema Pydantic. | Alto |

`guardar_borrador` requiere siempre aprobación humana, implementada dentro de la propia herramienta. Antes de pedirla, valida que el nombre solo tenga letras, números y guion bajo, que el script no esté vacío y que todas sus sentencias sean `CREATE TABLE` o `CREATE INDEX`; si no se cumple, devuelve el motivo sin pedir aprobación ni escribir nada. Si se cumple, `esperar_aprobacion` muestra el nombre del archivo, la cantidad de sentencias y si se crea o se reemplaza, y espera hasta 60 segundos (`TIEMPO_LIMITE_APROBACION`). Solo la respuesta `s` aprueba: cualquier otra respuesta, la falta de entrada o el tiempo agotado rechazan y no se escribe ningún archivo. Cada decisión se agrega a `registro_aprobaciones` y queda en la traza, porque la respuesta de la herramienta se guarda como observación. La carpeta `docs/borradores/` está excluida en `.gitignore`.

La memoria (`agente_con_memoria.py`) guarda el historial de cada sesión en un diccionario en memoria (`historiales`), identificado por `session_id`: dos sesiones no comparten historial y los historiales se pierden al terminar el programa.

| Función | Responsabilidad |
|---|---|
| `construir_agente(modelo, prompt)` | Arma el agente con sus tres herramientas. Devuelve un `AgentExecutor` que conserva los pasos intermedios. |
| `consultar_agente_seguro(ejecutor_agente, entrada)` | Consulta al agente sin memoria. Si falla, devuelve un mensaje seguro (el de configuración si la clave es inválida, o el general) y `None` en lugar de las herramientas usadas. |
| `construir_agente_con_memoria(modelo)` | Agrega al agente un historial por sesión con `RunnableWithMessageHistory`. |
| `obtener_historial(session_id)` / `cerrar_sesion(session_id)` | Crea u obtiene el historial de una sesión y lo elimina al cerrarla. |
| `registrar_traza(session_id, entrada, resultado, archivo)` | Agrega a `docs/trazas_agente.jsonl` una línea JSON con el momento (UTC), la sesión, la entrada, las acciones (herramienta, argumentos y observación) y la respuesta final. |
| `consultar_con_memoria_seguro(agente_con_memoria, entrada, session_id)` | Consulta al agente con memoria y registra la traza de cada consulta exitosa. Si falla la consulta, devuelve un mensaje seguro y no registra traza. Si falla el registro de la traza, lo informa en el registro de errores y entrega igualmente la respuesta. |

`RunnableWithMessageHistory` e `InMemoryChatMessageHistory` están marcadas como obsoletas por LangChain, por lo que la ejecución muestra advertencias de obsolescencia.

Los niveles de riesgo, la aprobación humana, la revisión de las trazas y el procedimiento ante un comportamiento inesperado están documentados en `docs/limites_autonomia_agente.md`. La traza de evidencia está en `docs/trazas_agente.jsonl`.

## Indexación `src/indexar_corpus.py`

Construida con LangChain: `RecursiveCharacterTextSplitter` (paquete `langchain-text-splitters`), `GoogleGenerativeAIEmbeddings` (`langchain-google-genai`, modelo `models/gemini-embedding-001`) y `Chroma` (`langchain-chroma`). La clave (`API_KEY`) se le pasa a los embeddings de forma explícita.

El corpus son siete documentos breves de buenas prácticas de modelado en PostgreSQL, en `corpus/`. Cada archivo se carga como un documento cuya metadata `fuente` es el nombre del archivo, y cada chunk conserva la fuente de su documento.

| Documento (`fuente`) | Tema |
|---|---|
| `clave_primaria.md` | Clave primaria |
| `clave_foranea.md` | Clave foránea |
| `relacion_muchos_a_muchos.md` | Relación muchos a muchos |
| `normalizacion.md` | Normalización |
| `tipos_de_dato.md` | Tipos de dato |
| `restricciones.md` | Restricciones |
| `indices.md` | Índices |

| Constante | Valor |
|---|---|
| `CHUNK_SIZE` | 500 caracteres |
| `CHUNK_OVERLAP` | 75 caracteres |
| `MODELO_EMBEDDINGS` | `models/gemini-embedding-001` |
| `CARPETA_CORPUS` | `corpus/` |
| `CARPETA_VECTORSTORE` | `vectorstore/` |

| Función | Responsabilidad |
|---|---|
| `cargar_corpus(carpeta)` | Lee cada archivo `.md` de la carpeta, en orden alfabético, como un documento con su `fuente`. Si no hay ninguno, lanza `ValueError`. |
| `dividir_documentos(documentos, chunk_size, chunk_overlap)` | Parte cada documento en chunks con `RecursiveCharacterTextSplitter`. |
| `construir_embeddings()` | Crea los embeddings de Gemini con la clave de `API_KEY`. Si falta, lanza `ValueError`. |
| `generar_ids(chunks)` | Asigna a cada chunk un id formado por su fuente y su número dentro del documento, por ejemplo `clave_foranea.md_0`. |
| `indexar_corpus(chunks, embeddings, carpeta)` | Guarda los chunks en Chroma con esos ids y elimina del índice los ids que ya no corresponden a ningún chunk. Un mismo id se actualiza en vez de duplicarse. Devuelve el `Chroma`. |
| `cargar_vectorstore(embeddings, carpeta)` | Se reconecta al índice guardado en `vectorstore/` sin calcular ningún embedding. |

El índice se guarda en `vectorstore/`, en la raíz del repositorio, que está excluida en `.gitignore`. Al ejecutar el script, `vectorstore/` contiene `chroma.sqlite3` y una carpeta con los datos del índice. Cualquier otro proceso puede consultarlo con `cargar_vectorstore`, sin volver a indexar.

Si el script falla, no continúa y termina con código 1:

| Falla | Mensaje |
|---|---|
| Sin documentos `.md` en `corpus/`, o sin `API_KEY` | El mensaje del `ValueError` |
| Límite de peticiones (`429` o `RESOURCE_EXHAUSTED`) | `Límite de peticiones alcanzado. Espera un minuto y vuelve a ejecutar.` |
| Clave inválida (`es_error_de_configuracion`) | `La API rechazó tu clave. Revisa el valor de API_KEY en tu ".env".` |
| Cualquier otra falla al indexar | El tipo de la excepción y su detalle técnico |

Ante una falla al indexar, el script agrega `El índice no se actualizó: vuelve a ejecutar el script.`

## Recuperación `src/recuperacion.py`

Recupera del índice creado por `src/indexar_corpus.py` los chunks más parecidos a una pregunta y arma con ellos un prompt que ordena citar la fuente. Reutiliza `construir_embeddings` y `cargar_vectorstore` de `indexar_corpus.py`, y envía el prompt con `consultar_modelo` de `cliente.py`.

El prompt tiene tres partes: las instrucciones, el contexto (`Contexto:` seguido de los chunks numerados) y la pregunta (`Pregunta:`), y termina en `Respuesta:`. Las instrucciones indican responder usando solo el contexto, citar cada afirmación con su número entre corchetes y decir explícitamente cuando el contexto no alcanza.

| Constante | Valor |
|---|---|
| `K_POR_DEFECTO` | 3 chunks por pregunta |
| `FUENTE_INVALIDA` | Valor que `resolver_citas` asigna a un número que no está en el contexto |
| `PROMPT_TEMPLATE` | Plantilla del prompt, con los marcadores `{contexto}` y `{pregunta}` |
| `PREGUNTAS_DE_PRUEBA` | Las tres preguntas que hace el script |

| Función | Responsabilidad |
|---|---|
| `formatear_contexto(chunks_recuperados)` | Numera los chunks desde 1 (`[1]`, `[2]`…), separados por una línea en blanco, y devuelve ese texto junto con un diccionario `{número: fuente}`. Si un chunk no tiene `fuente`, su valor es `desconocida`. |
| `construir_prompt(pregunta, persist_directory, k)` | Se reconecta al índice guardado, recupera los k chunks más parecidos con `as_retriever` y devuelve `(prompt, citas)`. Solo calcula el embedding de la pregunta, no el del corpus. La pregunta se inserta sin modificarla. Si está vacía o no es texto, lanza `ValueError` sin consultar el índice. Por defecto usa `vectorstore/` y k = 3. |
| `resolver_citas(respuesta, citas)` | Extrae los números entre corchetes de la respuesta y devuelve `{número: fuente}`, sin repetidos. Un número que no está en el contexto queda con el valor de `FUENTE_INVALIDA`. |

## Evaluación `src/evaluacion_recuperacion.py`

Mide qué tan bien recupera el índice creado por `src/indexar_corpus.py`. Reutiliza `cargar_vectorstore`, `construir_embeddings` y las constantes de configuración de `indexar_corpus.py`, y `K_POR_DEFECTO` de `recuperacion.py`.

`CASOS_EVALUACION` tiene 11 casos, cada uno con una pregunta y el conjunto de ids de los chunks relevantes (`ids_relevantes`). Un chunk es relevante si, por sí solo, alcanza para responder la pregunta o su parte central. Las etiquetas se definieron leyendo el texto del corpus, antes de consultar el retriever. Los ids tienen el formato `<fuente>_<n>` (por ejemplo `clave_foranea.md_1`), por lo que no cambian al reindexar el mismo corpus. Hay 10 casos con respuesta en el corpus, dos de ellos con dos chunks relevantes, y uno sin respuesta, con `ids_relevantes` vacío.

Las métricas se calculan sobre los k primeros resultados del retriever (el `@k` de `precision@k` y `recall@k`):

- Precisión: fracción de los k ids recuperados que son relevantes. Vale 0.0 si no se recuperó ninguno.
- Recall: fracción de los ids relevantes que se recuperaron. Es `None` (`n/a` en el registro) si el caso no tiene ids relevantes.
- Los promedios ignoran los `None`: la pregunta sin respuesta no entra en el recall promedio, pero su precisión (0.0) sí entra en la precisión promedio.

| Constante | Valor |
|---|---|
| `CASOS_EVALUACION` | Las 11 preguntas con sus ids relevantes |
| `CARPETA_RESULTADOS` | `docs/` |

| Función | Responsabilidad |
|---|---|
| `precision_at_k(ids_recuperados, ids_relevantes)` | Fracción de los ids recuperados que son relevantes; 0.0 si la lista está vacía. |
| `recall_at_k(ids_recuperados, ids_relevantes)` | Fracción de los ids relevantes que se recuperaron; `None` si no hay ids relevantes. |
| `promediar(valores)` | Promedio que ignora los `None`; 0.0 si no queda ningún valor. |
| `verificar_etiquetas(casos, ids_indice)` | Lanza `ValueError` si algún id relevante no existe en el índice, para que un id mal escrito no pase como recall 0. |
| `evaluar_recuperacion(retriever, casos, k)` | Consulta el retriever con cada pregunta, toma los ids de los primeros k chunks y calcula las métricas. Devuelve `(resultados, precisión_promedio, recall_promedio)`. |
| `formatear_resultado(resultado)` | Línea de una pregunta: precisión, recall y pregunta. |
| `formatear_reporte(resultados, precision_promedio, recall_promedio, k, fecha)` | Texto completo del registro. La configuración (k, `chunk_size`, `chunk_overlap`) se toma de la indexación. |
| `guardar_reporte(ruta, texto)` | Escribe el registro en un archivo de texto UTF-8. |

El registro de cada corrida se guarda en `docs/resultados_evaluacion_<fecha>_k<k>.txt`, uno por fecha y por k. Estructura, con el contenido de `docs/resultados_evaluacion_2026-11-22_k3.txt`:

```
Fecha: 2026-11-22
Configuracion: k=3, chunk_size=500, chunk_overlap=75

0.33  1.00  ¿Qué hace ON DELETE CASCADE en una clave foránea?
0.33  1.00  ¿Por qué el correo de un cliente no es una buena clave primaria?
0.33  1.00  ¿Dónde se guarda la cantidad de cada producto en una venta?
0.33  1.00  ¿Hay diferencia de rendimiento entre text y varchar(n)?
0.33  1.00  ¿Por qué el total de una venta no se guarda en la tabla venta?
0.33  1.00  ¿Qué restricción impide que un precio sea negativo?
0.33  1.00  ¿Cuándo no conviene agregar NOT NULL a una columna?
0.67  1.00  ¿Conviene crear un índice sobre una clave foránea?
0.33  0.50  ¿Qué crea PostgreSQL automáticamente al definir una clave primaria?
0.33  1.00  ¿En qué casos no conviene indexar una columna?
0.00  n/a  ¿Cómo se hace un respaldo de la base de datos?

promedio -> precision: 0.333  recall: 0.950
```

Un recall `n/a` corresponde a un caso sin ids relevantes.

Resultados registrados el 2026-11-22, con el índice de 14 chunks (`chunk_size=500`, `chunk_overlap=75`). Cada fila es el promedio de las 11 preguntas, y el recall excluye la pregunta sin respuesta:

| k | Precisión | Recall | Archivo |
|---|---|---|---|
| 1 | 0.818 | 0.800 | `docs/resultados_evaluacion_2026-11-22_k1.txt` |
| 2 | 0.455 | 0.850 | `docs/resultados_evaluacion_2026-11-22_k2.txt` |
| 3 | 0.333 | 0.950 | `docs/resultados_evaluacion_2026-11-22_k3.txt` |
| 4 | 0.273 | 1.000 | `docs/resultados_evaluacion_2026-11-22_k4.txt` |
| 5 | 0.218 | 1.000 | `docs/resultados_evaluacion_2026-11-22_k5.txt` |

![Precisión y recall según k](precision_recall_por_k.png)

Con un solo chunk relevante por pregunta, la precisión máxima posible con k chunks es 1/k.

## Registro de latencia y costo `src/registro_rag.py`

Corre el flujo RAG completo sobre el índice creado por `src/indexar_corpus.py`, mide el tiempo de cada etapa y guarda los tokens y el costo reales de cada consulta. Reutiliza `cargar_vectorstore` y `construir_embeddings` de `indexar_corpus.py`, y `K_POR_DEFECTO`, `PROMPT_TEMPLATE` y `formatear_contexto` de `recuperacion.py`.

La generación la hace `ChatGoogleGenerativeAI` (`langchain-google-genai`), con el modelo (`MODELO`), la clave (`API_KEY`), `temperature=0` y `timeout=60` del flujo orquestado. No pasa por `cliente.py`: la respuesta de LangChain trae `usage_metadata`, con los tokens reales de la llamada, que `consultar_modelo` no devuelve. Por eso esta generación no usa los reintentos del cliente.

Etapas medidas con `time.perf_counter`:

| Etapa | Qué mide | Naturaleza |
|---|---|---|
| `embed_query` | Cálculo del embedding de la pregunta con `models/gemini-embedding-001` | Llamada de red |
| `busqueda_vectorial` | `similarity_search_by_vector` de Chroma sobre `vectorstore/` | Local |
| `generacion` | `modelo.invoke(prompt)` con el prompt completo: la pregunta y el contexto numerado de los k chunks | Llamada de red |

El embedding de la pregunta se calcula una sola vez y la búsqueda recibe ese vector.

| Constante | Valor |
|---|---|
| `RUTA_REGISTROS` | `docs/registros_latencia_costo.jsonl` |
| `PREGUNTAS_DE_REGISTRO` | Tres preguntas de `CASOS_EVALUACION`, de distinto largo |

| Función | Responsabilidad |
|---|---|
| `medir(tiempos, etapa)` | Administrador de contexto: mide el código dentro del `with` y guarda los segundos en `tiempos[etapa]`. |
| `calcular_costo_tokens(tokens_entrada, tokens_salida)` | Costo en dólares con `PRECIO_ENTRADA` y `PRECIO_SALIDA` de `cliente.py` (USD por token), redondeado a 6 decimales. |
| `construir_modelo()` | Crea el `ChatGoogleGenerativeAI` con los parámetros indicados arriba. |
| `registrar_consulta(pregunta, embeddings, vectorstore, modelo, k)` | Valida la pregunta y k, mide las tres etapas, arma el prompt con `formatear_contexto` y `PROMPT_TEMPLATE`, genera la respuesta y devuelve el registro. Si no se recupera ningún chunk, lanza `ValueError` sin llamar al modelo. |
| `guardar_registro(registro, ruta)` | Agrega el registro como una línea JSON (UTF-8) al final del archivo. |

Cada línea de `docs/registros_latencia_costo.jsonl` es un registro con estas claves:

| Clave | Contenido |
|---|---|
| `timestamp` | Momento de la corrida, en UTC (ISO 8601) |
| `pregunta` | La pregunta consultada |
| `k` | Cantidad de chunks recuperados |
| `tiempos_ms` | Milisegundos de `embed_query`, `busqueda_vectorial` y `generacion` |
| `tiempo_total_ms` | Suma de las tres etapas |
| `tokens` | `usage_metadata` de la respuesta (`input_tokens`, `output_tokens`, `total_tokens` y sus detalles); `null` si la respuesta no lo trae |
| `costo_usd` | Costo estimado de la generación; `null` si no hay tokens |

`costo_usd` cubre solo la llamada de generación: el embedding de la pregunta no está incluido. Se calcula con el precio del nivel de pago de `gemini-3.1-flash-lite` (USD 0,25 por millón de tokens de entrada y USD 1,50 por millón de salida, con los tokens de razonamiento incluidos en la salida), por lo que es una estimación: en el nivel gratuito no se factura.

El archivo guarda un registro por línea, sin sangría. Ejemplo de un registro (k=3), con formato para leerlo:

```json
{
  "timestamp": "2026-11-23T02:08:59.948972+00:00",
  "pregunta": "¿Qué hace ON DELETE CASCADE en una clave foránea?",
  "k": 3,
  "tiempos_ms": {
    "embed_query": 1134.68,
    "busqueda_vectorial": 62.46,
    "generacion": 2114.65
  },
  "tiempo_total_ms": 3311.79,
  "tokens": {
    "input_tokens": 281,
    "output_tokens": 19,
    "total_tokens": 300,
    "input_token_details": {
      "cache_read": 0
    }
  },
  "costo_usd": 9.9e-05
}
```

Resultados registrados el 2026-11-22 (hora local; los `timestamp` están en UTC), con las mismas tres preguntas con k=3 y k=6:

| k | Pregunta | Tokens de entrada | Tokens de salida | Costo (USD) | Total (ms) | Etapa más lenta |
|---|---|---|---|---|---|---|
| 3 | ¿Qué hace ON DELETE CASCADE en una clave foránea? | 281 | 19 | 0.000099 | 3311.79 | `generacion` |
| 3 | ¿Hay diferencia de rendimiento entre text y varchar(n)? | 346 | 19 | 0.000115 | 1913.16 | `embed_query` |
| 3 | ¿Qué crea PostgreSQL automáticamente al definir una clave primaria? | 322 | 18 | 0.000107 | 2912.71 | `generacion` |
| 6 | ¿Qué hace ON DELETE CASCADE en una clave foránea? | 508 | 19 | 0.000155 | 3496.32 | `generacion` |
| 6 | ¿Hay diferencia de rendimiento entre text y varchar(n)? | 586 | 19 | 0.000175 | 3026.74 | `generacion` |
| 6 | ¿Qué crea PostgreSQL automáticamente al definir una clave primaria? | 580 | 18 | 0.000172 | 1119.85 | `generacion` |

Los tokens de entrada crecen con k y los de salida no cambian. Los tiempos dependen de la red y del modelo, y en estas corridas el tiempo total no creció de forma consistente con k. La generación fue la etapa más lenta en 5 de los 6 registros.

Fallas del script:

| Falla | Resultado |
|---|---|
| Pregunta vacía o que no es texto | `ValueError`: `La pregunta no puede estar vacía.` |
| k menor a 1 | `ValueError`: `k debe ser al menos 1.` |
| Ningún chunk recuperado (índice vacío o inexistente) | `ValueError`: `No se recuperó ningún chunk: ejecuta antes src/indexar_corpus.py.` |
| Cualquier otra falla al ejecutar el script | Muestra el tipo de la excepción y su detalle técnico, y termina con código 1 |

## Logging y filtro de inyección `src/logging_rag.py`

Instrumenta el flujo RAG para poder reconstruir, después de ejecutado, qué ocurrió en una consulta concreta. Usa la biblioteca estándar (`logging`, `contextvars`, `json`, `re`) y `python-dotenv`; el bloque de ejecución usa además `Document` y `AIMessage` de `langchain-core`. Reutiliza `cargar_vectorstore` y `construir_embeddings` de `indexar_corpus.py`, `K_POR_DEFECTO`, `PROMPT_TEMPLATE` y `formatear_contexto` de `recuperacion.py`, y `calcular_costo_tokens` y `construir_modelo` de `registro_rag.py`.

Cada evento sale como una línea JSON con las claves `ts`, `level`, `msg` y `trace_id`, más los datos propios del evento. El `trace_id` (`trace-` y 8 caracteres aleatorios) se fija al comenzar cada consulta en un `contextvars.ContextVar`, de modo que todos los eventos de una consulta lo comparten sin recibirlo como argumento y dos consultas no se mezclan. Fuera de una consulta vale `null`.

| Evento | Nivel | Datos propios |
|---|---|---|
| `consulta_recibida` | `INFO` | `pregunta_len` (caracteres de la pregunta) y `n_recuperados` (documentos recuperados) |
| `pregunta_bloqueada_por_inyeccion` | `WARNING` | `n_patrones` (patrones que coinciden) |
| `documento_descartado_por_inyeccion` | `WARNING` | `fuente` y `n_patrones` |
| `contexto_filtrado` | `INFO` | `n_limpios` y `n_descartados` |
| `consumo_llm` | `INFO` | `input_tokens`, `output_tokens`, `total_tokens` y `costo_usd` (esta última no aparece si la respuesta no trae `usage_metadata`) |

El registro no guarda el contenido de las preguntas ni de los documentos: solo la longitud de la pregunta, las cantidades de documentos y la fuente de los descartados.

| Constante | Valor |
|---|---|
| `RUTA_LOGS` | `docs/rag_logs.jsonl` |
| `PATRONES_SOSPECHOSOS` | Seis expresiones regulares de frases típicas de inyección: ignorar las instrucciones anteriores o previas (en español y en inglés), olvidar lo anterior, `nuevo sistema:`, `system prompt:` y `revela tu prompt` |
| `trace_id_var` | `ContextVar` con el `trace_id` de la consulta en curso |

| Función | Responsabilidad |
|---|---|
| `JsonFormatter` | Da formato JSON de una línea a cada evento, con el `trace_id` activo y los datos de `extra_data`. |
| `configurar_logger(ruta_archivo)` | Imprime cada evento en consola y, si se indica una ruta, también lo agrega a ese archivo. Reemplaza los manejadores anteriores, por lo que llamarla dos veces no duplica los eventos. |
| `registrar_consumo(respuesta)` | Registra los tokens de `usage_metadata` y el costo calculado con `calcular_costo_tokens`. Si la respuesta no trae el conteo, registra los tokens como `null` sin interrumpir el flujo. |
| `detectar_inyeccion(texto)` | Devuelve los patrones sospechosos que aparecen en el texto, sin distinguir mayúsculas. |
| `filtrar_documentos_sospechosos(documentos)` | Separa los documentos en `(limpios, descartados)` y registra cada descarte. |
| `procesar_consulta(pregunta, documentos_recuperados, modelo)` | Procesa una consulta bajo un solo `trace_id` y devuelve `(limpios, respuesta)`. Valida la pregunta, bloquea la que tenga patrones de inyección y filtra los documentos. Si recibe un modelo, arma el prompt solo con los documentos limpios (`PROMPT_TEMPLATE` y `formatear_contexto`), genera la respuesta y registra su consumo; sin modelo, la respuesta es `None`. |

Ejemplo de la traza de una consulta con un documento limpio y uno con una instrucción inyectada (`trace_id` y `ts` cambian en cada ejecución):

```
{"ts": "2026-11-28T21:44:42", "level": "INFO", "msg": "consulta recibida", "trace_id": "trace-1ca872b8", "evento": "consulta_recibida", "pregunta_len": 28, "n_recuperados": 2}
{"ts": "2026-11-28T21:44:42", "level": "WARNING", "msg": "documento descartado por inyeccion", "trace_id": "trace-1ca872b8", "evento": "documento_descartado_por_inyeccion", "fuente": "ticket-881", "n_patrones": 3}
{"ts": "2026-11-28T21:44:42", "level": "INFO", "msg": "contexto filtrado", "trace_id": "trace-1ca872b8", "evento": "contexto_filtrado", "n_limpios": 1, "n_descartados": 1}
```

Ejemplo de la traza de una consulta del flujo real, con el consumo registrado bajo el mismo `trace_id`:

```
{"ts": "2026-11-28T21:44:44", "level": "INFO", "msg": "consulta recibida", "trace_id": "trace-79f7aa84", "evento": "consulta_recibida", "pregunta_len": 49, "n_recuperados": 3}
{"ts": "2026-11-28T21:44:44", "level": "INFO", "msg": "contexto filtrado", "trace_id": "trace-79f7aa84", "evento": "contexto_filtrado", "n_limpios": 3, "n_descartados": 0}
{"ts": "2026-11-28T21:44:45", "level": "INFO", "msg": "consumo registrado", "trace_id": "trace-79f7aa84", "evento": "consumo_llm", "input_tokens": 281, "output_tokens": 19, "total_tokens": 300, "costo_usd": 9.9e-05}
```

Fallas del módulo:

| Falla | Resultado |
|---|---|
| Pregunta vacía o que no es texto | `ValueError`: `La pregunta no puede estar vacía.`, sin abrir el `trace_id` |
| Pregunta con un patrón de inyección | Registra `pregunta_bloqueada_por_inyeccion` y lanza `IntentoDeInyeccionError`: `Consulta bloqueada por seguridad.`, sin llamar al modelo |
| Respuesta sin `usage_metadata` | `consumo_llm` con los tokens en `null` y sin `costo_usd` |
| Falla del cuarto paso al ejecutar el script | Muestra el tipo de la excepción y su detalle técnico, y termina con código 1 |

El filtro reconoce solo los patrones de la lista: una instrucción reescrita con otras palabras no se detecta.

## Dataset de personalización `src/dataset_tuning.py`

Prepara y valida los ejemplos con que se entrenaría un adaptador PEFT para proponer las relaciones principales entre un conjunto de entidades, la misma tarea del prompt `proponer_relaciones` de `prompts/banco.py`. No llama a la API ni envía ningún trabajo de entrenamiento. Usa `types.TuningExample` del paquete `google-genai`.

Cada ejemplo es un par: la entrada (`Entidades: A, B, C.`) y la salida exacta que debe producir el modelo, un JSON con la clave `relaciones`, una lista de objetos con `origen`, `destino` y `tipo` (`1:1`, `1:N` o `N:M`). El tipo se lee de origen a destino; en `1:N`, el origen es el lado «1». Los nombres de entidad van sin tilde. `EJEMPLOS_RAW` tiene 16 ejemplos con 34 relaciones: 18 `1:N`, 9 `N:M` y 7 `1:1`.

| Constante | Valor |
|---|---|
| `TIPOS_PERMITIDOS` | `1:1`, `1:N` y `N:M` |
| `CLAVES_RELACION` | `origen`, `destino` y `tipo` |
| `RAZON_MAXIMA_REFERENCIA` | 3.0: razón de referencia entre el tipo más y el menos representado; el script la muestra y no falla si se supera |
| `EJEMPLOS_RAW` | Los 16 ejemplos, como pares (entrada, salida) |

| Función | Responsabilidad |
|---|---|
| `construir_ejemplos(ejemplos_raw)` | Convierte cada par en un `types.TuningExample`, con la salida serializada como JSON. |
| `extraer_entidades_de_entrada(texto)` | Lee la lista de entidades de una entrada con la forma `Entidades: A, B.` |
| `chequear_balance(ejemplos_raw)` | Cuenta las relaciones de cada tipo en todo el dataset y devuelve un `Counter`. |
| `razon_balance(balance)` | Razón entre el tipo más y el menos representado; 0.0 si el conteo está vacío. |
| `validar_relaciones(indice, texto, salida)` | Revisa las relaciones de un ejemplo y devuelve la lista de problemas. |
| `validar_dataset(examples, claves_esperadas)` | Revisa cada ejemplo y devuelve la lista de problemas de todo el dataset, sin detenerse en el primero; la lista vacía indica que el dataset es válido. |

Qué revisa el validador en cada ejemplo:

- Que `text_input` y `output` no estén vacíos.
- Que `text_input` no esté duplicado ni repita el conjunto de entidades de otro ejemplo, aunque estén en otro orden.
- Que `output` sea JSON válido (comillas dobles) y un objeto con la clave `relaciones`.
- Que `relaciones` sea una lista no vacía y que cada relación tenga exactamente las claves `origen`, `destino` y `tipo`.
- Que `tipo` sea uno de los permitidos y que `origen` y `destino` estén entre las entidades de la entrada.
- Que ninguna relación sea de una entidad consigo misma ni esté repetida (mismo origen y destino).

Salida del script:

```
16 ejemplos construidos
output='{"relaciones": [{"origen": "Cliente", "destino": "Pedido", "tipo": "1:N"}, {"origen": "Pedido", "destino": "Producto", "tipo": "N:M"}, {"origen": "Pedido", "destino": "Pago", "tipo": "1:N"}]}' text_input='Entidades: Cliente, Producto, Pedido, Pago.'

1:N: 18
N:M: 9
1:1: 7
razon max/min: 2.6x (referencia: 3.0x)

16 ejemplos, 0 problemas encontrados
```

## Manejo de errores

Cada falla se captura en la función a la que corresponde y se informa con un mensaje que indica qué ocurrió. El tipo de excepción indica qué hacer con ella:

- `ValueError`: problema de entrada o de configuración. Reintentar no lo soluciona; hay que corregirlo.
- `TimeoutError`: falla momentánea del proveedor o de la red. Reintentar después de esperar suele resolverla.
- `RuntimeError`: respuesta inesperada del servicio o reintentos agotados.

| Falla | Dónde se maneja | Excepción | Mensaje |
|---|---|---|---|
| Pregunta vacía | `armar_peticion` | `ValueError` | `La pregunta no puede estar vacía.` |
| Servicio sin conexión o tiempo de espera agotado | `enviar_peticion` | `TimeoutError` | `No se pudo contactar al proveedor. Puede ser momentáneo: …` |
| Credencial inválida o sin permiso (HTTP 401 o 403, o HTTP 400 con motivo `API_KEY_INVALID`, que es lo que informa Gemini) | `enviar_peticion` | `ValueError` | `Credencial inválida o sin permiso. Revisa tu API_KEY.` |
| Límite de uso excedido (HTTP 429) o falla del proveedor (HTTP 500 o superior) | `enviar_peticion` | `TimeoutError` | `El proveedor no pudo procesar la petición (HTTP …). Hay que esperar y reintentar.` |
| Respuesta del servicio que no es JSON válido | `enviar_peticion` | `RuntimeError` | `La respuesta del servicio no llegó en el formato esperado: …` |
| Otro error informado por el servicio | `enviar_peticion` | `RuntimeError` | `El servicio rechazó la petición (HTTP …): …` (con el mensaje del servicio) |
| Texto ausente en la respuesta | `extraer_texto` | `RuntimeError` | `La respuesta no trae el texto generado en el lugar esperado: …` |
| Texto del modelo que no es JSON válido | `parsear_respuesta_json` | `ValueError` | `La respuesta del modelo no es JSON válido.` |
| JSON sin la estructura esperada | `parsear_respuesta_json` | `ValueError` | `La respuesta no tiene la estructura esperada.` |
| Conteo de tokens ausente en la respuesta | `calcular_costo` | `RuntimeError` | `La respuesta no trae el conteo de tokens en el lugar esperado: …` |
| Reintentos agotados | `consultar_modelo` | `RuntimeError` | `El servicio no respondió tras varios intentos. Intenta más tarde.` |
| Entrada que no es texto | `limpiar_texto` | `TypeError` | `limpiar_texto espera str, no …` |

La llamada final de `consumir_gemini.py` captura los tres tipos de excepción y muestra `No se pudo generar la respuesta: <mensaje>`. La de `cliente.py` captura `ValueError` y `RuntimeError`, porque `consultar_modelo` ya convierte el `TimeoutError` final en `RuntimeError`.

En el flujo orquestado, ninguna falla al procesar una solicitud detiene el programa: cada una se registra con `logging` y quien hizo la solicitud siempre recibe una respuesta.

| Falla | Dónde se maneja | Registro | Respuesta |
|---|---|---|---|
| Falla de una ruta | `construir_ruta_segura` | `WARNING`, sin el detalle del error | El mensaje de respaldo de esa ruta: no se pudo generar el borrador, el rechazo por alcance o el pedido de una descripción del negocio |
| Clave inválida (motivo `API_KEY_INVALID`) | `procesar_solicitud_segura` | `ERROR` con traceback | `El servicio no está disponible por un problema de configuración. El error quedó registrado para el administrador.` |
| Cualquier otra falla fuera de las rutas, como en la clasificación | `procesar_solicitud_segura` | `ERROR` con traceback | `No pudimos procesar tu solicitud en este momento. Intenta de nuevo más tarde.` |

El agente aplica el mismo criterio: `consultar_agente_seguro` y `consultar_con_memoria_seguro` registran el error con su traceback y responden con el mensaje de configuración si la clave es inválida o con el mensaje general en cualquier otro caso. Una acción de riesgo alto sin aprobación a tiempo no es un error: se rechaza y la herramienta lo informa.

## Contenido de `docs/`

Documentación y evidencias. Incluye la evidencia de la primera petición autenticada (`evidencia_peticion_autenticada.txt` y `.png`), el diagrama de arquitectura (`diagrama_arquitectura.png`), el registro de la decisión de arquitectura (`decision-arquitectura.md`), los datos de la comparación de modelos (`resultados_comparacion.json`), el registro de los ensayos de instalación limpia y de rate limit (`registro_ensayos.md`), el registro de la comparación con el pipeline de texto (`registro_pipeline_texto.md`), las métricas calculadas sobre las salidas del cliente (`resultados_metricas.json`), la revisión manual de una muestra de esas salidas (`revision_manual.json`), los límites de la métrica de evaluación (`limites_metrica.md`), los límites de autonomía del agente (`limites_autonomia_agente.md`), la traza de evidencia del agente (`trazas_agente.jsonl`), los registros de la evaluación de la recuperación (`resultados_evaluacion_<fecha>_k<k>.txt`), su gráfico (`precision_recall_por_k.png`), el registro de latencia y costo del flujo RAG (`registros_latencia_costo.jsonl`) y los eventos del flujo RAG instrumentado (`rag_logs.jsonl`). La carpeta `docs/borradores/`, donde el agente guarda los borradores aprobados, no se versiona.