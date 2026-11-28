from datetime import datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import Base


class Socio(Base):
    __tablename__ = "socios"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('estudiante', 'docente', 'otro')",
            name="ck_socios_tipo",
        ),
        CheckConstraint(
            "estado IN ('activo', 'suspendido', 'inactivo')",
            name="ck_socios_estado",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    apellido: Mapped[str] = mapped_column(String(100), nullable=False)
    dni: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), unique=True)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(
        String(20), default="activo", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )


class Autor(Base):
    __tablename__ = "autor"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre_apellido: Mapped[str] = mapped_column(String(200), nullable=False)
    tipo_autor: Mapped[str] = mapped_column(
        String(50), nullable=False, default="escritor"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    @property
    def nombre(self) -> str:
        """Primer nombre + nombres intermedios (todo menos la última palabra)."""
        partes = (self.nombre_apellido or "").split()
        if len(partes) <= 1:
            return partes[0] if partes else ""
        return " ".join(partes[:-1])

    @property
    def apellido(self) -> str:
        partes = (self.nombre_apellido or "").split()
        if len(partes) <= 1:
            return ""
        return partes[-1]


Index("ux_autor_nombre", func.lower(func.trim(Autor.nombre_apellido)), unique=True)


class Editorial(Base):
    __tablename__ = "editorial"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )


Index("ux_editorial_nombre", func.lower(func.trim(Editorial.nombre)), unique=True)


class Libro(Base):
    __tablename__ = "libros"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    titulo: Mapped[str] = mapped_column(String(300), nullable=False)
    subtitulo: Mapped[Optional[str]] = mapped_column(Text)
    id_autor: Mapped[Optional[int]] = mapped_column(ForeignKey("autor.id"))
    mencion_responsabilidad: Mapped[Optional[str]] = mapped_column(Text)
    edicion: Mapped[Optional[str]] = mapped_column(String(100))
    lugar_publicacion: Mapped[Optional[str]] = mapped_column(String(150))
    id_editorial: Mapped[Optional[int]] = mapped_column(ForeignKey("editorial.id"))
    anio_publicacion: Mapped[Optional[str]] = mapped_column(String(30))
    isbn: Mapped[Optional[str]] = mapped_column(String(25), unique=True)
    paginas: Mapped[Optional[str]] = mapped_column(String(30))
    serie: Mapped[Optional[str]] = mapped_column(Text)
    materias: Mapped[Optional[str]] = mapped_column(Text)
    genero_clasificacion: Mapped[Optional[str]] = mapped_column(Text)
    colaboradores: Mapped[Optional[str]] = mapped_column(Text)
    nivel: Mapped[Optional[str]] = mapped_column(String(100))
    resumen: Mapped[Optional[str]] = mapped_column(Text)
    contenido: Mapped[Optional[str]] = mapped_column(Text)
    idioma: Mapped[Optional[str]] = mapped_column(String(20))

    # ── Campos propios de la ficha del frontend ──
    categoria: Mapped[Optional[str]] = mapped_column(Text)
    ubicacion: Mapped[Optional[str]] = mapped_column(String(120))
    portada_url: Mapped[Optional[str]] = mapped_column(Text)
    inventario: Mapped[Optional[str]] = mapped_column(String(30))
    clasificacion: Mapped[Optional[str]] = mapped_column(String(100))
    libristica: Mapped[Optional[str]] = mapped_column(Text)
    tomo: Mapped[Optional[str]] = mapped_column(String(30))
    temas: Mapped[Optional[str]] = mapped_column(Text)
    termino_materia: Mapped[Optional[str]] = mapped_column(Text)
    coleccion_personal: Mapped[Optional[str]] = mapped_column(String(200))
    coleccion_institucional: Mapped[Optional[str]] = mapped_column(String(200))
    nota_general: Mapped[Optional[str]] = mapped_column(Text)
    nota_contenido: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    autor_detalle: Mapped[Optional["Autor"]] = relationship(foreign_keys=[id_autor])
    editorial_detalle: Mapped[Optional["Editorial"]] = relationship(
        foreign_keys=[id_editorial]
    )
    copias: Mapped[list["Copia"]] = relationship(
        back_populates="libro", cascade="all, delete-orphan"
    )
    autores_detalle: Mapped[list["LibroAutor"]] = relationship(
        back_populates="libro",
        cascade="all, delete-orphan",
        order_by="LibroAutor.id",
    )


class LibroAutor(Base):
    """Relación libro ↔ autor con rol (principal, secundario, institucional)."""

    __tablename__ = "libro_autor"
    __table_args__ = (
        UniqueConstraint("libro_id", "autor_id", name="ux_libro_autor"),
        CheckConstraint(
            "rol IN ('principal', 'secundario', 'institucional')",
            name="ck_libro_autor_rol",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    libro_id: Mapped[int] = mapped_column(
        ForeignKey("libros.id", ondelete="CASCADE"), nullable=False
    )
    autor_id: Mapped[int] = mapped_column(
        ForeignKey("autor.id", ondelete="CASCADE"), nullable=False
    )
    rol: Mapped[str] = mapped_column(
        String(20), default="principal", nullable=False
    )

    libro: Mapped["Libro"] = relationship(back_populates="autores_detalle")
    autor: Mapped["Autor"] = relationship()


class Copia(Base):
    """Copia física de un libro (ejemplar con inventario y estado)."""

    __tablename__ = "copias"
    __table_args__ = (
        CheckConstraint(
            "modalidad IS NULL OR modalidad IN ('domicilio', 'sala', 'no disponible')",
            name="ck_copias_modalidad",
        ),
        CheckConstraint(
            "estado IN ('disponible', 'prestado', 'dañado', 'perdido')",
            name="ck_copias_estado",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    libro_id: Mapped[int] = mapped_column(ForeignKey("libros.id"), nullable=False)
    inventario_num: Mapped[Optional[str]] = mapped_column(String(30), unique=True)
    clasificacion: Mapped[Optional[str]] = mapped_column(String(60))
    signatura: Mapped[Optional[str]] = mapped_column(String(10))
    modalidad: Mapped[Optional[str]] = mapped_column(String(20))
    estado: Mapped[str] = mapped_column(
        String(20), default="disponible", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    libro: Mapped["Libro"] = relationship(back_populates="copias")


class Prestamo(Base):
    __tablename__ = "prestamo"
    __table_args__ = (
        CheckConstraint("fecha_limite >= fecha_prestamo", name="ck_prestamo_fechas"),
        CheckConstraint(
            "estado IN ('prestado', 'devuelto', 'moroso')",
            name="ck_prestamo_estado",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    fecha_prestamo: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fecha_limite: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fecha_devolucion: Mapped[Optional[datetime]] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(
        String(20), default="prestado", nullable=False
    )
    id_socio: Mapped[int] = mapped_column(ForeignKey("socios.id"), nullable=False)
    copia_id: Mapped[int] = mapped_column(ForeignKey("copias.id"), nullable=False)
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    socio: Mapped["Socio"] = relationship(foreign_keys=[id_socio])
    copia: Mapped["Copia"] = relationship(foreign_keys=[copia_id])
    usuario: Mapped["Usuario"] = relationship(
        foreign_keys=[id_usuario], back_populates="prestamos"
    )

    @property
    def libro(self) -> Optional["Libro"]:
        return self.copia.libro if self.copia else None


class Dano(Base):
    """Registro de daño físico a una copia de libro."""

    __tablename__ = "danos"
    __table_args__ = (
        CheckConstraint(
            "severidad IN ('leve', 'moderado', 'catastrofico')",
            name="ck_danos_severidad",
        ),
        CheckConstraint(
            "estado_posterior IS NULL OR estado_posterior IN ('disponible', 'mantenimiento')",
            name="ck_danos_estado_posterior",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    copia_id: Mapped[int] = mapped_column(ForeignKey("copias.id"), nullable=False)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"), nullable=False)
    severidad: Mapped[str] = mapped_column(String(20), nullable=False)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    fecha: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    estado_posterior: Mapped[Optional[str]] = mapped_column(String(20))
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    copia: Mapped["Copia"] = relationship(foreign_keys=[copia_id])
    socio: Mapped["Socio"] = relationship(foreign_keys=[socio_id])
    usuario: Mapped["Usuario"] = relationship(
        foreign_keys=[id_usuario], back_populates="danos"
    )

    @property
    def libro(self) -> Optional["Libro"]:
        return self.copia.libro if self.copia else None


class Usuario(Base):
    """Solo 2 filas fijas: mañana y tarde."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    turno: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(default=True, nullable=False)

    prestamos: Mapped[list["Prestamo"]] = relationship(back_populates="usuario")
    danos: Mapped[list["Dano"]] = relationship(back_populates="usuario")
    auditorias: Mapped[list["Auditoria"]] = relationship(back_populates="usuario")


class Auditoria(Base):
    """Log semántico de acciones, tal como lo consume el frontend."""

    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    categoria: Mapped[str] = mapped_column(String(40), nullable=False)
    accion: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str] = mapped_column(Text, default="", nullable=False)
    id_usuario: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    usuario: Mapped[Optional["Usuario"]] = relationship(back_populates="auditorias")
