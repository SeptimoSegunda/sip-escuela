#!/usr/bin/env python
"""Puebla los 2 turnos fijos con sus credenciales de acceso.

Credenciales por defecto:
    mañana / 1234
    tarde  / 1234

Los socios quedan vacíos por decisión del proyecto; los libros se cargan
con import_aguapey.py. Re-ejecutar este script restablece las contraseñas.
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
        print("[OK] Usuarios sembrados: mañana/1234 y tarde/1234")
    finally:
        db.close()


if __name__ == "__main__":
    main()
