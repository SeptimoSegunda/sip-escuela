'use client';

import { useCallback } from 'react';
import { useAuditoria }  from './useAuditoria';
import { useLibros }     from './useLibros';
import { useSocios }     from './useSocios';
import { usePrestamos }  from './usePrestamos';
import { useDanos }      from './useDanos';
import { useAutores }    from './useAutores';
import { useEditoriales } from './useEditoriales';
import { storage }       from '@/lib/storage';
import type { TurnoAdmin } from '@/types';

/* ────────────────────────────────────────
   useDashboard
   Hook orquestador que conecta todos los
   hooks de dominio y expone el estado
   global del dashboard.
──────────────────────────────────────── */

export function useDashboard() {
  /* ── Turno del administrador activo ── */
  const sesion = storage.getSession();
  const turnoAdmin: TurnoAdmin = sesion?.turno ?? 'Turno Mañana';

  /* ── Auditoría (base) ── */
  const { logs: auditLogs, registrarAccion, exportarJson: exportarAuditoria } = useAuditoria();

  /* ── Callbacks de auditoría tipados por categoría ── */
  const logLibros = useCallback(
    (accion: string, desc: string) => registrarAccion('Libros', accion, desc, turnoAdmin),
    [registrarAccion, turnoAdmin]
  );
  const logSocios = useCallback(
    (accion: string, desc: string) => registrarAccion('Socios', accion, desc, turnoAdmin),
    [registrarAccion, turnoAdmin]
  );
  const logPrestamos = useCallback(
    (accion: string, desc: string) => registrarAccion('Préstamos', accion, desc, turnoAdmin),
    [registrarAccion, turnoAdmin]
  );
  const logDanos = useCallback(
    (accion: string, desc: string) => registrarAccion('Daños', accion, desc, turnoAdmin),
    [registrarAccion, turnoAdmin]
  );

  /* ── Libros ── */
  const {
    libros,
    crearLibro,
    editarLibro,
    eliminarLibros,
    agregarCopia,
    disminuirCopia,
    cambiarEstadoCopia,
  } = useLibros(turnoAdmin, (_, accion, desc) => logLibros(accion, desc));

  /* ── Socios ── */
  const {
    socios,
    crearSocio,
    editarSocio,
    cambiarEstado: cambiarEstadoSocio,
    eliminarSocio,
  } = useSocios(turnoAdmin, (_, accion, desc) => logSocios(accion, desc));

  /* ── Préstamos ── */
  const { prestamos, crearPrestamo, registrarDevolucion, eliminarPrestamos } = usePrestamos(
    turnoAdmin,
    (_, accion, desc) => logPrestamos(accion, desc),
  );

  /* ── Daños ── */
  const { danos, registrarDano, eliminarDanos } = useDanos(
    turnoAdmin,
    (_, accion, desc) => logDanos(accion, desc)
  );

  /* ── Autores ── */
  const { autores, crearAutor, editarAutor, eliminarAutor } = useAutores(
    turnoAdmin,
    (_, accion, desc) => logLibros(accion, desc)
  );

  /* ── Editoriales ── */
  const { editoriales, crearEditorial, editarEditorial, eliminarEditorial } = useEditoriales(
    turnoAdmin,
    (_, accion, desc) => logLibros(accion, desc)
  );

  /* ── Crear préstamo (el backend calcula contadores y disponibilidad) ── */
  const crearPrestamoConSocio = useCallback(
    (data: Parameters<typeof crearPrestamo>[0]) => crearPrestamo(data),
    [crearPrestamo]
  );

  /* ── Eliminar préstamos (el backend libera las copias) ── */
  const eliminarPrestamosConSocio = useCallback(
    (ids: string[]) => eliminarPrestamos(ids),
    [eliminarPrestamos]
  );

  /* ── Devolución con daño — orquesta préstamos + daños ── */
  const registrarDevolucionConDano = useCallback(
    async (data: Parameters<typeof registrarDevolucion>[0]) => {
      // Leer el préstamo ANTES de registrar la devolución
      const prestamo = prestamos.find((p) => p.id === data.prestamoId);

      // 1. Registrar la devolución (libera la copia)
      await registrarDevolucion(data);

      // 2. Si hay daño, crear el registro (el backend ajusta el estado)
      if (prestamo && data.dano) {
        await registrarDano({
          libroId:        prestamo.libroId,
          libroTitulo:    prestamo.libroTitulo,
          copiaId:        prestamo.copiaId,
          responsable:    prestamo.prestatario,
          socioId:        prestamo.socioId,
          severidad:      data.dano.severidad,
          descripcion:    data.dano.descripcion,
          estadoPosterior: data.dano.estadoPosterior,
        });
      }
    },
    [prestamos, registrarDevolucion, registrarDano]
  );

  return {
    /* Estado */
    turnoAdmin,
    libros,
    socios,
    prestamos,
    danos,
    auditLogs,

    /* Acciones — Libros */
    crearLibro,
    editarLibro,
    eliminarLibros,
    agregarCopia,
    incrementarCopia: agregarCopia,
    disminuirCopia,
    cambiarEstadoCopia,

    /* Acciones — Socios */
    crearSocio,
    editarSocio,
    cambiarEstadoSocio,
    eliminarSocio,

    /* Acciones — Préstamos */
    crearPrestamo: crearPrestamoConSocio,
    registrarDevolucion: registrarDevolucionConDano,
    eliminarPrestamos: eliminarPrestamosConSocio,

    /* Acciones — Daños */
    registrarDano,
    eliminarDanos,

    /* Acciones — Autores y Editoriales */
    autores,
    editoriales,
    crearAutor,
    editarAutor,
    eliminarAutor,
    crearEditorial,
    editarEditorial,
    eliminarEditorial,

    /* Auditoría */
    exportarAuditoria,
  };
}
