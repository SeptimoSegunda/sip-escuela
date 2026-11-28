'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Socio, TurnoAdmin, EstadoSocio } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useSocios — CRUD completo de socios
──────────────────────────────────────── */

export interface NuevoSocioData {
  apellido: string;
  nombre: string;
  tipo: Socio['tipo'];
  dni: string;
  email?: string;
}

export function useSocios(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Socios', accion: string, desc: string, turno: TurnoAdmin) => void
) {
  const [socios, setSocios] = useState<Socio[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.socios.list();
      if (actual === peticion.current) setSocios(datos);
    } catch (error) {
      console.error('[socios]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('socios', () => void refrescar());
  }, [refrescar]);

  /* ── Crear ── */
  const crearSocio = useCallback(
    async (data: NuevoSocioData): Promise<Socio | null> => {
      try {
        const nuevo = await api.socios.create({
          apellido: data.apellido.trim(),
          nombre: data.nombre.trim(),
          tipo: data.tipo,
          dni: data.dni.trim(),
          email: data.email?.trim() || undefined,
          estado: 'activo',
        });
        notifyDataChange('socios');
        registrarAccion(
          'Socios',
          'Nuevo Socio Registrado',
          `Registrado ${nuevo.tipo} ${nuevo.apellido}, ${nuevo.nombre} (ID: ${nuevo.id}).`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[socios] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Editar ── */
  type SocioEditable = Omit<Socio, 'id' | 'fechaRegistro' | 'prestamosActivos' | 'fechaUltimaActualizacion'>;
  const editarSocio = useCallback(
    async (id: string, cambios: Partial<SocioEditable>): Promise<void> => {
      try {
        const socio = await api.socios.update(id, cambios);
        notifyDataChange('socios');
        registrarAccion(
          'Socios',
          'Socio Modificado',
          `Actualizados datos de ${socio.apellido}, ${socio.nombre} (ID: ${id}).`,
          turnoAdmin
        );
      } catch (error) {
        console.error('[socios] editar:', describirError(error));
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Cambiar estado ── */
  const cambiarEstado = useCallback(
    (id: string, estado: EstadoSocio): void => {
      void editarSocio(id, { estado });
    },
    [editarSocio]
  );

  /* ── Eliminar ── */
  const eliminarSocio = useCallback(
    async (id: string): Promise<void> => {
      const socio = socios.find((s) => s.id === id);
      try {
        await api.socios.remove(id);
        notifyDataChange('socios');
        if (socio) {
          registrarAccion(
            'Socios',
            'Socio Eliminado',
            `Eliminado ${socio.tipo} ${socio.apellido}, ${socio.nombre} (ID: ${id}).`,
            turnoAdmin
          );
        }
      } catch (error) {
        console.error('[socios] eliminar:', describirError(error));
      }
    },
    [socios, turnoAdmin, registrarAccion]
  );

  return { socios, crearSocio, editarSocio, cambiarEstado, eliminarSocio };
}
