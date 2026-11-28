from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.utils.ids import IdCopia, IdLibro, IdSocio

TipoSocio = Literal["estudiante", "docente", "otro"]
EstadoSocio = Literal["activo", "suspendido", "inactivo"]
Modalidad = Literal["domicilio", "sala", "no disponible"]
EstadoCopia = Literal["disponible", "prestado", "dañado", "perdido"]
EstadoPrestamo = Literal["prestado", "devuelto", "moroso"]
SeveridadDano = Literal["leve", "moderado", "catastrofico"]
EstadoPosterior = Literal["disponible", "mantenimiento"]
RolAutor = Literal["principal", "secundario", "institucional"]


class BaseSchema(BaseModel):
    """Acepta y emite camelCase, que es el contrato del frontend."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


# ── Socio ───────────────────────────────────────────────

class SocioCreate(BaseSchema):
    nombre: str
    apellido: str
    dni: str
    email: str | None = None
    tipo: TipoSocio
    estado: EstadoSocio = "activo"


class SocioUpdate(BaseSchema):
    nombre: str | None = None
    apellido: str | None = None
    dni: str | None = None
    email: str | None = None
    tipo: TipoSocio | None = None
    estado: EstadoSocio | None = None


# ── Autor ───────────────────────────────────────────────

class AutorCreate(BaseSchema):
    nombre: str | None = None
    apellido: str | None = None
    nombre_apellido: str | None = None
    tipo_autor: str | None = "escritor"


class AutorUpdate(BaseSchema):
    nombre: str | None = None
    apellido: str | None = None
    nombre_apellido: str | None = None
    tipo_autor: str | None = None


# ── Editorial ───────────────────────────────────────────

class EditorialCreate(BaseSchema):
    nombre: str


class EditorialUpdate(BaseSchema):
    nombre: str | None = None


# ── Copia ───────────────────────────────────────────────

class CopiaInput(BaseSchema):
    id: str | None = None
    inventario_num: str | None = None
    clasificacion: str | None = None
    signatura: str | None = None
    modalidad: Modalidad | None = None
    estado: EstadoCopia = "disponible"


class CopiaCreate(BaseSchema):
    libro_id: IdLibro
    inventario_num: str | None = None
    clasificacion: str | None = None
    signatura: str | None = None
    modalidad: Modalidad | None = None
    estado: EstadoCopia = "disponible"


class CopiaUpdate(BaseSchema):
    inventario_num: str | None = None
    clasificacion: str | None = None
    signatura: str | None = None
    modalidad: Modalidad | None = None
    estado: EstadoCopia | None = None


# ── Libro ───────────────────────────────────────────────

class AutorEntryInput(BaseSchema):
    nombre: str
    rol: RolAutor = "principal"


class LibroCreate(BaseSchema):
    titulo: str
    subtitulo: str | None = None
    autor: str | None = None
    autores: list[AutorEntryInput] = Field(default_factory=list)
    categoria: str | None = None
    ubicacion: str | None = None
    portada_url: str | None = None
    isbn: str | None = None
    editorial: str | None = None
    edicion: str | None = None
    extension: str | None = None
    inventario: str | None = None
    clasificacion: str | None = None
    libristica: str | None = None
    tomo: str | None = None
    mencion_responsabilidad: str | None = None
    colaboradores: str | None = None
    nivel: str | None = None
    idioma: str | None = None
    fecha_publicacion: str | None = None
    lugar_publicacion: str | None = None
    temas: str | None = None
    termino_materia: str | None = None
    coleccion_personal: str | None = None
    coleccion_institucional: str | None = None
    nota_general: str | None = None
    nota_contenido: str | None = None
    copias: list[CopiaInput] = Field(default_factory=list)


class LibroUpdate(BaseSchema):
    titulo: str | None = None
    subtitulo: str | None = None
    autor: str | None = None
    autores: list[AutorEntryInput] | None = None
    categoria: str | None = None
    ubicacion: str | None = None
    portada_url: str | None = None
    isbn: str | None = None
    editorial: str | None = None
    edicion: str | None = None
    extension: str | None = None
    inventario: str | None = None
    clasificacion: str | None = None
    libristica: str | None = None
    tomo: str | None = None
    mencion_responsabilidad: str | None = None
    colaboradores: str | None = None
    nivel: str | None = None
    idioma: str | None = None
    fecha_publicacion: str | None = None
    lugar_publicacion: str | None = None
    temas: str | None = None
    termino_materia: str | None = None
    coleccion_personal: str | None = None
    coleccion_institucional: str | None = None
    nota_general: str | None = None
    nota_contenido: str | None = None
    copias: list[CopiaInput] | None = None


# ── Prestamo ────────────────────────────────────────────

class PrestamoCreate(BaseSchema):
    socio_id: IdSocio
    copia_id: IdCopia
    fecha_prestamo: datetime | None = None
    fecha_limite: datetime | None = None
    estado: EstadoPrestamo = "prestado"


class PrestamoUpdate(BaseSchema):
    estado: EstadoPrestamo | None = None
    fecha_devolucion: datetime | None = None
    fecha_limite: datetime | None = None
    copia_id: IdCopia | None = None


# ── Dano ────────────────────────────────────────────────

class DanoCreate(BaseSchema):
    copia_id: IdCopia
    socio_id: IdSocio
    severidad: SeveridadDano
    descripcion: str
    fecha: datetime | None = None
    estado_posterior: EstadoPosterior | None = None


class DanoUpdate(BaseSchema):
    severidad: SeveridadDano | None = None
    descripcion: str | None = None
    fecha: datetime | None = None
    estado_posterior: EstadoPosterior | None = None


# ── Usuario ─────────────────────────────────────────────

class UsuarioCreate(BaseSchema):
    nombre: str
    turno: str | None = None
    username: str | None = None
    contrasena: str | None = None


class UsuarioUpdate(BaseSchema):
    nombre: str | None = None
    turno: str | None = None
    username: str | None = None
    contrasena: str | None = None
    activo: bool | None = None


class LoginRequest(BaseSchema):
    usuario: str
    contrasena: str


# ── Auditoria ───────────────────────────────────────────

class AuditoriaCreate(BaseSchema):
    categoria: str
    accion: str
    descripcion: str = ""
    admin: str | None = None
    fecha: datetime | None = None
