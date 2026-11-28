from __future__ import annotations

import warnings
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic.warnings import UnsupportedFieldAttributeWarning
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import Base, engine, get_db
from app.dependencies import get_turno_actual, get_turno_opcional
from app.models import (
    Auditoria,
    Autor,
    Copia,
    Dano,
    Editorial,
    Libro,
    LibroAutor,
    Prestamo,
    Socio,
    Usuario,
)
from app.schemas import (
    AuditoriaCreate,
    AutorCreate,
    AutorUpdate,
    CopiaCreate,
    CopiaUpdate,
    DanoCreate,
    DanoUpdate,
    EditorialCreate,
    EditorialUpdate,
    LibroCreate,
    LibroUpdate,
    LoginRequest,
    PrestamoCreate,
    PrestamoUpdate,
    SocioCreate,
    SocioUpdate,
    UsuarioCreate,
    UsuarioUpdate,
)
from app.security import hash_password, normalizar_credencial, verify_password
from app.serializers import (
    auditoria_out,
    autor_out,
    copia_out,
    dano_out,
    editorial_out,
    libro_out,
    prestamo_out,
    socio_out,
    turno_admin,
    usuario_out,
)
from app.utils.ids import PREFIJOS, parsear_id

# FastAPI copia el modelo de entrada y Pydantic 2.14 avisa que los alias
# "no tienen efecto" en esa copia temporal. Los alias sí funcionan; se
# silencia para no llenar la consola en cada request.
warnings.filterwarnings("ignore", category=UnsupportedFieldAttributeWarning)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    print(">>> [STARTUP] SIP-Escuela API arrancada y escuchando")
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="SIP-Escuela API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

LIMITES_PRESTAMOS = {"estudiante": 1, "docente": 3, "otro": 1}
DIAS_PRESTAMO = 7


# ── Helpers ─────────────────────────────────────────────

def _limpiar(valor) -> str | None:
    if valor is None:
        return None
    valor = " ".join(str(valor).split()).strip()
    return valor or None


def _pid(valor: str, tipo: str) -> int:
    try:
        numero = parsear_id(valor, PREFIJOS[tipo])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if numero is None:
        raise HTTPException(status_code=422, detail="ID vacío")
    return numero


def _get_or_create_autor(db: Session, nombre: str | None) -> Autor | None:
    nombre = _limpiar(nombre)
    if not nombre:
        return None
    existente = (
        db.query(Autor)
        .filter(func.lower(Autor.nombre_apellido) == nombre.lower())
        .first()
    )
    if existente:
        return existente
    autor = Autor(nombre_apellido=nombre, tipo_autor="escritor")
    db.add(autor)
    db.flush()
    return autor


def _get_or_create_editorial(db: Session, nombre: str | None) -> Editorial | None:
    nombre = _limpiar(nombre)
    if not nombre:
        return None
    existente = (
        db.query(Editorial)
        .filter(func.lower(Editorial.nombre) == nombre.lower())
        .first()
    )
    if existente:
        return existente
    editorial = Editorial(nombre=nombre)
    db.add(editorial)
    db.flush()
    return editorial


def _componer_nombre_apellido(nombre: str | None, apellido: str | None) -> str | None:
    partes = [p for p in (_limpiar(nombre), _limpiar(apellido)) if p]
    return _limpiar(" ".join(partes)) if partes else None


def _nuevo_inventario(db: Session, libro_id: int) -> str:
    base = f"INV-{libro_id:04d}"
    indice = db.query(Copia).filter(Copia.libro_id == libro_id).count() + 1
    while db.query(Copia).filter(Copia.inventario_num == f"{base}{indice:03d}").first():
        indice += 1
    return f"{base}{indice:03d}"


def _libro_query(db: Session):
    return db.query(Libro).options(
        selectinload(Libro.copias),
        selectinload(Libro.autor_detalle),
        selectinload(Libro.editorial_detalle),
        selectinload(Libro.autores_detalle).selectinload(LibroAutor.autor),
    )


def _cargar_libro(db: Session, libro_id: int) -> Libro | None:
    return _libro_query(db).filter(Libro.id == libro_id).first()


def _prestamo_query(db: Session):
    return db.query(Prestamo).options(
        selectinload(Prestamo.socio),
        selectinload(Prestamo.usuario),
        selectinload(Prestamo.copia).selectinload(Copia.libro),
    )


def _cargar_prestamo(db: Session, prestamo_id: int) -> Prestamo | None:
    return _prestamo_query(db).filter(Prestamo.id == prestamo_id).first()


def _dano_query(db: Session):
    return db.query(Dano).options(
        selectinload(Dano.socio),
        selectinload(Dano.usuario),
        selectinload(Dano.copia).selectinload(Copia.libro),
    )


def _cargar_dano(db: Session, dano_id: int) -> Dano | None:
    return _dano_query(db).filter(Dano.id == dano_id).first()


CAMPOS_LIBRO = {
    "titulo": "titulo",
    "subtitulo": "subtitulo",
    "categoria": "categoria",
    "ubicacion": "ubicacion",
    "isbn": "isbn",
    "edicion": "edicion",
    "inventario": "inventario",
    "clasificacion": "clasificacion",
    "libristica": "libristica",
    "tomo": "tomo",
    "mencion_responsabilidad": "mencion_responsabilidad",
    "colaboradores": "colaboradores",
    "nivel": "nivel",
    "idioma": "idioma",
    "lugar_publicacion": "lugar_publicacion",
    "temas": "temas",
    "termino_materia": "termino_materia",
    "coleccion_personal": "coleccion_personal",
    "coleccion_institucional": "coleccion_institucional",
    "nota_general": "nota_general",
    "nota_contenido": "nota_contenido",
    "extension": "paginas",
    "fecha_publicacion": "anio_publicacion",
}


def _aplicar_campos_libro(libro: Libro, data: LibroCreate | LibroUpdate) -> None:
    campos = data.model_dump(exclude_unset=True)

    if "portada_url" in campos:
        libro.portada_url = campos.pop("portada_url") or None
    if "titulo" in campos:
        titulo = _limpiar(campos.pop("titulo"))
        if not titulo:
            raise HTTPException(status_code=422, detail="El título es obligatorio")
        libro.titulo = titulo

    for origen, destino in CAMPOS_LIBRO.items():
        if origen == "titulo" or origen not in campos:
            continue
        setattr(libro, destino, _limpiar(campos[origen]))


def _sincronizar_autores(
    db: Session,
    libro: Libro,
    autores: list | None,
    autor_texto: str | None,
) -> None:
    entradas: list[tuple[str, str]] = []
    if autores:
        for entrada in autores:
            nombre = _limpiar(entrada.nombre)
            if nombre:
                entradas.append((nombre, entrada.rol))
    elif autor_texto:
        nombre = _limpiar(autor_texto)
        if nombre:
            entradas.append((nombre, "principal"))

    libro.autores_detalle.clear()
    db.flush()

    vistos: set[str] = set()
    for nombre, rol in entradas:
        clave = nombre.lower()
        if clave in vistos:
            continue
        vistos.add(clave)
        autor = _get_or_create_autor(db, nombre)
        db.add(
            LibroAutor(libro_id=libro.id, autor_id=autor.id, rol=rol)
        )

    if entradas:
        principal = _get_or_create_autor(db, entradas[0][0])
        libro.id_autor = principal.id if principal else None
    else:
        libro.id_autor = None


def _aplicar_copias(db: Session, libro: Libro, copias: list) -> None:
    existentes = {copia.id: copia for copia in libro.copias}
    mantener: set[int] = set()

    for entrada in copias:
        copia = None
        if entrada.id:
            try:
                numero = parsear_id(entrada.id, PREFIJOS["copia"])
            except ValueError:
                numero = None
            if numero is not None:
                copia = existentes.get(numero)

        if copia is None:
            inventario = _limpiar(entrada.inventario_num) or _nuevo_inventario(
                db, libro.id
            )
            copia = Copia(
                libro_id=libro.id,
                inventario_num=inventario,
                clasificacion=_limpiar(entrada.clasificacion),
                signatura=_limpiar(entrada.signatura),
                modalidad=entrada.modalidad,
                estado=entrada.estado,
            )
            db.add(copia)
            db.flush()
        else:
            if entrada.inventario_num is not None:
                copia.inventario_num = _limpiar(entrada.inventario_num)
            if entrada.clasificacion is not None:
                copia.clasificacion = _limpiar(entrada.clasificacion)
            if entrada.signatura is not None:
                copia.signatura = _limpiar(entrada.signatura)
            if entrada.modalidad is not None:
                copia.modalidad = entrada.modalidad
            copia.estado = entrada.estado

        mantener.add(copia.id)

    for copia_id, copia in existentes.items():
        if copia_id in mantener:
            continue
        en_uso = (
            db.query(Prestamo).filter(Prestamo.copia_id == copia_id).count()
            + db.query(Dano).filter(Dano.copia_id == copia_id).count()
        )
        if en_uso:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"La copia {copia.inventario_num or copia_id} tiene "
                    "préstamos o daños asociados y no se puede eliminar"
                ),
            )
        db.delete(copia)


def _aplicar_estado_copia(copia: Copia, estado_posterior: str | None, severidad: str | None = None) -> None:
    if estado_posterior == "mantenimiento":
        copia.estado = "dañado"
    elif estado_posterior == "disponible":
        copia.estado = "disponible"
    elif severidad == "catastrofico":
        copia.estado = "dañado"


# ── Raíz ────────────────────────────────────────────────

@app.get("/")
def root():
    return {"message": "SIP-Escuela API funcionando"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ── Socios ──────────────────────────────────────────────

@app.get("/api/socios/")
def listar_socios(q: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Socio)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            or_(
                func.lower(Socio.nombre).like(like),
                func.lower(Socio.apellido).like(like),
                func.lower(Socio.dni).like(like),
                func.lower(Socio.email).like(like),
            )
        )
    socios = query.order_by(Socio.apellido, Socio.nombre).all()
    conteos = dict(
        db.query(Prestamo.id_socio, func.count(Prestamo.id))
        .filter(Prestamo.estado.in_(("prestado", "moroso")))
        .group_by(Prestamo.id_socio)
        .all()
    )
    return [socio_out(socio, conteos.get(socio.id, 0)) for socio in socios]


@app.get("/api/socios/{socio_id}")
def obtener_socio(socio_id: str, db: Session = Depends(get_db)):
    socio = db.get(Socio, _pid(socio_id, "socio"))
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    activos = (
        db.query(Prestamo)
        .filter(
            Prestamo.id_socio == socio.id,
            Prestamo.estado.in_(("prestado", "moroso")),
        )
        .count()
    )
    return socio_out(socio, activos)


@app.post("/api/socios/", status_code=201)
def crear_socio(data: SocioCreate, db: Session = Depends(get_db)):
    payload = data.model_dump()
    payload["dni"] = _limpiar(payload.get("dni"))
    payload["email"] = _limpiar(payload.get("email"))
    if not payload["dni"]:
        raise HTTPException(status_code=422, detail="El DNI es obligatorio")
    socio = Socio(**payload)
    db.add(socio)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Ya existe un socio con ese DNI o email"
        )
    db.refresh(socio)
    return socio_out(socio, 0)


@app.put("/api/socios/{socio_id}")
def actualizar_socio(
    socio_id: str, data: SocioUpdate, db: Session = Depends(get_db)
):
    socio = db.get(Socio, _pid(socio_id, "socio"))
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    payload = data.model_dump(exclude_unset=True)
    for campo in ("dni", "email"):
        if campo in payload:
            payload[campo] = _limpiar(payload[campo])
    if "dni" in payload and not payload["dni"]:
        raise HTTPException(status_code=422, detail="El DNI es obligatorio")
    for clave, valor in payload.items():
        setattr(socio, clave, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Ya existe un socio con ese DNI o email"
        )
    db.refresh(socio)
    activos = (
        db.query(Prestamo)
        .filter(
            Prestamo.id_socio == socio.id,
            Prestamo.estado.in_(("prestado", "moroso")),
        )
        .count()
    )
    return socio_out(socio, activos)


@app.delete("/api/socios/{socio_id}")
def eliminar_socio(socio_id: str, db: Session = Depends(get_db)):
    socio = db.get(Socio, _pid(socio_id, "socio"))
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    try:
        db.delete(socio)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="El socio tiene préstamos o daños asociados y no se puede eliminar",
        )
    return {"detail": "Socio eliminado"}


# ── Autores ─────────────────────────────────────────────

@app.get("/api/autores/")
def listar_autores(q: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Autor)
    if q:
        query = query.filter(
            func.lower(Autor.nombre_apellido).like(f"%{q.lower()}%")
        )
    return [autor_out(autor) for autor in query.order_by(Autor.nombre_apellido).all()]


@app.get("/api/autores/{autor_id}")
def obtener_autor(autor_id: str, db: Session = Depends(get_db)):
    autor = db.get(Autor, _pid(autor_id, "autor"))
    if not autor:
        raise HTTPException(status_code=404, detail="Autor no encontrado")
    return autor_out(autor)


@app.post("/api/autores/")
def crear_autor(
    data: AutorCreate, response: Response, db: Session = Depends(get_db)
):
    """Idempotente: si el autor ya existe devuelve 200; si se crea, 201."""
    nombre = _limpiar(data.nombre_apellido) or _componer_nombre_apellido(
        data.nombre, data.apellido
    )
    if not nombre:
        raise HTTPException(status_code=422, detail="Nombre del autor vacío")
    existente = (
        db.query(Autor)
        .filter(func.lower(Autor.nombre_apellido) == nombre.lower())
        .first()
    )
    if existente:
        response.status_code = 200
        return autor_out(existente)
    autor = Autor(nombre_apellido=nombre, tipo_autor=data.tipo_autor or "escritor")
    db.add(autor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existente = (
            db.query(Autor)
            .filter(func.lower(Autor.nombre_apellido) == nombre.lower())
            .first()
        )
        if existente:
            response.status_code = 200
            return autor_out(existente)
        raise HTTPException(status_code=409, detail="No se pudo crear el autor")
    db.refresh(autor)
    response.status_code = 201
    return autor_out(autor)


@app.put("/api/autores/{autor_id}")
def actualizar_autor(
    autor_id: str, data: AutorUpdate, db: Session = Depends(get_db)
):
    autor = db.get(Autor, _pid(autor_id, "autor"))
    if not autor:
        raise HTTPException(status_code=404, detail="Autor no encontrado")

    campos = data.model_dump(exclude_unset=True)
    if "nombre_apellido" in campos and campos["nombre_apellido"]:
        autor.nombre_apellido = _limpiar(campos["nombre_apellido"])
    elif "nombre" in campos or "apellido" in campos:
        actual = (autor.nombre_apellido or "").split()
        if len(actual) > 1:
            nombre_actual, apellido_actual = " ".join(actual[:-1]), actual[-1]
        elif actual:
            nombre_actual, apellido_actual = actual[0], ""
        else:
            nombre_actual, apellido_actual = "", ""
        autor.nombre_apellido = _componer_nombre_apellido(
            campos.get("nombre", nombre_actual),
            campos.get("apellido", apellido_actual),
        ) or autor.nombre_apellido
    if campos.get("tipo_autor"):
        autor.tipo_autor = campos["tipo_autor"]

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Ya existe un autor con ese nombre"
        )
    db.refresh(autor)
    return autor_out(autor)


@app.delete("/api/autores/{autor_id}")
def eliminar_autor(autor_id: str, db: Session = Depends(get_db)):
    autor = db.get(Autor, _pid(autor_id, "autor"))
    if not autor:
        raise HTTPException(status_code=404, detail="Autor no encontrado")
    en_uso = (
        db.query(Libro).filter(Libro.id_autor == autor.id).count()
        + db.query(LibroAutor).filter(LibroAutor.autor_id == autor.id).count()
    )
    if en_uso:
        raise HTTPException(
            status_code=409,
            detail=f"El autor está en uso por {en_uso} libro(s)",
        )
    db.delete(autor)
    db.commit()
    return {"detail": "Autor eliminado"}


# ── Editoriales ─────────────────────────────────────────

@app.get("/api/editoriales/")
def listar_editoriales(q: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Editorial)
    if q:
        query = query.filter(func.lower(Editorial.nombre).like(f"%{q.lower()}%"))
    return [
        editorial_out(editorial)
        for editorial in query.order_by(Editorial.nombre).all()
    ]


@app.get("/api/editoriales/{editorial_id}")
def obtener_editorial(editorial_id: str, db: Session = Depends(get_db)):
    editorial = db.get(Editorial, _pid(editorial_id, "editorial"))
    if not editorial:
        raise HTTPException(status_code=404, detail="Editorial no encontrada")
    return editorial_out(editorial)


@app.post("/api/editoriales/")
def crear_editorial(
    data: EditorialCreate, response: Response, db: Session = Depends(get_db)
):
    """Idempotente: si la editorial ya existe devuelve 200; si se crea, 201."""
    nombre = _limpiar(data.nombre)
    if not nombre:
        raise HTTPException(status_code=422, detail="Nombre vacío")
    existente = (
        db.query(Editorial)
        .filter(func.lower(Editorial.nombre) == nombre.lower())
        .first()
    )
    if existente:
        response.status_code = 200
        return editorial_out(existente)
    editorial = Editorial(nombre=nombre)
    db.add(editorial)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existente = (
            db.query(Editorial)
            .filter(func.lower(Editorial.nombre) == nombre.lower())
            .first()
        )
        if existente:
            response.status_code = 200
            return editorial_out(existente)
        raise HTTPException(
            status_code=409, detail="No se pudo crear la editorial"
        )
    db.refresh(editorial)
    response.status_code = 201
    return editorial_out(editorial)


@app.put("/api/editoriales/{editorial_id}")
def actualizar_editorial(
    editorial_id: str, data: EditorialUpdate, db: Session = Depends(get_db)
):
    editorial = db.get(Editorial, _pid(editorial_id, "editorial"))
    if not editorial:
        raise HTTPException(status_code=404, detail="Editorial no encontrada")
    nombre = _limpiar(data.nombre)
    if nombre:
        editorial.nombre = nombre
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Ya existe una editorial con ese nombre"
        )
    db.refresh(editorial)
    return editorial_out(editorial)


@app.delete("/api/editoriales/{editorial_id}")
def eliminar_editorial(editorial_id: str, db: Session = Depends(get_db)):
    editorial = db.get(Editorial, _pid(editorial_id, "editorial"))
    if not editorial:
        raise HTTPException(status_code=404, detail="Editorial no encontrada")
    en_uso = db.query(Libro).filter(Libro.id_editorial == editorial.id).count()
    if en_uso:
        raise HTTPException(
            status_code=409,
            detail=f"La editorial está en uso por {en_uso} libro(s)",
        )
    db.delete(editorial)
    db.commit()
    return {"detail": "Editorial eliminada"}


# ── Libros ──────────────────────────────────────────────

@app.get("/api/libros/")
def listar_libros(q: str | None = None, db: Session = Depends(get_db)):
    query = _libro_query(db)
    if q:
        like = f"%{q.lower()}%"
        query = query.outerjoin(Autor, Libro.id_autor == Autor.id).filter(
            or_(
                func.lower(Libro.titulo).like(like),
                func.lower(Libro.isbn).like(like),
                func.lower(Libro.serie).like(like),
                func.lower(Libro.materias).like(like),
                func.lower(Libro.categoria).like(like),
                func.lower(Autor.nombre_apellido).like(like),
            )
        )
    return [libro_out(libro) for libro in query.order_by(Libro.titulo).all()]


@app.get("/api/libros/{libro_id}")
def obtener_libro(libro_id: str, db: Session = Depends(get_db)):
    libro = _cargar_libro(db, _pid(libro_id, "libro"))
    if not libro:
        raise HTTPException(status_code=404, detail="Libro no encontrado")
    return libro_out(libro)


@app.post("/api/libros/", status_code=201)
def crear_libro(data: LibroCreate, db: Session = Depends(get_db)):
    titulo = _limpiar(data.titulo)
    if not titulo:
        raise HTTPException(status_code=422, detail="El título es obligatorio")

    libro = Libro(titulo=titulo)
    _aplicar_campos_libro(libro, data)
    db.add(libro)

    try:
        db.flush()

        editorial = _get_or_create_editorial(db, data.editorial)
        libro.id_editorial = editorial.id if editorial else None

        _sincronizar_autores(db, libro, data.autores, data.autor)

        if data.copias:
            _aplicar_copias(db, libro, data.copias)
        else:
            db.add(
                Copia(
                    libro_id=libro.id,
                    inventario_num=_nuevo_inventario(db, libro.id),
                    estado="disponible",
                )
            )

        libro_id = libro.id
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="ISBN duplicado o inventario duplicado"
        )

    libro = _cargar_libro(db, libro_id)
    return libro_out(libro)


@app.put("/api/libros/{libro_id}")
def actualizar_libro(
    libro_id: str, data: LibroUpdate, db: Session = Depends(get_db)
):
    libro = _cargar_libro(db, _pid(libro_id, "libro"))
    if not libro:
        raise HTTPException(status_code=404, detail="Libro no encontrado")

    campos = data.model_dump(exclude_unset=True)
    numero = libro.id

    try:
        _aplicar_campos_libro(libro, data)

        if "editorial" in campos:
            editorial = _get_or_create_editorial(db, data.editorial)
            libro.id_editorial = editorial.id if editorial else None

        if "autores" in campos or "autor" in campos:
            _sincronizar_autores(
                db,
                libro,
                data.autores if "autores" in campos else None,
                data.autor if "autor" in campos else None,
            )

        if data.copias is not None:
            _aplicar_copias(db, libro, data.copias)

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="ISBN duplicado o inventario duplicado"
        )

    libro = _cargar_libro(db, numero)
    return libro_out(libro)


@app.delete("/api/libros/{libro_id}")
def eliminar_libro(libro_id: str, db: Session = Depends(get_db)):
    libro = db.get(Libro, _pid(libro_id, "libro"))
    if not libro:
        raise HTTPException(status_code=404, detail="Libro no encontrado")

    copias_ids = [copia.id for copia in libro.copias]
    if copias_ids:
        en_uso = (
            db.query(Prestamo).filter(Prestamo.copia_id.in_(copias_ids)).count()
            + db.query(Dano).filter(Dano.copia_id.in_(copias_ids)).count()
        )
        if en_uso:
            raise HTTPException(
                status_code=409,
                detail=(
                    "El libro tiene copias con préstamos o daños asociados "
                    "y no se puede eliminar"
                ),
            )

    db.delete(libro)
    db.commit()
    return {"detail": "Libro eliminado"}


# ── Copias ──────────────────────────────────────────────

@app.get("/api/copias/")
def listar_copias(libro_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Copia)
    if libro_id:
        query = query.filter(Copia.libro_id == _pid(libro_id, "libro"))
    return [copia_out(copia) for copia in query.order_by(Copia.id).all()]


@app.post("/api/copias/", status_code=201)
def crear_copia(data: CopiaCreate, db: Session = Depends(get_db)):
    libro = db.get(Libro, data.libro_id)
    if not libro:
        raise HTTPException(status_code=404, detail="Libro no encontrado")
    inventario = _limpiar(data.inventario_num) or _nuevo_inventario(db, libro.id)
    copia = Copia(
        libro_id=libro.id,
        inventario_num=inventario,
        clasificacion=_limpiar(data.clasificacion),
        signatura=_limpiar(data.signatura),
        modalidad=data.modalidad,
        estado=data.estado,
    )
    db.add(copia)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Número de inventario duplicado"
        )
    db.refresh(copia)
    return copia_out(copia)


@app.put("/api/copias/{copia_id}")
def actualizar_copia(
    copia_id: str, data: CopiaUpdate, db: Session = Depends(get_db)
):
    copia = db.get(Copia, _pid(copia_id, "copia"))
    if not copia:
        raise HTTPException(status_code=404, detail="Copia no encontrada")
    payload = data.model_dump(exclude_unset=True)
    if "inventario_num" in payload:
        payload["inventario_num"] = _limpiar(payload["inventario_num"])
    for clave, valor in payload.items():
        setattr(copia, clave, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Número de inventario duplicado"
        )
    db.refresh(copia)
    return copia_out(copia)


@app.delete("/api/copias/{copia_id}")
def eliminar_copia(copia_id: str, db: Session = Depends(get_db)):
    copia = db.get(Copia, _pid(copia_id, "copia"))
    if not copia:
        raise HTTPException(status_code=404, detail="Copia no encontrada")
    try:
        db.delete(copia)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="La copia tiene préstamos o daños asociados y no se puede eliminar",
        )
    return {"detail": "Copia eliminada"}


# ── Prestamos ───────────────────────────────────────────

@app.get("/api/prestamos/")
def listar_prestamos(
    estado: str | None = None,
    socio_id: str | None = None,
    db: Session = Depends(get_db),
):
    query = _prestamo_query(db)
    if socio_id:
        query = query.filter(Prestamo.id_socio == _pid(socio_id, "socio"))
    prestamos = query.order_by(Prestamo.id.desc()).all()
    salida = [prestamo_out(prestamo) for prestamo in prestamos]
    if estado:
        salida = [p for p in salida if p["estado"] == estado]
    return salida


@app.get("/api/prestamos/{prestamo_id}")
def obtener_prestamo(prestamo_id: str, db: Session = Depends(get_db)):
    prestamo = _cargar_prestamo(db, _pid(prestamo_id, "prestamo"))
    if not prestamo:
        raise HTTPException(status_code=404, detail="Prestamo no encontrado")
    return prestamo_out(prestamo)


@app.post("/api/prestamos/", status_code=201)
def crear_prestamo(
    data: PrestamoCreate,
    usuario: Usuario = Depends(get_turno_actual),
    db: Session = Depends(get_db),
):
    socio = db.get(Socio, data.socio_id)
    if not socio:
        raise HTTPException(status_code=404, detail="Socio no encontrado")
    if socio.estado != "activo":
        raise HTTPException(
            status_code=409,
            detail=f"El socio está {socio.estado} y no puede recibir préstamos",
        )

    copia = db.get(Copia, data.copia_id)
    if not copia:
        raise HTTPException(status_code=404, detail="Copia no encontrada")
    if copia.estado != "disponible":
        raise HTTPException(
            status_code=409,
            detail=f"La copia no está disponible (estado: {copia.estado})",
        )

    limite = LIMITES_PRESTAMOS.get(socio.tipo, 1)
    activos = (
        db.query(Prestamo)
        .filter(
            Prestamo.id_socio == socio.id,
            Prestamo.estado.in_(("prestado", "moroso")),
        )
        .count()
    )
    if activos >= limite:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Límite alcanzado: el socio ya tiene {activos} de "
                f"{limite} préstamo(s) activo(s) permitido(s)"
            ),
        )

    ahora = datetime.now()
    prestamo = Prestamo(
        fecha_prestamo=data.fecha_prestamo or ahora,
        fecha_limite=data.fecha_limite or (ahora + timedelta(days=DIAS_PRESTAMO)),
        estado=data.estado,
        id_socio=socio.id,
        copia_id=copia.id,
        id_usuario=usuario.id,
    )
    copia.estado = "prestado"
    db.add(prestamo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Dato inválido")
    db.refresh(prestamo)
    prestamo = _cargar_prestamo(db, prestamo.id)
    return prestamo_out(prestamo)


@app.put("/api/prestamos/{prestamo_id}")
def actualizar_prestamo(
    prestamo_id: str, data: PrestamoUpdate, db: Session = Depends(get_db)
):
    prestamo = _cargar_prestamo(db, _pid(prestamo_id, "prestamo"))
    if not prestamo:
        raise HTTPException(status_code=404, detail="Prestamo no encontrado")

    campos = data.model_dump(exclude_unset=True)

    if "copia_id" in campos and campos["copia_id"] != prestamo.copia_id:
        nueva = db.get(Copia, campos["copia_id"])
        if not nueva:
            raise HTTPException(status_code=404, detail="Copia no encontrada")
        if nueva.estado != "disponible":
            raise HTTPException(
                status_code=409,
                detail=f"La copia no está disponible (estado: {nueva.estado})",
            )
        if prestamo.copia and prestamo.estado != "devuelto":
            prestamo.copia.estado = "disponible"
        nueva.estado = "prestado"
        prestamo.copia_id = nueva.id

    if campos.get("fecha_devolucion") is not None:
        prestamo.fecha_devolucion = campos["fecha_devolucion"]
    if campos.get("fecha_limite") is not None:
        prestamo.fecha_limite = campos["fecha_limite"]
    if campos.get("estado") is not None:
        prestamo.estado = campos["estado"]

    if prestamo.estado == "devuelto":
        if not prestamo.fecha_devolucion:
            prestamo.fecha_devolucion = datetime.now()
        if prestamo.copia:
            prestamo.copia.estado = "disponible"
    elif prestamo.copia:
        prestamo.copia.estado = "prestado"

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Dato inválido")
    db.refresh(prestamo)
    prestamo = _cargar_prestamo(db, prestamo.id)
    return prestamo_out(prestamo)


@app.delete("/api/prestamos/{prestamo_id}")
def eliminar_prestamo(prestamo_id: str, db: Session = Depends(get_db)):
    prestamo = db.get(Prestamo, _pid(prestamo_id, "prestamo"))
    if not prestamo:
        raise HTTPException(status_code=404, detail="Prestamo no encontrado")
    if prestamo.estado != "devuelto" and prestamo.copia:
        prestamo.copia.estado = "disponible"
    db.delete(prestamo)
    db.commit()
    return {"detail": "Prestamo eliminado"}


# ── Danos ───────────────────────────────────────────────

@app.get("/api/danos/")
def listar_danos(db: Session = Depends(get_db)):
    return [
        dano_out(dano)
        for dano in _dano_query(db).order_by(Dano.id.desc()).all()
    ]


@app.post("/api/danos/", status_code=201)
def crear_dano(
    data: DanoCreate,
    usuario: Usuario = Depends(get_turno_actual),
    db: Session = Depends(get_db),
):
    copia = db.get(Copia, data.copia_id)
    if not copia:
        raise HTTPException(status_code=404, detail="Copia no encontrada")
    if not db.get(Socio, data.socio_id):
        raise HTTPException(status_code=404, detail="Socio no encontrado")

    dano = Dano(
        copia_id=copia.id,
        socio_id=data.socio_id,
        severidad=data.severidad,
        descripcion=data.descripcion,
        fecha=data.fecha or datetime.now(),
        estado_posterior=data.estado_posterior,
        id_usuario=usuario.id,
    )
    _aplicar_estado_copia(copia, data.estado_posterior, data.severidad)
    db.add(dano)
    db.commit()
    db.refresh(dano)
    dano = _cargar_dano(db, dano.id)
    return dano_out(dano)


@app.put("/api/danos/{dano_id}")
def actualizar_dano(
    dano_id: str, data: DanoUpdate, db: Session = Depends(get_db)
):
    dano = _cargar_dano(db, _pid(dano_id, "dano"))
    if not dano:
        raise HTTPException(status_code=404, detail="Daño no encontrado")
    campos = data.model_dump(exclude_unset=True)
    if campos.get("severidad") is not None:
        dano.severidad = campos["severidad"]
    if campos.get("descripcion") is not None:
        dano.descripcion = campos["descripcion"]
    if campos.get("fecha") is not None:
        dano.fecha = campos["fecha"]
    if "estado_posterior" in campos:
        dano.estado_posterior = campos["estado_posterior"]
        _aplicar_estado_copia(dano.copia, campos["estado_posterior"])
    db.commit()
    db.refresh(dano)
    dano = _cargar_dano(db, dano.id)
    return dano_out(dano)


@app.delete("/api/danos/{dano_id}")
def eliminar_dano(dano_id: str, db: Session = Depends(get_db)):
    dano = db.get(Dano, _pid(dano_id, "dano"))
    if not dano:
        raise HTTPException(status_code=404, detail="Daño no encontrado")
    if dano.copia:
        dano.copia.estado = "disponible"
    db.delete(dano)
    db.commit()
    return {"detail": "Daño eliminado"}


# ── Usuarios ────────────────────────────────────────────

@app.get("/api/usuarios/")
def listar_usuarios(db: Session = Depends(get_db)):
    return [usuario_out(u) for u in db.query(Usuario).order_by(Usuario.id).all()]


@app.get("/api/usuarios/{usuario_id}")
def obtener_usuario(usuario_id: int, db: Session = Depends(get_db)):
    usuario = db.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario_out(usuario)


@app.post("/api/usuarios/", status_code=201)
def crear_usuario(data: UsuarioCreate, db: Session = Depends(get_db)):
    if not data.turno:
        raise HTTPException(status_code=422, detail="El turno es obligatorio")
    usuario = Usuario(
        nombre=data.nombre,
        turno=data.turno,
        username=data.username or data.turno,
        password_hash=hash_password(data.contrasena or "1234"),
        activo=True,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="El turno ya existe")
    db.refresh(usuario)
    return usuario_out(usuario)


@app.put("/api/usuarios/{usuario_id}")
def actualizar_usuario(
    usuario_id: int, data: UsuarioUpdate, db: Session = Depends(get_db)
):
    usuario = db.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    campos = data.model_dump(exclude_unset=True)
    for clave in ("nombre", "turno", "username", "activo"):
        if campos.get(clave) is not None:
            setattr(usuario, clave, campos[clave])
    if campos.get("contrasena"):
        usuario.password_hash = hash_password(campos["contrasena"])

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="El turno ya existe")
    db.refresh(usuario)
    return usuario_out(usuario)


@app.delete("/api/usuarios/{usuario_id}")
def eliminar_usuario(usuario_id: int, db: Session = Depends(get_db)):
    usuario = db.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    try:
        db.delete(usuario)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="El usuario tiene registros asociados y no se puede eliminar",
        )
    return {"detail": "Usuario eliminado"}


# ── Autenticación ───────────────────────────────────────

@app.post("/api/auth/login")
def iniciar_sesion(data: LoginRequest, db: Session = Depends(get_db)):
    buscado = normalizar_credencial(data.usuario)
    candidato: Usuario | None = None
    for usuario in db.query(Usuario).filter(Usuario.activo == True).all():
        if (
            normalizar_credencial(usuario.username) == buscado
            or normalizar_credencial(usuario.turno) == buscado
        ):
            candidato = usuario
            break

    if not candidato or not verify_password(
        data.contrasena.strip(), candidato.password_hash
    ):
        raise HTTPException(
            status_code=401, detail="Usuario o contraseña incorrectos"
        )

    return {
        "usuario": usuario_out(candidato),
        "turno": candidato.turno,
        "turnoAdmin": turno_admin(candidato.turno),
    }


# ── Auditoría ───────────────────────────────────────────

@app.get("/api/auditoria/")
def listar_auditoria(
    skip: int = 0, limit: int = 200, db: Session = Depends(get_db)
):
    registros = (
        db.query(Auditoria)
        .options(selectinload(Auditoria.usuario))
        .order_by(Auditoria.created_at.desc(), Auditoria.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [auditoria_out(registro) for registro in registros]


@app.post("/api/auditoria/", status_code=201)
def crear_auditoria(
    data: AuditoriaCreate,
    usuario: Usuario | None = Depends(get_turno_opcional),
    db: Session = Depends(get_db),
):
    registro = Auditoria(
        categoria=_limpiar(data.categoria) or "Sistema",
        accion=_limpiar(data.accion) or "Acción",
        descripcion=_limpiar(data.descripcion) or "",
        id_usuario=usuario.id if usuario else None,
        created_at=data.fecha or datetime.now(),
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)
    registro = (
        db.query(Auditoria)
        .options(selectinload(Auditoria.usuario))
        .filter(Auditoria.id == registro.id)
        .first()
    )
    return auditoria_out(registro)


# ── Turnos ──────────────────────────────────────────────

@app.get("/api/turno/actual")
def obtener_turno_actual(usuario: Usuario = Depends(get_turno_actual)):
    return usuario_out(usuario)


@app.get("/api/turno/validar")
def validar_cambio(
    turno_nuevo: str, usuario_actual: Usuario = Depends(get_turno_actual)
):
    turno_nuevo = turno_nuevo.lower().strip()
    if turno_nuevo not in ("mañana", "tarde"):
        return {"permitido": False, "motivo": "Turno inválido"}

    ahora = datetime.now().hour
    if turno_nuevo == "tarde" and ahora < 13:
        return {"permitido": False, "motivo": "El turno tarde empieza a las 13:00"}
    if turno_nuevo == "mañana" and ahora >= 13:
        return {"permitido": False, "motivo": "El turno mañana terminó a las 13:00"}

    return {"permitido": True}
