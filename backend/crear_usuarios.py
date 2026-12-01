#!/usr/bin/env python
"""Crea (o restablece) los 2 usuarios de turno con sus credenciales.

Credenciales por defecto:
    mañana / 1234
    tarde  / 1234

Es idempotente: si el usuario ya existe, actualiza su contraseña y lo
reactiva. Ejecutar desde backend/:
    .\\venv\\Scripts\\python.exe crear_usuarios.py
"""
from app import models  # noqa: F401
from app.config import Base, SessionLocal, engine
from app.models import Usuario
from app.security import hash_password

CREDENCIALES = (
    ("mañana", "Turno Mañana", "1234"),
    ("tarde", "Turno Tarde", "1234"),
)


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for turno, nombre, contrasena in CREDENCIALES:
            usuario = db.query(Usuario).filter(Usuario.turno == turno).first()
            if usuario:
                usuario.nombre = nombre
                usuario.username = turno
                usuario.password_hash = hash_password(contrasena)
                usuario.activo = True
            else:
                db.add(
                    Usuario(
                        nombre=nombre,
                        username=turno,
                        password_hash=hash_password(contrasena),
                        turno=turno,
                        activo=True,
                    )
                )
        db.commit()
        print("[OK] Usuarios creados/actualizados: mañana/1234 y tarde/1234")
    finally:
        db.close()


if __name__ == "__main__":
    main()
