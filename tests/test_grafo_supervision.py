import json

import pytest

from grafo_supervision import construir_app, nuevo_thread_id, resolver
from registro_prompts import NOMBRE_PROMPT, RegistroDePrompts, huella_prompt

HUELLA = huella_prompt("texto nuevo")
HUELLA_ANTERIOR = huella_prompt("texto anterior")


@pytest.fixture
def registro(tmp_path):
    registro = RegistroDePrompts(tmp_path / "prompt_activo.json")
    registro.registrar(NOMBRE_PROMPT, "texto anterior", "autor", "version original")
    registro.registrar(NOMBRE_PROMPT, "texto nuevo", "autor", "version nueva")
    return registro


def nuevo_hilo():
    return {"configurable": {"thread_id": nuevo_thread_id()}}


def iniciar(app, config, huella=HUELLA):
    return app.invoke({"huella_nueva": huella, "aprobado": False}, config=config)


def test_la_primera_invocacion_se_detiene_y_expone_lo_que_hay_que_aprobar(registro, capsys):
    app = construir_app(registro)
    config = nuevo_hilo()
    resultado = iniciar(app, config)
    assert "__interrupt__" in resultado
    assert resultado["__interrupt__"][0].value == {
        "motivo": "aprobar nueva version de prompt en produccion",
        "huella_propuesta": HUELLA,
    }
    assert app.get_state(config).next == ("supervisar",)
    # El nodo "aplicar" no corrió: todavía no se activó ni se rechazó nada.
    assert capsys.readouterr().out == ""
    assert not registro.ruta_activo.exists()


def test_aprobar_activa_la_version(registro, capsys):
    app = construir_app(registro)
    config = nuevo_hilo()
    iniciar(app, config)
    resultado = resolver(app, config, True)
    assert "__interrupt__" not in resultado
    assert resultado["aprobado"] is True
    assert f"version {HUELLA} activada" in capsys.readouterr().out
    assert app.get_state(config).next == ()


def test_aprobar_guarda_la_huella_en_el_archivo_y_la_deja_activa(registro):
    app = construir_app(registro)
    config = nuevo_hilo()
    iniciar(app, config)
    resolver(app, config, True)
    assert json.loads(registro.ruta_activo.read_text(encoding="utf-8")) == {NOMBRE_PROMPT: HUELLA}
    assert registro.activa(NOMBRE_PROMPT)["huella"] == HUELLA


def test_rechazar_mantiene_la_version_anterior(registro, capsys):
    registro.activar(NOMBRE_PROMPT, HUELLA_ANTERIOR)
    app = construir_app(registro)
    config = nuevo_hilo()
    iniciar(app, config)
    resultado = resolver(app, config, False)
    assert resultado["aprobado"] is False
    salida = capsys.readouterr().out
    assert f"version {HUELLA} rechazada, se mantiene la anterior" in salida
    assert "activada" not in salida
    assert registro.activa(NOMBRE_PROMPT)["huella"] == HUELLA_ANTERIOR


@pytest.mark.parametrize("respuesta", ["no", "si", "True", 1])
def test_solo_un_true_explicito_aprueba(respuesta, registro, capsys):
    registro.activar(NOMBRE_PROMPT, HUELLA_ANTERIOR)
    app = construir_app(registro)
    config = nuevo_hilo()
    iniciar(app, config)
    resultado = resolver(app, config, respuesta)
    assert resultado["aprobado"] is False
    assert "activada" not in capsys.readouterr().out
    assert registro.activa(NOMBRE_PROMPT)["huella"] == HUELLA_ANTERIOR


def test_una_huella_no_registrada_se_rechaza_antes_de_pedir_aprobacion(registro):
    app = construir_app(registro)
    config = nuevo_hilo()
    with pytest.raises(ValueError, match="ninguna version registrada"):
        iniciar(app, config, huella="inventada-123")
    assert not registro.ruta_activo.exists()


def test_resolver_falla_si_el_hilo_no_existe(registro):
    with pytest.raises(ValueError):
        resolver(construir_app(registro), nuevo_hilo(), True)


def test_un_hilo_ya_resuelto_no_acepta_otra_aprobacion(registro, capsys):
    app = construir_app(registro)
    config = nuevo_hilo()
    iniciar(app, config)
    resolver(app, config, True)
    with pytest.raises(ValueError):
        resolver(app, config, True)
    assert capsys.readouterr().out.count("activada") == 1


def test_dos_hilos_pendientes_no_se_mezclan(registro, capsys):
    app = construir_app(registro)
    config_a, config_b = nuevo_hilo(), nuevo_hilo()
    iniciar(app, config_a, huella=HUELLA)
    iniciar(app, config_b, huella=HUELLA_ANTERIOR)
    resolver(app, config_a, True)
    pendiente_b = app.get_state(config_b)
    assert pendiente_b.next == ("supervisar",)
    assert pendiente_b.interrupts[0].value["huella_propuesta"] == HUELLA_ANTERIOR
    salida = capsys.readouterr().out
    assert f"version {HUELLA} activada" in salida
    assert HUELLA_ANTERIOR not in salida
    assert registro.activa(NOMBRE_PROMPT)["huella"] == HUELLA


def test_nuevo_thread_id_es_unico_y_lleva_el_prefijo():
    ids = {nuevo_thread_id() for _ in range(50)}
    assert len(ids) == 50
    assert all(i.startswith("despliegue-") for i in ids)
    assert nuevo_thread_id("otro").startswith("otro-")