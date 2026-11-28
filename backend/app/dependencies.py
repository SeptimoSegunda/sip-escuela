import unicodedata

from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session

from app.config import get_db
from app.models import Usuario

TURNOS_VALIDOS = {"mañana", "tarde"}


def normalizar_turno(valor: str) -> str:
    """Acepta 'mañana', 'manana', 'Turno Mañana' o 'Turno Tarde'."""
    sin_acentos = (
        unicodedata.normalize("NFKD", valor)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
        .strip()
    )
    sin_acentos = sin_acentos.replace("turno", "").strip()
    return "mañana" if sin_acentos == "manana" else sin_acentos


def get_turno_opcional(
    x_active_shift: str | None = Header(
        default=None,
        alias="X-Active-Shift",
        description="Turno activo: 'mañana' o 'tarde'",
    ),
    db: Session = Depends(get_db),
) -> Usuario | None:
    """Igual que get_turno_actual pero devuelve None si no hay header válido."""
    if not x_active_shift:
        return None
    try:
        return get_turno_actual(x_active_shift=x_active_shift, db=db)
    except HTTPException:
        return None


def get_turno_actual(
    x_active_shift: str | None = Header(default=None, alias="X-Active-Shift", description="Turno activo: 'mañana' o 'tarde'"),
    db: Session = Depends(get_db)
) -> Usuario:
    """
    Valida el header X-Active-Shift y devuelve el Usuario correspondiente.
    Lanza 400 si el header falta o es inválido.
    Lanza 404 si el turno no está configurado en BD.
    """
    if not x_active_shift:
        raise HTTPException(
            status_code=400,
            detail="Falta header X-Active-Shift. Iniciá sesión para establecer el turno."
        )

    turno = normalizar_turno(x_active_shift)
    if turno not in TURNOS_VALIDOS:
        raise HTTPException(
            status_code=400,
            detail="Header X-Active-Shift inválido. Use 'mañana' o 'tarde'."
        )

    usuario = db.query(Usuario).filter(Usuario.turno == turno, Usuario.activo == True).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail=f"Usuario para turno '{turno}' no configurado en la base de datos."
        )
    return usuario