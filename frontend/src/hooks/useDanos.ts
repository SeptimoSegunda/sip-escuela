'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Dano, SeveridadDano, TurnoAdmin, EstadoPosterior } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useDanos — Registro de daños a libros
──────────────────────────────────────── */

export interface NuevoDanoData {
  libroId: string;
  libroTitulo: string;
  copiaId: string;
  /** Nombre del responsable (apellido, nombre del socio seleccionado) */
  responsable: string;
  /** Referencia al socio registrado */
  socioId?: string;
  severidad: SeveridadDano;
  descripcion: string;
  /** Estado posterior del ejemplar tras registrar el daño */
  estadoPosterior?: EstadoPosterior;
}

export function useDanos(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Daños', accion: string, desc: string, turno: TurnoAdmin) => void,
) {
  const [danos, setDanos] = useState<Dano[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.danos.list();
      if (actual === peticion.current) setDanos(datos);
    } catch (error) {
      console.error('[danos]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('danos', () => void refrescar());
  }, [refrescar]);

  /* ── Registrar daño ── */
  const registrarDano = useCallback(
    async (data: NuevoDanoData): Promise<Dano | null> => {
      if (!data.socioId) return null;
      try {
        const nuevo = await api.danos.create({
          socioId: data.socioId,
          copiaId: data.copiaId,
          severidad: data.severidad,
          descripcion: data.descripcion,
          estadoPosterior: data.estadoPosterior,
        });
        notifyDataChange('danos', 'libros');
        registrarAccion(
          'Daños',
          'Reporte de Daño Físico',
          `Registrado daño [${severidadLabel(nuevo.severidad)}] a "${nuevo.libroTitulo}" atribuido a ${nuevo.responsable}. Detalle: ${nuevo.descripcion}`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[danos] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Eliminar daños por IDs ── */
  const eliminarDanos = useCallback(
    async (ids: string[]): Promise<void> => {
      for (const id of ids) {
        try {
          await api.danos.remove(id);
        } catch (error) {
          console.error('[danos] eliminar:', describirError(error));
        }
      }
      notifyDataChange('danos', 'libros');
      registrarAccion(
        'Daños',
        'Registros de Daño Eliminados',
        `Se eliminaron ${ids.length} registro${ids.length !== 1 ? 's' : ''} de daños.`,
        turnoAdmin
      );
    },
    [turnoAdmin, registrarAccion]
  );

  return { danos, registrarDano, eliminarDanos };
}

/* ── Helper local ── */
function severidadLabel(s: SeveridadDano): string {
  switch (s) {
    case 'leve':        return 'Daño Leve';
    case 'moderado':    return 'Daño Moderado';
    case 'catastrofico': return 'CATASTRÓFICO';
    default:            return 'Desconocido'; // Protección contra valores no mapeados
  }
}
