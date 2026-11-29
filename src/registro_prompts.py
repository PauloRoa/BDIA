# registro_prompts.py
# Registro de versiones del prompt del flujo RAG: huella del texto exacto, autor, fecha, nota y modelo.

import difflib
import hashlib
import json
from datetime import date
from pathlib import Path

from consumir_gemini import MODELO
from recuperacion import PROMPT_TEMPLATE

NOMBRE_PROMPT = "prompt_rag"
AUTOR = "Paulo Roa"
# Huella aprobada de cada prompt. Se versiona: cada aprobación queda como un cambio en el historial.
RUTA_PROMPT_ACTIVO = Path(__file__).resolve().parents[1] / "config" / "prompt_activo.json"

# Texto original del prompt (commit c1d8890), antes de agregar la instrucción anti-inyección.
# Se conserva aquí como historial: la versión vigente es PROMPT_TEMPLATE, en recuperacion.py.
PROMPT_RAG_V1 = """Responde la pregunta usando SOLO el contexto de abajo. Cita la \
fuente de cada afirmación con su número entre corchetes, como [1]. Si el contexto no \
alcanza para responder, dilo explícitamente en vez de inventar.

Contexto:
{contexto}

Pregunta: {pregunta}

Respuesta:"""


def huella_prompt(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


class VersionActivaNoRegistradaError(Exception):
    """La huella aprobada en el archivo no coincide con ninguna versión registrada."""


class RegistroDePrompts:
    def __init__(self, ruta_activo=None):
        self.versiones = []
        self.ruta_activo = Path(ruta_activo) if ruta_activo is not None else RUTA_PROMPT_ACTIVO

    def registrar(self, nombre, texto, autor, nota, modelo=None):
        version = {
            "nombre": nombre, "huella": huella_prompt(texto), "texto": texto,
            "autor": autor, "fecha": str(date.today()), "nota": nota, "modelo": modelo,
        }
        self.versiones.append(version)
        return version

    def ultima(self, nombre):
        candidatas = [v for v in self.versiones if v["nombre"] == nombre]
        return candidatas[-1] if candidatas else None

    def tiene(self, nombre, huella):
        return any(v["nombre"] == nombre and v["huella"] == huella for v in self.versiones)

    def _leer_activos(self):
        if not self.ruta_activo.exists():
            return {}
        return json.loads(self.ruta_activo.read_text(encoding="utf-8"))

    def activar(self, nombre, huella):
        """Guarda en el archivo la huella aprobada de ese prompt. Solo acepta versiones registradas."""
        if not self.tiene(nombre, huella):
            raise ValueError(f"la huella {huella} no corresponde a ninguna version registrada de {nombre}")
        activos = self._leer_activos()
        activos[nombre] = huella
        self.ruta_activo.parent.mkdir(parents=True, exist_ok=True)
        self.ruta_activo.write_text(
            json.dumps(activos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    def activa(self, nombre):
        """Devuelve la versión aprobada. Sin aprobación guardada, la última registrada.
        Si la huella aprobada ya no coincide con ninguna versión registrada, falla."""
        huella = self._leer_activos().get(nombre)
        if huella is None:
            return self.ultima(nombre)
        for version in self.versiones:
            if version["nombre"] == nombre and version["huella"] == huella:
                return version
        raise VersionActivaNoRegistradaError(
            f"la version aprobada de {nombre} ({huella}) no coincide con ninguna version registrada"
        )


def diff_prompts(anterior, nueva):
    return list(difflib.unified_diff(
        anterior.split(), nueva.split(),
        fromfile="version_anterior", tofile="version_nueva", lineterm="",
    ))


def construir_registro(ruta_activo=None):
    """Registra las dos versiones del prompt del proyecto, de la más antigua a la vigente."""
    registro = RegistroDePrompts(ruta_activo)
    registro.registrar(NOMBRE_PROMPT, PROMPT_RAG_V1, AUTOR, "version original", MODELO)
    registro.registrar(
        NOMBRE_PROMPT, PROMPT_TEMPLATE, AUTOR,
        "agrega instruccion anti-inyeccion", MODELO,
    )
    return registro


if __name__ == "__main__":
    registro = construir_registro()

    for v in registro.versiones:
        print(v["huella"], "-", v["nota"])

    v1, v2 = registro.versiones
    print("huellas distintas?", v1["huella"] != v2["huella"])
    print("ultima:", registro.ultima(NOMBRE_PROMPT)["huella"])

    print()
    for linea in diff_prompts(v1["texto"], v2["texto"]):
        print(linea)