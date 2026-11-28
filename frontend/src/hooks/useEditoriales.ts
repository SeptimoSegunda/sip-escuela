'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Editorial, NuevoEditorialData, TurnoAdmin } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useEditoriales — CRUD de editoriales
──────────────────────────────────────── */

export function useEditoriales(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Libros', accion: string, desc: string, turno: TurnoAdmin) => void
) {
  const [editoriales, setEditoriales] = useState<Editorial[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.editoriales.list();
      if (actual === peticion.current) setEditoriales(datos);
    } catch (error) {
      console.error('[editoriales]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('editoriales', () => void refrescar());
  }, [refrescar]);

  const crearEditorial = useCallback(
    async (data: NuevoEditorialData): Promise<Editorial | null> => {
      try {
        const nuevo = await api.editoriales.create({ nombre: data.nombre.trim() });
        notifyDataChange('editoriales', 'libros');
        registrarAccion(
          'Libros',
          'Editorial Registrada',
          `Registrada editorial "${nuevo.nombre}" (ID: ${nuevo.id}).`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[editoriales] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  const editarEditorial = useCallback(
    async (
      id: string,
      cambios: Partial<Omit<Editorial, 'id' | 'fechaRegistro' | 'fechaUltimaActualizacion'>>
    ): Promise<void> => {
      try {
        const editorial = await api.editoriales.update(id, cambios);
        notifyDataChange('editoriales', 'libros');
        registrarAccion(
          'Libros',
          'Editorial Modificada',
          `Actualizada editorial "${editorial.nombre}" (ID: ${id}).`,
          turnoAdmin
        );
      } catch (error) {
        console.error('[editoriales] editar:', describirError(error));
      }
    },
    [turnoAdmin, registrarAccion]
  );

  const eliminarEditorial = useCallback(
    async (id: string): Promise<void> => {
      const editorial = editoriales.find((e) => e.id === id);
      try {
        await api.editoriales.remove(id);
        notifyDataChange('editoriales', 'libros');
        if (editorial) {
          registrarAccion(
            'Libros',
            'Editorial Eliminada',
            `Eliminada editorial "${editorial.nombre}" (ID: ${id}).`,
            turnoAdmin
          );
        }
      } catch (error) {
        console.error('[editoriales] eliminar:', describirError(error));
      }
    },
    [editoriales, turnoAdmin, registrarAccion]
  );

  return { editoriales, crearEditorial, editarEditorial, eliminarEditorial };
}
