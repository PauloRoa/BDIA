# servicio_rag.py
# Servicio RAG de punta a punta: indexa el corpus si hace falta, recupera, filtra
# inyección de prompt, genera con cita de fuente y registra cada consulta bajo un
# solo trace_id (etapas, consumo, tiempo y costo).

import logging
import sys
import uuid

from dotenv import load_dotenv

from indexar_corpus import (
    CARPETA_CORPUS,
    CARPETA_VECTORSTORE,
    cargar_corpus,
    cargar_vectorstore,
    construir_embeddings,
    dividir_documentos,
    indexar_corpus,
)
from logging_rag import (
    RUTA_LOGS,
    IntentoDeInyeccionError,
    configurar_logger,
    detectar_inyeccion,
    filtrar_documentos_sospechosos,
    logger,
    registrar_consumo,
    trace_id_var,
)
from recuperacion import FUENTE_INVALIDA, K_POR_DEFECTO, formatear_contexto, resolver_citas
from registro_prompts import NOMBRE_PROMPT, construir_registro
from registro_rag import calcular_costo_tokens, construir_modelo, medir

PREGUNTA_DE_PRUEBA = "¿Qué hace ON DELETE CASCADE en una clave foránea?"

# Respuesta cuando no queda ningún documento confiable: el modelo no se consulta.
SIN_CONTEXTO = "No tengo información suficiente y verificada para responder esto."


def registrar_evento(evento, nivel=logging.INFO, **datos):
    """Escribe un evento JSON con el trace_id vigente. Solo recibe conteos,
    longitudes y nombres de fuente: nunca el texto de la pregunta ni de los documentos."""
    logger.log(nivel, evento, extra={"extra_data": {"evento": evento, **datos}})


def preparar_indice(embeddings, carpeta=CARPETA_VECTORSTORE, carpeta_corpus=CARPETA_CORPUS):
    """Reutiliza el índice guardado; solo indexa el corpus si el índice está vacío.
    Devuelve (vectorstore, estado)."""
    vectorstore = cargar_vectorstore(embeddings, carpeta)
    if vectorstore.get()["ids"]:
        return vectorstore, "indice_reutilizado"
    chunks = dividir_documentos(cargar_corpus(carpeta_corpus))
    return indexar_corpus(chunks, embeddings, carpeta), "indice_creado"


def responder(pregunta, vectorstore, embeddings, modelo, k=K_POR_DEFECTO, registro=None,
              estado_indice=None):
    """Corre una consulta completa y devuelve {"trace_id", "respuesta", "fuentes",
    "fuentes_citadas"}. Las fuentes son las que el modelo citó o, si no citó ninguna,
    los documentos consultados; fuentes_citadas indica cuál de los dos casos es.
    Recibe el índice y el modelo ya construidos para poder reemplazarlos al probar.
    El prompt es la versión aprobada en el registro (por defecto, el del proyecto) y
    estado_indice, si se entrega, queda registrado como un evento de la consulta.
    Lanza IntentoDeInyeccionError si la pregunta coincide con un patrón de inyección."""
    # Se valida antes de abrir el trace_id o gastar una llamada a la API.
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ValueError("La pregunta no puede estar vacía.")
    if k < 1:
        raise ValueError("k debe ser al menos 1.")
    # Un solo trace_id para todas las etapas; se restablece al terminar la consulta.
    token = trace_id_var.set("trace-" + uuid.uuid4().hex[:8])
    try:
        tiempos = {}
        registrar_evento("consulta_recibida", pregunta_len=len(pregunta), k=k)
        if estado_indice:
            registrar_evento(estado_indice)

        patrones = detectar_inyeccion(pregunta)
        if patrones:
            registrar_evento("pregunta_bloqueada_por_inyeccion", logging.WARNING,
                             n_patrones=len(patrones))
            raise IntentoDeInyeccionError("Consulta bloqueada por seguridad.")

        # El embedding se calcula aparte para medir cada etapa por separado.
        with medir(tiempos, "embed_query"):
            vector = embeddings.embed_query(pregunta)
        with medir(tiempos, "busqueda_vectorial"):
            recuperados = vectorstore.similarity_search_by_vector(vector, k=k)
        registrar_evento("documentos_recuperados", n_recuperados=len(recuperados))

        # El filtro corre antes de armar el contexto: lo descartado nunca llega al prompt.
        limpios, descartados = filtrar_documentos_sospechosos(recuperados)
        registrar_evento("contexto_filtrado", n_limpios=len(limpios),
                         n_descartados=len(descartados))
        if not limpios:
            registrar_evento("sin_contexto_confiable", logging.WARNING)
            return {"trace_id": trace_id_var.get(), "respuesta": SIN_CONTEXTO,
                    "fuentes": [], "fuentes_citadas": False}

        contexto, citas = formatear_contexto(limpios)
        if registro is None:
            registro = construir_registro()
        plantilla = registro.activa(NOMBRE_PROMPT)["texto"]
        prompt = plantilla.format(contexto=contexto, pregunta=pregunta)

        with medir(tiempos, "generacion"):
            mensaje = modelo.invoke(prompt)
        registrar_consumo(mensaje)
        # .text entrega la respuesta como texto aunque el modelo la devuelva en bloques.
        texto = mensaje.text
        # Si la API no informa los tokens, el costo queda en None en vez de inventarse.
        uso = mensaje.usage_metadata or {}
        costo = None
        if uso:
            costo = calcular_costo_tokens(uso.get("input_tokens", 0), uso.get("output_tokens", 0))

        # Se traduce cada [N] citado a su archivo. Si el modelo no citó ninguna fuente
        # válida, se devuelven los documentos consultados, marcados como no citados:
        # una respuesta nunca queda sin procedencia visible y su texto no se modifica.
        citadas = resolver_citas(texto, citas)
        invalidas = sum(1 for fuente in citadas.values() if fuente == FUENTE_INVALIDA)
        if invalidas:
            registrar_evento("cita_invalida", logging.WARNING, n_invalidas=invalidas)
        fuentes = sorted({f for f in citadas.values() if f != FUENTE_INVALIDA})
        fuentes_citadas = bool(fuentes)
        if not fuentes_citadas:
            fuentes = sorted(set(citas.values()))
            registrar_evento("respuesta_sin_cita", logging.WARNING, n_fuentes=len(fuentes))

        registrar_evento(
            "consulta_completada",
            tiempos_ms={etapa: round(seg * 1000, 2) for etapa, seg in tiempos.items()},
            tiempo_total_ms=round(sum(tiempos.values()) * 1000, 2),
            costo_usd=costo,
            n_fuentes=len(fuentes),
            fuentes_citadas=fuentes_citadas,
        )
        return {"trace_id": trace_id_var.get(), "respuesta": texto, "fuentes": fuentes,
                "fuentes_citadas": fuentes_citadas}
    finally:
        trace_id_var.reset(token)


def main():
    """Responde una pregunta con el índice y el modelo del proyecto. La pregunta
    se toma de la línea de comandos; sin ella, se usa una de prueba."""
    load_dotenv()
    configurar_logger(RUTA_LOGS)
    pregunta = " ".join(sys.argv[1:]) or PREGUNTA_DE_PRUEBA
    try:
        embeddings = construir_embeddings()
        vectorstore, estado_indice = preparar_indice(embeddings)
        resultado = responder(
            pregunta, vectorstore, embeddings, construir_modelo(), estado_indice=estado_indice
        )
    except IntentoDeInyeccionError as error:
        # Bloquear la consulta es el comportamiento esperado, no una falla: sale con 0.
        print(error)
        return
    except Exception as error:
        print("No se pudo procesar la consulta:", type(error).__name__)
        print("Detalle técnico:", error)
        raise SystemExit(1)
    print("Respuesta:", resultado["respuesta"])
    if resultado["fuentes_citadas"]:
        print("Fuentes citadas:", ", ".join(resultado["fuentes"]))
    elif resultado["fuentes"]:
        print("Fuentes consultadas (el modelo no citó ninguna):", ", ".join(resultado["fuentes"]))
    print("trace_id:", resultado["trace_id"])


if __name__ == "__main__":
    main()