'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Prestamo, Libro, TurnoAdmin, SeveridadDano, EstadoPosterior } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   usePrestamos — Crear préstamos y
   registrar devoluciones (con daño opcional)
──────────────────────────────────────── */

export interface NuevoPrestamoData {
  libro: Libro;
  /** ID de la copia específica a prestar. Si es null, se usa la primera disponible. */
  copiaId: string | null;
  /** Nombre del prestatario (apellido, nombre del socio seleccionado) */
  prestatario: string;
  /** Referencia al socio registrado */
  socioId?: string;
}

export interface DevolucionData {
  prestamoId: string;
  /** Si hubo daño al devolver */
  dano?: {
    severidad: SeveridadDano;
    descripcion: string;
    /** Estado posterior del ejemplar tras la devolución */
    estadoPosterior?: EstadoPosterior;
  };
}

export function usePrestamos(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Préstamos', accion: string, desc: string, turno: TurnoAdmin) => void,
) {
  const [prestamos, setPrestamos] = useState<Prestamo[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.prestamos.list();
      if (actual === peticion.current) setPrestamos(datos);
    } catch (error) {
      console.error('[prestamos]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('prestamos', () => void refrescar());
  }, [refrescar]);

  /* ── Verificar morosidad al leer ── */
  const actualizarMorosidad = useCallback((lista: Prestamo[]): Prestamo[] => {
    const ahora = new Date();
    return lista.map((p) => {
      if (p.estado === 'devuelto') return p;
      const limite = new Date(p.fechaLimite);
      if (limite < ahora && p.estado !== 'moroso') return { ...p, estado: 'moroso' };
      return p;
    });
  }, []);

  /* ── Crear préstamo ── */
  const crearPrestamo = useCallback(
    async (data: NuevoPrestamoData): Promise<Prestamo | null> => {
      const copiaId =
        data.copiaId ??
        data.libro.copias.find((c) => c.estado === 'disponible')?.id;

      if (!copiaId || !data.socioId) return null;

      try {
        const nuevo = await api.prestamos.create({
          socioId: data.socioId,
          copiaId,
        });
        notifyDataChange('prestamos', 'libros', 'socios');
        registrarAccion(
          'Préstamos',
          'Nuevo Préstamo Registrado',
          `Préstamo ${nuevo.id} de "${nuevo.libroTitulo}" otorgado a ${nuevo.prestatario} (Vencimiento: ${new Date(nuevo.fechaLimite).toLocaleDateString('es-AR')}).`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[prestamos] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Registrar devolución ── */
  const registrarDevolucion = useCallback(
    async (data: DevolucionData): Promise<void> => {
      const prestamo = prestamos.find((p) => p.id === data.prestamoId);
      try {
        await api.prestamos.update(data.prestamoId, { estado: 'devuelto' });
        notifyDataChange('prestamos', 'libros', 'socios');
        if (prestamo) {
          registrarAccion(
            'Préstamos',
            'Devolución Registrada',
            `Devuelto préstamo ${prestamo.id} — "${prestamo.libroTitulo}" por ${prestamo.prestatario}.${data.dano ? ` Con daño: ${data.dano.descripcion}` : ''}`,
            turnoAdmin
          );
        }
      } catch (error) {
        console.error('[prestamos] devolución:', describirError(error));
      }
    },
    [prestamos, turnoAdmin, registrarAccion]
  );

  /* ── Eliminar préstamos por IDs ── */
  const eliminarPrestamos = useCallback(
    async (ids: string[]): Promise<void> => {
      for (const id of ids) {
        try {
          await api.prestamos.remove(id);
        } catch (error) {
          console.error('[prestamos] eliminar:', describirError(error));
        }
      }
      notifyDataChange('prestamos', 'libros', 'socios');
      registrarAccion(
        'Préstamos',
        'Préstamos Eliminados',
        `Se eliminaron ${ids.length} registro${ids.length !== 1 ? 's' : ''} de préstamos.`,
        turnoAdmin
      );
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Lista con morosidad actualizada ── */
  const prestamosActualizados = actualizarMorosidad(prestamos);

  return { prestamos: prestamosActualizados, crearPrestamo, registrarDevolucion, eliminarPrestamos };
}
