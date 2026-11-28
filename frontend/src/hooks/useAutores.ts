'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Autor, NuevoAutorData, TurnoAdmin } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useAutores — CRUD de autores
──────────────────────────────────────── */

export function useAutores(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Libros', accion: string, desc: string, turno: TurnoAdmin) => void
) {
  const [autores, setAutores] = useState<Autor[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.autores.list();
      if (actual === peticion.current) setAutores(datos);
    } catch (error) {
      console.error('[autores]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('autores', () => void refrescar());
  }, [refrescar]);

  const crearAutor = useCallback(
    async (data: NuevoAutorData): Promise<Autor | null> => {
      try {
        const nuevo = await api.autores.create({
          nombre: data.nombre.trim(),
          apellido: data.apellido.trim(),
        });
        notifyDataChange('autores', 'libros');
        registrarAccion(
          'Libros',
          'Autor Registrado',
          `Registrado autor ${nuevo.apellido}, ${nuevo.nombre} (ID: ${nuevo.id}).`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[autores] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  const editarAutor = useCallback(
    async (
      id: string,
      cambios: Partial<Omit<Autor, 'id' | 'fechaRegistro' | 'fechaUltimaActualizacion'>>
    ): Promise<void> => {
      try {
        const autor = await api.autores.update(id, cambios);
        notifyDataChange('autores', 'libros');
        registrarAccion(
          'Libros',
          'Autor Modificado',
          `Actualizados datos de ${autor.apellido}, ${autor.nombre} (ID: ${id}).`,
          turnoAdmin
        );
      } catch (error) {
        console.error('[autores] editar:', describirError(error));
      }
    },
    [turnoAdmin, registrarAccion]
  );

  const eliminarAutor = useCallback(
    async (id: string): Promise<void> => {
      const autor = autores.find((a) => a.id === id);
      try {
        await api.autores.remove(id);
        notifyDataChange('autores', 'libros');
        if (autor) {
          registrarAccion(
            'Libros',
            'Autor Eliminado',
            `Eliminado autor ${autor.apellido}, ${autor.nombre} (ID: ${id}).`,
            turnoAdmin
          );
        }
      } catch (error) {
        console.error('[autores] eliminar:', describirError(error));
      }
    },
    [autores, turnoAdmin, registrarAccion]
  );

  return { autores, crearAutor, editarAutor, eliminarAutor };
}
