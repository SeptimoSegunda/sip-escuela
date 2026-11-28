"""IDs públicos compatibles con el frontend.

La base usa enteros autoincrementales, pero el frontend trabaja con IDs
opacos con prefijo (`S-1`, `L-12`, `#P-3`, ...). Estas utilidades permiten
emitirlos y aceptarlos de vuelta sin tocar el esquema.
"""
from __future__ import annotations

import re
from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer

PREFIJOS = {
    "socio": "S-",
    "autor": "A-",
    "editorial": "E-",
    "libro": "L-",
    "copia": "C-",
    "prestamo": "#P-",
    "dano": "#D-",
    "auditoria": "LOG-",
}

_PATRON = re.compile(r"^\D*(\d+)$")


def formatear_id(prefijo: str, valor: int | None) -> str | None:
    """Devuelve el ID público (p. ej. ``formatear_id('S-', 3) == 'S-3'``)."""
    if valor is None:
        return None
    return f"{prefijo}{valor}"


def parsear_id(valor: Any, prefijo: str) -> int | None:
    """Acepta ``S-3``, ``s3`` o ``3`` y devuelve ``3``."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        raise ValueError("ID inválido")
    if isinstance(valor, int):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    coincidencia = _PATRON.match(texto)
    if not coincidencia:
        raise ValueError(
            f"ID inválido: {valor!r} (se esperaba {prefijo}<número>)"
        )
    return int(coincidencia.group(1))


def _tipo_id(prefijo: str):
    def _antes(valor: Any) -> int | None:
        return parsear_id(valor, prefijo)

    def _despues(valor: int | None) -> str | None:
        return formatear_id(prefijo, valor)

    return Annotated[
        int,
        BeforeValidator(_antes),
        PlainSerializer(_despues, when_used="json"),
    ]


IdSocio = _tipo_id(PREFIJOS["socio"])
IdAutor = _tipo_id(PREFIJOS["autor"])
IdEditorial = _tipo_id(PREFIJOS["editorial"])
IdLibro = _tipo_id(PREFIJOS["libro"])
IdCopia = _tipo_id(PREFIJOS["copia"])
IdPrestamo = _tipo_id(PREFIJOS["prestamo"])
IdDano = _tipo_id(PREFIJOS["dano"])
