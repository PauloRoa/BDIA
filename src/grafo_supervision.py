# grafo_supervision.py
# Punto de supervisión humana para activar una versión nueva del prompt (LangGraph):
# el flujo se pausa con interrupt() y solo continúa cuando una persona responde.
# Al aprobar, la huella queda guardada en el archivo de versión activa que lee el flujo RAG.

import uuid
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from registro_prompts import NOMBRE_PROMPT, construir_registro


class EstadoDespliegue(TypedDict):
    huella_nueva: str
    aprobado: bool


def supervisar(estado: EstadoDespliegue):
    decision = interrupt({
        "motivo": "aprobar nueva version de prompt en produccion",
        "huella_propuesta": estado["huella_nueva"],
    })
    # Solo un True explícito aprueba: un texto como "no" es verdadero en Python y activaría la versión.
    return {"aprobado": decision is True}


def construir_app(registro):
    """Compila el grafo con su propio checkpointer: cada app tiene su memoria de hilos.
    El registro indica qué versiones existen y guarda cuál queda activa."""

    def proponer(estado: EstadoDespliegue):
        # Se valida antes de pedir la aprobación: no se le pide a una persona aprobar una huella inexistente.
        if not registro.tiene(NOMBRE_PROMPT, estado["huella_nueva"]):
            raise ValueError("la huella propuesta no corresponde a ninguna version registrada")
        return {}

    def aplicar(estado: EstadoDespliegue):
        if estado["aprobado"]:
            registro.activar(NOMBRE_PROMPT, estado["huella_nueva"])
            print("version", estado["huella_nueva"], "activada")
        else:
            print("version", estado["huella_nueva"], "rechazada, se mantiene la anterior")
        return {}

    grafo = StateGraph(EstadoDespliegue)
    grafo.add_node("proponer", proponer)
    grafo.add_node("supervisar", supervisar)
    grafo.add_node("aplicar", aplicar)
    grafo.add_edge(START, "proponer")
    grafo.add_edge("proponer", "supervisar")
    grafo.add_edge("supervisar", "aplicar")
    grafo.add_edge("aplicar", END)
    return grafo.compile(checkpointer=InMemorySaver())


def nuevo_thread_id(prefijo="despliegue"):
    return f"{prefijo}-{uuid.uuid4().hex[:8]}"


def resolver(app, config, aprobar):
    """Reanuda un hilo pausado. Falla si ese hilo no tiene ninguna aprobación pendiente."""
    snapshot = app.get_state(config)
    if not snapshot.next:
        raise ValueError("este thread_id no tiene ninguna aprobacion pendiente")
    return app.invoke(Command(resume=aprobar), config=config)


if __name__ == "__main__":
    registro = construir_registro()
    app_despliegue = construir_app(registro)
    huella = registro.ultima(NOMBRE_PROMPT)["huella"]

    # Camino de aprobación
    config = {"configurable": {"thread_id": nuevo_thread_id()}}
    resultado = app_despliegue.invoke({"huella_nueva": huella, "aprobado": False}, config=config)
    print("1) tras invocar:", resultado)
    print("2) pendiente:", app_despliegue.get_state(config).interrupts[0].value)
    resultado = resolver(app_despliegue, config, True)
    print("3) tras aprobar:", resultado)
    print("   version activa:", registro.activa(NOMBRE_PROMPT)["huella"])

    # Camino de rechazo, con otro thread_id
    config2 = {"configurable": {"thread_id": nuevo_thread_id()}}
    app_despliegue.invoke({"huella_nueva": huella, "aprobado": False}, config=config2)
    resultado = resolver(app_despliegue, config2, False)
    print("4) tras rechazar:", resultado)
    print("   version activa:", registro.activa(NOMBRE_PROMPT)["huella"])

    # Una segunda respuesta sobre un hilo ya resuelto no se acepta
    try:
        resolver(app_despliegue, config2, True)
    except ValueError as error:
        print("5) segunda respuesta sobre el mismo hilo:", error)