import pytest

from matriz_riesgos import (
    MINIMO_RIESGOS,
    RIESGOS,
    categoria_riesgo,
    esta_en_el_limite,
    evaluar_riesgos,
    puntaje_riesgo,
    validar_matriz,
)


def fila(probabilidad=3, impacto=4, **cambios):
    base = {
        "riesgo": "Riesgo de prueba",
        "probabilidad": probabilidad,
        "impacto": impacto,
        "mitigacion": "Algo ya construido",
        "supervision": "Revisión humana",
    }
    base.update(cambios)
    return base


def matriz_valida():
    return [fila() for _ in range(MINIMO_RIESGOS)]


def test_el_puntaje_es_probabilidad_por_impacto():
    assert puntaje_riesgo(4, 4) == 16
    assert puntaje_riesgo(1, 1) == 1


@pytest.mark.parametrize("puntaje, esperada", [
    (25, "CRITICO"), (15, "CRITICO"), (14, "ALTO"), (9, "ALTO"),
    (8, "MEDIO"), (4, "MEDIO"), (3, "BAJO"), (1, "BAJO"),
])
def test_categoria_en_los_cortes(puntaje, esperada):
    assert categoria_riesgo(puntaje) == esperada


def test_un_riesgo_a_un_punto_de_otra_categoria_esta_al_limite():
    # 3 x 4 = 12 (ALTO); con probabilidad 4 pasaría a 16 (CRITICO).
    assert esta_en_el_limite(3, 4) is True


def test_un_riesgo_lejos_de_los_cortes_no_esta_al_limite():
    assert esta_en_el_limite(1, 1) is False
    # 5 x 5 = 25: sus vecinos válidos (20 y 20) siguen siendo CRITICO.
    assert esta_en_el_limite(5, 5) is False


def test_evaluar_calcula_puntaje_categoria_y_limite():
    evaluado = evaluar_riesgos([fila(4, 4)])[0]
    assert evaluado["puntaje"] == 16
    assert evaluado["categoria"] == "CRITICO"
    assert evaluado["al_limite"] is True


def test_evaluar_no_modifica_las_filas_de_entrada():
    entrada = [fila(4, 4)]
    evaluar_riesgos(entrada)
    assert "puntaje" not in entrada[0]
    assert "categoria" not in entrada[0]


def test_la_matriz_del_proyecto_cumple_todas_las_condiciones():
    assert validar_matriz(RIESGOS) == []


def test_la_matriz_del_proyecto_tiene_al_menos_cinco_riesgos_y_un_alto_o_critico():
    evaluados = evaluar_riesgos(RIESGOS)
    assert len(evaluados) >= MINIMO_RIESGOS
    assert any(r["categoria"] in ("ALTO", "CRITICO") for r in evaluados)


def test_la_matriz_del_proyecto_no_termina_toda_en_la_misma_categoria():
    assert len({r["categoria"] for r in evaluar_riesgos(RIESGOS)}) > 1


def test_los_riesgos_del_proyecto_no_se_repiten():
    textos = [r["riesgo"] for r in RIESGOS]
    assert len(set(textos)) == len(textos)


def test_una_matriz_valida_no_tiene_problemas():
    assert validar_matriz(matriz_valida()) == []


def test_el_validador_exige_el_minimo_de_filas():
    problemas = validar_matriz(matriz_valida()[:-1])
    assert any("se piden al menos" in p for p in problemas)


def test_el_validador_detecta_una_clave_faltante():
    matriz = matriz_valida()
    del matriz[0]["mitigacion"]
    assert any("faltan las claves" in p and "mitigacion" in p for p in validar_matriz(matriz))


def test_el_validador_detecta_una_clave_de_mas():
    matriz = matriz_valida()
    matriz[0]["impact"] = 3
    assert any("sobran las claves" in p for p in validar_matriz(matriz))


@pytest.mark.parametrize("valor", [0, 6, "4", 3.5, True, None])
def test_el_validador_detecta_una_probabilidad_que_no_es_un_entero_de_1_a_5(valor):
    matriz = matriz_valida()
    matriz[0]["probabilidad"] = valor
    assert any("probabilidad debe ser un entero de 1 a 5" in p for p in validar_matriz(matriz))


def test_el_validador_detecta_un_impacto_fuera_de_rango():
    matriz = matriz_valida()
    matriz[0]["impacto"] = 9
    assert any("impacto debe ser un entero de 1 a 5" in p for p in validar_matriz(matriz))


@pytest.mark.parametrize("clave", ["riesgo", "mitigacion"])
def test_el_validador_detecta_texto_vacio(clave):
    matriz = matriz_valida()
    matriz[0][clave] = "   "
    assert any(f"{clave} está vacío" in p for p in validar_matriz(matriz))


def test_un_riesgo_alto_sin_supervision_es_un_problema():
    matriz = matriz_valida()
    matriz[0]["supervision"] = ""
    assert any("necesita un punto de supervisión" in p for p in validar_matriz(matriz))


def test_un_riesgo_bajo_puede_no_tener_supervision():
    matriz = matriz_valida()
    matriz.append(fila(1, 1, supervision=""))
    assert validar_matriz(matriz) == []


def test_una_matriz_sin_ningun_alto_ni_critico_es_un_problema():
    matriz = [fila(1, 1) for _ in range(MINIMO_RIESGOS)]
    assert any("ninguna fila es ALTO o CRITICO" in p for p in validar_matriz(matriz))