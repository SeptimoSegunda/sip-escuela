#!/usr/bin/env python
"""Test suite de la API SIP-Escuela (contrato del frontend).

Ejecuta con el servidor levantado:
    python -m uvicorn app.main:app --port 8000
    python test_api.py
"""
import os
import uuid
from urllib.parse import quote

import httpx

BASE_URL = os.environ.get("SIP_API_URL", "http://127.0.0.1:8000")
HEADERS = {"X-Active-Shift": "manana", "Content-Type": "application/json"}

RESULTADOS: list[tuple[str, bool]] = []


def req(method: str, path: str, **kwargs):
    headers = kwargs.pop("headers", HEADERS)
    return httpx.request(
        method, f"{BASE_URL}{path}", headers=headers, timeout=30, **kwargs
    )


def idp(valor: str) -> str:
    """Escapa IDs con prefijo (#P-1, #D-1) para la URL."""
    return quote(valor, safe="")


def check(nombre: str, condicion: bool, detalle: str = "") -> bool:
    estado = "[PASS]" if condicion else "[FAIL]"
    print(f"{estado} | {nombre}")
    if detalle and not condicion:
        print(f"       {detalle}")
    RESULTADOS.append((nombre, condicion))
    return condicion


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def _dni() -> str:
    return "9" + str(uuid.uuid4().int)[:7]


# ── Tests ────────────────────────────────────────────────

def test_root():
    r = req("GET", "/")
    check("Root responde", r.status_code == 200 and "funcionando" in r.json()["message"])


def test_turnos():
    r = req("GET", "/api/turno/actual", headers={"X-Active-Shift": "manana"})
    check(
        "Turno actual mañana",
        r.status_code == 200 and r.json()["turno"] == "mañana",
        r.text,
    )

    r = req("GET", "/api/turno/actual", headers={"X-Active-Shift": "Turno Tarde"})
    check(
        "Turno actual tarde (nombre largo)",
        r.status_code == 200 and r.json()["turno"] == "tarde",
        r.text,
    )

    r = req("GET", "/api/turno/actual", headers={})
    check("Turno sin header -> 400", r.status_code == 400)

    r = req("GET", "/api/turno/actual", headers={"X-Active-Shift": "noche"})
    check("Turno inválido -> 400", r.status_code == 400)


def test_auth():
    r = req(
        "POST",
        "/api/auth/login",
        json={"usuario": "mañana", "contrasena": "1234"},
    )
    ok = check(
        "Auth mañana",
        r.status_code == 200 and r.json()["turno"] == "mañana",
        r.text,
    )
    if ok:
        check("Auth turnoAdmin", r.json()["turnoAdmin"] == "Turno Mañana")
        check(
            "Auth no expone password_hash",
            "password_hash" not in r.json()["usuario"],
        )

    r = req(
        "POST",
        "/api/auth/login",
        json={"usuario": "manana", "contrasena": "1234"},
    )
    check(
        "Auth sin ñ / con mayúsculas",
        r.status_code == 200
        and r.json()["turno"] == "mañana",
        r.text,
    )

    r = req(
        "POST",
        "/api/auth/login",
        json={"usuario": "tarde", "contrasena": "1234"},
    )
    check(
        "Auth tarde",
        r.status_code == 200 and r.json()["turno"] == "tarde",
        r.text,
    )

    r = req(
        "POST",
        "/api/auth/login",
        json={"usuario": "mañana", "contrasena": "mala"},
    )
    check("Auth contraseña incorrecta -> 401", r.status_code == 401)

    r = req(
        "POST",
        "/api/auth/login",
        json={"usuario": "nadie", "contrasena": "1234"},
    )
    check("Auth usuario inexistente -> 401", r.status_code == 401)


def test_socios():
    dni = _dni()
    data = {
        "nombre": "Test",
        "apellido": "Socio",
        "dni": dni,
        "email": f"test.{_uid()}@test.com",
        "tipo": "estudiante",
    }
    r = req("POST", "/api/socios/", json=data)
    ok = check("Socio CREATE", r.status_code == 201, r.text)
    if not ok:
        return
    socio_id = r.json()["id"]
    check("Socio id con prefijo", socio_id.startswith("S-"), socio_id)

    r = req("POST", "/api/socios/", json={**data, "email": f"otro.{_uid()}@test.com"})
    check("Socio DNI duplicado -> 409", r.status_code == 409)

    r = req(
        "POST",
        "/api/socios/",
        json={"nombre": "Sin", "apellido": "Email", "dni": _dni(), "tipo": "otro"},
    )
    check("Socio sin email (opcional)", r.status_code == 201, r.text)
    if r.status_code == 201:
        req("DELETE", f"/api/socios/{idp(r.json()['id'])}")

    r = req("GET", f"/api/socios/?q={dni}")
    check(
        "Socio LIST con filtro",
        r.status_code == 200 and any(s["id"] == socio_id for s in r.json()),
    )

    r = req("GET", f"/api/socios/{idp(socio_id)}")
    check("Socio GET ONE", r.status_code == 200 and r.json()["dni"] == dni)

    r = req("PUT", f"/api/socios/{idp(socio_id)}", json={"nombre": "TestEditado"})
    check(
        "Socio UPDATE",
        r.status_code == 200 and r.json()["nombre"] == "TestEditado",
    )

    r = req("DELETE", f"/api/socios/{idp(socio_id)}")
    check("Socio DELETE", r.status_code == 200)

    r = req("DELETE", f"/api/socios/{idp(socio_id)}")
    check("Socio DELETE inexistente -> 404", r.status_code == 404)


def test_autores_editoriales():
    uid = _uid()

    r = req("POST", "/api/autores/", json={"nombre": "Autor", "apellido": f"Test {uid}"})
    ok = check("Autor CREATE (201)", r.status_code == 201, r.text)
    autor_id = r.json()["id"] if ok else None
    check("Autor id con prefijo", str(autor_id).startswith("A-"), str(autor_id))

    r = req("POST", "/api/autores/", json={"nombre": "Autor", "apellido": f"Test {uid}"})
    check(
        "Autor duplicado idempotente (200)",
        r.status_code == 200 and r.json()["id"] == autor_id,
    )

    r = req("GET", f"/api/autores/?q={uid}")
    check("Autor LIST con filtro", r.status_code == 200 and len(r.json()) == 1)

    nombre_ed = f"Editorial Test {uid}"
    r = req("POST", "/api/editoriales/", json={"nombre": nombre_ed})
    ok = check("Editorial CREATE (201)", r.status_code == 201, r.text)
    editorial_id = r.json()["id"] if ok else None
    check("Editorial id con prefijo", str(editorial_id).startswith("E-"), str(editorial_id))

    r = req("POST", "/api/editoriales/", json={"nombre": nombre_ed})
    check(
        "Editorial duplicada idempotente (200)",
        r.status_code == 200 and r.json()["id"] == editorial_id,
    )

    r = req("GET", f"/api/editoriales/?q={uid}")
    check("Editorial LIST con filtro", r.status_code == 200 and len(r.json()) == 1)

    # Autor en uso -> 409
    r = req(
        "POST",
        "/api/libros/",
        json={
            "titulo": f"Libro uso {uid}",
            "isbn": f"USO-{uid}",
            "autores": [{"nombre": f"Autor Test {uid}", "rol": "principal"}],
        },
    )
    libro_id = r.json()["id"] if r.status_code == 201 else None
    r = req("DELETE", f"/api/autores/{idp(autor_id)}")
    check("Autor en uso -> 409", r.status_code == 409)

    if libro_id:
        req("DELETE", f"/api/libros/{idp(libro_id)}")
    r = req("DELETE", f"/api/autores/{idp(autor_id)}")
    check("Autor DELETE", r.status_code == 200)

    if editorial_id:
        r = req("DELETE", f"/api/editoriales/{idp(editorial_id)}")
        check("Editorial DELETE", r.status_code == 200)


def test_libros_copias():
    uid = _uid()

    data = {
        "titulo": f"Rayuela {uid}",
        "subtitulo": "Novela",
        "autores": [{"nombre": f"Cortázar {uid}", "rol": "principal"}],
        "editorial": f"Sudamericana {uid}",
        "fechaPublicacion": "1963",
        "isbn": f"978{uid}",
        "extension": "600",
        "temas": "novela; latinoamericana",
        "idioma": "español",
        "copias": [
            {"inventarioNum": f"INV-{uid}-1"},
            {"inventarioNum": f"INV-{uid}-2"},
        ],
    }
    r = req("POST", "/api/libros/", json=data)
    ok = check("Libro CREATE", r.status_code == 201, r.text)
    if not ok:
        return
    libro = r.json()
    libro_id = libro["id"]
    check("Libro id con prefijo", libro_id.startswith("L-"), libro_id)
    check("Libro fechaPublicacion string", libro["fechaPublicacion"] == "1963")
    check("Libro extension", libro["extension"] == "600")
    check("Libro autores", libro["autores"][0]["nombre"] == f"Cortázar {uid}")
    check("Libro editorial derivada", libro["editorial"] == f"Sudamericana {uid}")
    check("Libro tiene 2 copias", len(libro["copias"]) == 2)
    check(
        "Copias con inventarioNum",
        all(c["inventarioNum"] for c in libro["copias"]),
    )

    r = req("POST", "/api/libros/", json={**data, "titulo": "Duplicado"})
    check("Libro ISBN duplicado -> 409", r.status_code == 409)

    r = req("GET", f"/api/libros/{idp(libro_id)}")
    check(
        "Libro GET con copias",
        r.status_code == 200 and len(r.json()["copias"]) == 2,
    )

    # Editar dejando una sola copia (como hace el modal)
    copia_keep = libro["copias"][0]
    r = req(
        "PUT",
        f"/api/libros/{idp(libro_id)}",
        json={"titulo": f"Rayuela editada {uid}", "copias": [copia_keep]},
    )
    check(
        "Libro UPDATE con copias",
        r.status_code == 200
        and r.json()["titulo"] == f"Rayuela editada {uid}"
        and len(r.json()["copias"]) == 1,
        r.text,
    )

    r = req(
        "POST",
        f"/api/copias/",
        json={"libroId": libro_id, "inventarioNum": f"INV-{uid}-3"},
    )
    ok = check("Copia CREATE", r.status_code == 201, r.text)
    copia_id = r.json()["id"] if ok else None
    check("Copia id con prefijo", str(copia_id).startswith("C-"), str(copia_id))

    r = req(
        "POST",
        "/api/copias/",
        json={"libroId": libro_id, "inventarioNum": f"INV-{uid}-3"},
    )
    check("Copia inventario duplicado -> 409", r.status_code == 409)

    r = req("PUT", f"/api/copias/{idp(copia_id)}", json={"estado": "dañado"})
    check(
        "Copia UPDATE",
        r.status_code == 200 and r.json()["estado"] == "dañado",
    )

    r = req("DELETE", f"/api/copias/{idp(copia_id)}")
    check("Copia DELETE", r.status_code == 200)

    # Sin préstamos ni daños, el libro se elimina junto con sus copias.
    r = req("DELETE", f"/api/libros/{idp(libro_id)}")
    check("Libro DELETE con copias libres", r.status_code == 200, r.text)
    r = req("GET", f"/api/libros/{idp(libro_id)}")
    check("Libro eliminado -> 404", r.status_code == 404)


def _crear_base(uid: str):
    socio = req(
        "POST",
        "/api/socios/",
        json={
            "nombre": "Base",
            "apellido": uid,
            "dni": _dni(),
            "tipo": "estudiante",
        },
    ).json()
    libro = req(
        "POST",
        "/api/libros/",
        json={
            "titulo": f"Libro base {uid}",
            "isbn": f"BASE-{uid}",
            "autor": f"Autor base {uid}",
            "copias": [
                {"inventarioNum": f"BASE-{uid}-1"},
                {"inventarioNum": f"BASE-{uid}-2"},
            ],
        },
    ).json()
    return socio, libro


def _limpiar_base(socio, libro, prestamos=(), danos=()):
    for pid in prestamos:
        req("DELETE", f"/api/prestamos/{idp(pid)}")
    for did in danos:
        req("DELETE", f"/api/danos/{idp(did)}")
    if libro:
        req("DELETE", f"/api/libros/{idp(libro['id'])}")
    if socio:
        req("DELETE", f"/api/socios/{idp(socio['id'])}")


def test_prestamos():
    uid = _uid()
    socio, libro = _crear_base(uid)
    copias = libro["copias"]
    creados: list[str] = []

    data = {"socioId": socio["id"], "copiaId": copias[0]["id"]}
    r = req("POST", "/api/prestamos/", json=data)
    ok = check("Prestamo CREATE", r.status_code == 201, r.text)
    if not ok:
        _limpiar_base(socio, libro)
        return
    prestamo = r.json()
    prestamo_id = prestamo["id"]
    creados.append(prestamo_id)
    check("Prestamo id con prefijo", prestamo_id.startswith("#P-"), prestamo_id)
    check("Prestamo prestatario", prestamo["prestatario"] == f"{uid}, Base")
    check("Prestamo turnoAdmin", prestamo["turnoAdmin"] == "Turno Mañana")
    check("Prestamo libroTitulo", prestamo["libroTitulo"] == f"Libro base {uid}")
    check("Prestamo fechaLimite", prestamo["fechaLimite"] is not None)

    r = req("GET", f"/api/libros/{idp(libro['id'])}")
    copia = next(c for c in r.json()["copias"] if c["id"] == copias[0]["id"])
    check("Copia pasa a prestado", copia["estado"] == "prestado", copia["estado"])

    r = req("GET", f"/api/socios/{idp(socio['id'])}")
    check("Socio prestamosActivos", r.json()["prestamosActivos"] == 1)

    # Misma copia -> 409 (no disponible)
    r = req("POST", "/api/prestamos/", json=data)
    check("Copia no disponible -> 409", r.status_code == 409)

    # Otra copia del mismo libro: estudiante ya llegó a su límite (1)
    r = req(
        "POST",
        "/api/prestamos/",
        json={"socioId": socio["id"], "copiaId": copias[1]["id"]},
    )
    check("Límite por tipo -> 409", r.status_code == 409)

    r = req("PUT", f"/api/prestamos/{idp(prestamo_id)}", json={"estado": "devuelto"})
    check(
        "Prestamo devolución",
        r.status_code == 200
        and r.json()["estado"] == "devuelto"
        and r.json()["fechaDevolucion"] is not None,
        r.text,
    )

    r = req("GET", f"/api/libros/{idp(libro['id'])}")
    copia = next(c for c in r.json()["copias"] if c["id"] == copias[0]["id"])
    check("Copia vuelve a disponible", copia["estado"] == "disponible", copia["estado"])

    r = req("GET", "/api/prestamos/?estado=devuelto")
    check(
        "Prestamo LIST filtro estado",
        r.status_code == 200 and any(p["id"] == prestamo_id for p in r.json()),
    )

    # Socio con préstamo activo no se puede borrar
    req("POST", "/api/prestamos/", json={"socioId": socio["id"], "copiaId": copias[0]["id"]})
    r = req("DELETE", f"/api/socios/{idp(socio['id'])}")
    check("Socio con préstamo activo -> 409", r.status_code == 409)

    for pid in creados:
        req("DELETE", f"/api/prestamos/{idp(pid)}")
    # El segundo préstamo quedó activo: eliminarlo también
    for p in req("GET", "/api/prestamos/").json():
        if p.get("socioId") == socio["id"]:
            req("DELETE", f"/api/prestamos/{idp(p['id'])}")

    r = req("DELETE", f"/api/socios/{idp(socio['id'])}")
    check("Socio DELETE sin préstamos", r.status_code == 200, r.text)
    _limpiar_base(None, libro)


def test_danos():
    uid = _uid()
    socio, libro = _crear_base(uid)
    copia = libro["copias"][0]

    data = {
        "copiaId": copia["id"],
        "socioId": socio["id"],
        "severidad": "moderado",
        "descripcion": "Página rota",
        "estadoPosterior": "mantenimiento",
    }
    r = req("POST", "/api/danos/", json=data)
    ok = check("Daño CREATE", r.status_code == 201, r.text)
    if not ok:
        _limpiar_base(socio, libro)
        return
    dano = r.json()
    check("Daño id con prefijo", dano["id"].startswith("#D-"), dano["id"])
    check("Daño libroTitulo", dano["libroTitulo"] == f"Libro base {uid}")
    check("Daño estadoPosterior", dano["estadoPosterior"] == "mantenimiento")
    check("Daño fecha", dano["fecha"] is not None)

    r = req("GET", f"/api/libros/{idp(libro['id'])}")
    copia_actual = next(c for c in r.json()["copias"] if c["id"] == copia["id"])
    check("Copia dañada", copia_actual["estado"] == "dañado", copia_actual["estado"])

    r = req("POST", "/api/danos/", json={**data, "severidad": "grave"})
    check("Daño severidad inválida -> 422", r.status_code == 422)

    r = req(
        "PUT",
        f"/api/danos/{idp(dano['id'])}",
        json={"descripcion": "Página reparada", "estadoPosterior": "disponible"},
    )
    check(
        "Daño UPDATE",
        r.status_code == 200 and r.json()["descripcion"] == "Página reparada",
    )

    r = req("DELETE", f"/api/danos/{idp(dano['id'])}")
    check("Daño DELETE", r.status_code == 200)

    r = req("GET", f"/api/libros/{idp(libro['id'])}")
    copia_actual = next(c for c in r.json()["copias"] if c["id"] == copia["id"])
    check(
        "Copia disponible tras borrar daño",
        copia_actual["estado"] == "disponible",
        copia_actual["estado"],
    )

    _limpiar_base(socio, libro)


def test_auditoria():
    uid = _uid()
    r = req(
        "POST",
        "/api/auditoria/",
        json={"categoria": "Sistema", "accion": f"Check {uid}", "descripcion": uid},
    )
    check("Auditoria CREATE", r.status_code == 201, r.text)

    r = req("GET", "/api/auditoria/?limit=50")
    ok = check("Auditoria LIST", r.status_code == 200 and len(r.json()) > 0)
    if not ok:
        return
    primero = r.json()[0]
    check(
        "Auditoria campos semánticos",
        {"id", "fecha", "admin", "categoria", "accion", "descripcion"}
        <= set(primero.keys()),
    )
    check("Auditoria id con prefijo", primero["id"].startswith("LOG-"), primero["id"])
    check(
        "Auditoria registra la entrada",
        any(a["accion"] == f"Check {uid}" for a in r.json()),
    )


def main():
    print("=" * 60)
    print("TEST SUITE - SIP-Escuela API")
    print("=" * 60)

    for grupo, fn in (
        ("ROOT", test_root),
        ("TURNOS", test_turnos),
        ("AUTH", test_auth),
        ("SOCIOS", test_socios),
        ("AUTORES / EDITORIALES", test_autores_editoriales),
        ("LIBROS / COPIAS", test_libros_copias),
        ("PRESTAMOS", test_prestamos),
        ("DANOS", test_danos),
        ("AUDITORIA", test_auditoria),
    ):
        print(f"\n[{grupo}]")
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            check(f"{grupo} sin excepciones", False, repr(exc))

    print("\n" + "=" * 60)
    pasaron = sum(1 for _, ok in RESULTADOS if ok)
    total = len(RESULTADOS)
    print(f"RESUMEN: {pasaron}/{total} OK")
    print("=" * 60)
    fallidos = [n for n, ok in RESULTADOS if not ok]
    if fallidos:
        print("FALLOS:")
        for nombre in fallidos:
            print(f"  - {nombre}")
        return 1
    print("[OK] TODOS LOS TESTS PASARON")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
