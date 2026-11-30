# matriz_riesgos.py
# Matriz de riesgos del servicio: puntaje (probabilidad x impacto), categoría, cercanía al
# límite de la categoría y punto de supervisión de los riesgos altos.

MINIMO_RIESGOS = 5
CLAVES = ("riesgo", "probabilidad", "impacto", "mitigacion", "supervision")


def puntaje_riesgo(probabilidad, impacto):
    return probabilidad * impacto


def categoria_riesgo(puntaje):
    if puntaje >= 15:
        return "CRITICO"
    if puntaje >= 9:
        return "ALTO"
    if puntaje >= 4:
        return "MEDIO"
    return "BAJO"


def esta_en_el_limite(probabilidad, impacto):
    categoria_actual = categoria_riesgo(puntaje_riesgo(probabilidad, impacto))
    vecinos = [
        (probabilidad + 1, impacto), (probabilidad - 1, impacto),
        (probabilidad, impacto + 1), (probabilidad, impacto - 1),
    ]
    for p2, i2 in vecinos:
        if not (1 <= p2 <= 5 and 1 <= i2 <= 5):
            continue
        if categoria_riesgo(puntaje_riesgo(p2, i2)) != categoria_actual:
            return True
    return False


# Probabilidad e impacto van de 1 a 5, estimados con la información que se tiene hoy.
RIESGOS = [
    # Probabilidad 3: el modelo puede afirmar algo que el contexto no dice, y las citas solo se
    # validan por número, no por contenido. Impacto 4: una respuesta falsa con cita parece verificada.
    {"riesgo": "Respuesta con afirmación no sustentada o cita inventada por el modelo",
     "probabilidad": 3, "impacto": 4,
     "mitigacion": "Prompt con citas y resolver_citas, que marca las inexistentes (recuperacion.py); "
                   "servicio_rag.py excluye las citas inexistentes de las fuentes, rotula como no citados "
                   "los documentos consultados cuando no hay cita y registra cita_invalida y respuesta_sin_cita; "
                   "recuperación evaluada con precisión y recall (evaluacion_recuperacion.py)",
     "supervision": "Propuesta: revisión humana de toda respuesta con eventos cita_invalida o "
                    "respuesta_sin_cita en rag_logs.jsonl antes de entregarla"},
    # Probabilidad 4: la lista tiene 6 patrones y basta reescribir la frase para evadirla.
    # Impacto 3: el RAG no maneja datos sensibles ni ejecuta acciones; altera la respuesta.
    {"riesgo": "Inyección de prompt reescrita que evade la lista de patrones",
     "probabilidad": 4, "impacto": 3,
     "mitigacion": "Filtro de patrones y bloqueo con registro (logging_rag.py, aplicados también en servicio_rag.py); "
                   "instrucción anti-inyección en PROMPT_TEMPLATE",
     "supervision": "Propuesta: revisión humana periódica de los eventos *_por_inyeccion de rag_logs.jsonl"},
    # Probabilidad 3: recuperacion.py sigue leyendo PROMPT_TEMPLATE directamente y el archivo de
    # versión activa se puede editar a mano. Impacto 3: cambia todas las respuestas, pero se revierte
    # volviendo a la versión anterior.
    {"riesgo": "Versión de prompt desplegada sin registro ni revisión",
     "probabilidad": 3, "impacto": 3,
     "mitigacion": "Registro de versiones con huella y diff (registro_prompts.py); aprobación humana "
                   "que guarda la versión activa (grafo_supervision.py); logging_rag.py, registro_rag.py y "
                   "servicio_rag.py solo usan esa versión y se detienen si el prompt cambió sin aprobación",
     "supervision": "Existente: aprobación humana en grafo_supervision.py"},
    # Probabilidad 3: en el ensayo de rate limit (docs/registro_ensayos.md) el 429 apareció cerca
    # de la petición 17. Impacto 2: cada consulta cuesta centavos y el cliente reintenta.
    {"riesgo": "Límite de peticiones o costo imprevisto del proveedor",
     "probabilidad": 3, "impacto": 2,
     "mitigacion": "Reintento con espera creciente (cliente.py); "
                   "registro de costo por consulta (registro_rag.py y consulta_completada en servicio_rag.py)",
     "supervision": "Propuesta: revisar el costo y los reintentos registrados antes de repetir "
                    "ensayos con muchas peticiones"},
    # Probabilidad 1: el nombre solo admite letras, números y guion bajo.
    # Impacto 3: reemplazar un borrador hace perder la versión anterior.
    {"riesgo": "Borrador escrito fuera de su carpeta o reemplazado sin que la persona lo sepa",
     "probabilidad": 1, "impacto": 3,
     "mitigacion": "Nombre validado (letras, números y guion bajo) y aprobación humana que indica "
                   "si reemplaza (guardar_borrador)",
     "supervision": "Existente: aprobación humana de guardar_borrador"},
]


def evaluar_riesgos(riesgos):
    """Devuelve copias de las filas con puntaje, categoría y si están al límite de su categoría."""
    evaluados = []
    for fila in riesgos:
        puntaje = puntaje_riesgo(fila["probabilidad"], fila["impacto"])
        evaluados.append({
            **fila,
            "puntaje": puntaje,
            "categoria": categoria_riesgo(puntaje),
            "al_limite": esta_en_el_limite(fila["probabilidad"], fila["impacto"]),
        })
    return evaluados


def _vacio(valor):
    return not isinstance(valor, str) or not valor.strip()


def _es_puntuacion(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and 1 <= valor <= 5


def validar_matriz(riesgos, minimo=MINIMO_RIESGOS):
    """Devuelve la lista de problemas de la matriz; vacía si cumple las condiciones."""
    problemas = []
    if len(riesgos) < minimo:
        problemas.append(f"hay {len(riesgos)} riesgos y se piden al menos {minimo}")
    categorias = []
    for numero, fila in enumerate(riesgos, start=1):
        faltan = [c for c in CLAVES if c not in fila]
        sobran = [c for c in fila if c not in CLAVES]
        if faltan:
            problemas.append(f"fila {numero}: faltan las claves {faltan}")
        if sobran:
            problemas.append(f"fila {numero}: sobran las claves {sobran}")
        puntuaciones_validas = True
        for clave in ("probabilidad", "impacto"):
            if not _es_puntuacion(fila.get(clave)):
                puntuaciones_validas = False
                problemas.append(f"fila {numero}: {clave} debe ser un entero de 1 a 5")
        for clave in ("riesgo", "mitigacion"):
            if _vacio(fila.get(clave)):
                problemas.append(f"fila {numero}: {clave} está vacío")
        if puntuaciones_validas:
            categoria = categoria_riesgo(puntaje_riesgo(fila["probabilidad"], fila["impacto"]))
            categorias.append(categoria)
            if categoria in ("ALTO", "CRITICO") and _vacio(fila.get("supervision")):
                problemas.append(f"fila {numero}: un riesgo {categoria} necesita un punto de supervisión")
    if not any(c in ("ALTO", "CRITICO") for c in categorias):
        problemas.append("ninguna fila es ALTO o CRITICO: revisa si se subestiman probabilidad o impacto")
    return problemas


if __name__ == "__main__":
    evaluados = evaluar_riesgos(RIESGOS)
    ordenados = sorted(evaluados, key=lambda x: -x["puntaje"])

    for r in ordenados:
        marca = "[AL LIMITE]" if r["al_limite"] else ""
        print(f"{r['categoria']:8} ({r['puntaje']:2}) - {r['riesgo']} {marca}")

    print()
    for r in ordenados:
        if r["al_limite"]:
            print("revisar con otra persona:", r["riesgo"])

    print()
    for r in ordenados:
        if r["categoria"] in ("ALTO", "CRITICO"):
            print("supervisión de", r["riesgo"], "->", r["supervision"])

    problemas = validar_matriz(RIESGOS)
    print()
    print(f"{len(RIESGOS)} riesgos, {len(problemas)} problemas encontrados")
    for problema in problemas:
        print("-", problema)