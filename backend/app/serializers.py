"""Traducción ORM → contrato JSON que consume el frontend.

Los nombres y las formas de los objetos están pensados para calzar 1:1 con
`frontend/src/types/index.ts`. No se usan `response_model` para evitar dobles
conversiones: estas funciones ya devuelven el diccionario final.
"""
from datetime import datetime

from app.models import (
    Auditoria,
    Autor,
    Copia,
    Dano,
    Editorial,
    Libro,
    Prestamo,
    Socio,
)
from app.utils.ids import PREFIJOS, formatear_id


def _iso(valor: datetime | None) -> str | None:
    return valor.isoformat() if valor else None


def turno_admin(turno: str | None) -> str:
    return "Turno Tarde" if (turno or "").strip().lower() == "tarde" else "Turno Mañana"


def socio_out(socio: Socio, prestamos_activos: int = 0) -> dict:
    return {
        "id": formatear_id(PREFIJOS["socio"], socio.id),
        "apellido": socio.apellido,
        "nombre": socio.nombre,
        "tipo": socio.tipo,
        "dni": socio.dni or "",
        "email": socio.email,
        "estado": socio.estado,
        "prestamosActivos": prestamos_activos,
        "fechaRegistro": _iso(socio.created_at),
        "fechaUltimaActualizacion": _iso(socio.updated_at),
    }


def autor_out(autor: Autor) -> dict:
    return {
        "id": formatear_id(PREFIJOS["autor"], autor.id),
        "nombre": autor.nombre,
        "apellido": autor.apellido,
        "fechaRegistro": _iso(autor.created_at),
        "fechaUltimaActualizacion": _iso(autor.updated_at),
    }


def editorial_out(editorial: Editorial) -> dict:
    return {
        "id": formatear_id(PREFIJOS["editorial"], editorial.id),
        "nombre": editorial.nombre,
        "fechaRegistro": _iso(editorial.created_at),
        "fechaUltimaActualizacion": _iso(editorial.updated_at),
    }


def copia_out(copia: Copia) -> dict:
    return {
        "id": formatear_id(PREFIJOS["copia"], copia.id),
        "inventarioNum": copia.inventario_num or "",
        "estado": copia.estado,
    }


def libro_out(libro: Libro, incluir_copias: bool = True) -> dict:
    autores = [
        {
            "nombre": vinculo.autor.nombre_apellido if vinculo.autor else "",
            "rol": vinculo.rol,
        }
        for vinculo in libro.autores_detalle
        if vinculo.autor
    ]
    if not autores and libro.autor_detalle:
        autores = [
            {"nombre": libro.autor_detalle.nombre_apellido, "rol": "principal"}
        ]

    return {
        "id": formatear_id(PREFIJOS["libro"], libro.id),
        "isbn": libro.isbn or "",
        "titulo": libro.titulo,
        "subtitulo": libro.subtitulo,
        "autor": libro.autor_detalle.nombre_apellido if libro.autor_detalle else "",
        "autores": autores,
        "categoria": libro.categoria or "",
        "ubicacion": libro.ubicacion or "",
        "portadaUrl": libro.portada_url,
        "copias": [copia_out(copia) for copia in libro.copias]
        if incluir_copias
        else [],
        "fechaAgregado": _iso(libro.created_at),
        "edicion": libro.edicion,
        "extension": libro.paginas,
        "inventario": libro.inventario,
        "clasificacion": libro.clasificacion,
        "libristica": libro.libristica,
        "tomo": libro.tomo,
        "mencionResponsabilidad": libro.mencion_responsabilidad,
        "colaboradores": libro.colaboradores,
        "nivel": libro.nivel,
        "idioma": libro.idioma,
        "editorial": libro.editorial_detalle.nombre
        if libro.editorial_detalle
        else "",
        "fechaPublicacion": libro.anio_publicacion,
        "lugarPublicacion": libro.lugar_publicacion,
        "temas": libro.temas,
        "terminoMateria": libro.termino_materia,
        "coleccionPersonal": libro.coleccion_personal,
        "coleccionInstitucional": libro.coleccion_institucional,
        "notaGeneral": libro.nota_general,
        "notaContenido": libro.nota_contenido,
    }


def prestamo_out(prestamo: Prestamo, ahora: datetime | None = None) -> dict:
    ahora = ahora or datetime.now()
    estado = prestamo.estado
    if estado == "prestado" and prestamo.fecha_limite < ahora:
        estado = "moroso"

    copia = prestamo.copia
    libro = copia.libro if copia else None
    socio = prestamo.socio

    return {
        "id": formatear_id(PREFIJOS["prestamo"], prestamo.id),
        "libroId": formatear_id(PREFIJOS["libro"], libro.id) if libro else None,
        "libroTitulo": libro.titulo if libro else "",
        "copiaId": formatear_id(PREFIJOS["copia"], prestamo.copia_id),
        "prestatario": (
            f"{socio.apellido}, {socio.nombre}" if socio else ""
        ),
        "socioId": formatear_id(PREFIJOS["socio"], prestamo.id_socio),
        "fechaPrestamo": _iso(prestamo.fecha_prestamo),
        "fechaLimite": _iso(prestamo.fecha_limite),
        "fechaDevolucion": _iso(prestamo.fecha_devolucion),
        "estado": estado,
        "turnoAdmin": turno_admin(prestamo.usuario.turno if prestamo.usuario else None),
    }


def dano_out(dano: Dano) -> dict:
    copia = dano.copia
    libro = copia.libro if copia else None
    socio = dano.socio

    return {
        "id": formatear_id(PREFIJOS["dano"], dano.id),
        "libroId": formatear_id(PREFIJOS["libro"], libro.id) if libro else None,
        "libroTitulo": libro.titulo if libro else "",
        "copiaId": formatear_id(PREFIJOS["copia"], dano.copia_id),
        "responsable": (
            f"{socio.apellido}, {socio.nombre}" if socio else ""
        ),
        "socioId": formatear_id(PREFIJOS["socio"], dano.socio_id),
        "severidad": dano.severidad,
        "descripcion": dano.descripcion,
        "fecha": _iso(dano.fecha),
        "turnoAdmin": turno_admin(dano.usuario.turno if dano.usuario else None),
        "estadoPosterior": dano.estado_posterior,
    }


def auditoria_out(registro: Auditoria) -> dict:
    return {
        "id": formatear_id(PREFIJOS["auditoria"], registro.id),
        "fecha": _iso(registro.created_at),
        "admin": turno_admin(registro.usuario.turno if registro.usuario else None),
        "categoria": registro.categoria,
        "accion": registro.accion,
        "descripcion": registro.descripcion,
    }


def usuario_out(usuario) -> dict:
    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        "username": usuario.username,
        "turno": usuario.turno,
        "activo": usuario.activo,
        "turnoAdmin": turno_admin(usuario.turno),
    }
