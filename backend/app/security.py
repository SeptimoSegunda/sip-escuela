"""Hashing de contraseñas y normalización de credenciales.

Usa solo la biblioteca estándar (PBKDF2-HMAC-SHA256) para no agregar
dependencias. El formato guardado en la base es:

    pbkdf2_sha256$<iteraciones>$<salt hex>$<hash hex>
"""
import hashlib
import hmac
import os
import unicodedata

ALGORITMO = "pbkdf2_sha256"
ITERACIONES = 260_000


def hash_password(password: str, *, iteraciones: int = ITERACIONES) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteraciones
    )
    return f"{ALGORITMO}${iteraciones}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str | None) -> bool:
    if not encoded:
        return False
    try:
        algoritmo, iteraciones_txt, salt_hex, digest_hex = encoded.split("$")
        if algoritmo != ALGORITMO:
            return False
        iteraciones = int(iteraciones_txt)
        salt = bytes.fromhex(salt_hex)
        esperado = bytes.fromhex(digest_hex)
    except (TypeError, ValueError):
        return False

    calculado = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteraciones
    )
    return hmac.compare_digest(calculado, esperado)


def normalizar_credencial(valor: str) -> str:
    """Minúsculas, sin acentos y sin el prefijo 'turno'.

    Permite que `mañana`, `manana`, `Mañana` y `Turno Mañana` sean
    equivalentes al iniciar sesión.
    """
    sin_acentos = (
        unicodedata.normalize("NFKD", (valor or ""))
        .encode("ascii", "ignore")
        .decode("ascii")
        .strip()
        .lower()
    )
    if sin_acentos.startswith("turno "):
        sin_acentos = sin_acentos[len("turno "):].strip()
    return sin_acentos
