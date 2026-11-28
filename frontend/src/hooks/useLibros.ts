'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { Libro, Copia, EstadoCopia, TurnoAdmin, AutorEntry } from '@/types';
import { api, describirError, notifyDataChange, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useLibros — CRUD de libros y copias
   (estado en la API, no en localStorage)
──────────────────────────────────────── */

export interface NuevoLibroData {
  isbn: string;
  titulo: string;
  subtitulo?: string;
  autor: string;
  autores?:             AutorEntry[];
  categoria: string;
  ubicacion: string;
  portadaUrl?: string;
  edicion?: string;
  extension?: string;
  inventario?: string;
  clasificacion?: string;
  libristica?: string;
  tomo?: string;
  mencionResponsabilidad?: string;
  colaboradores?: string;
  nivel?: string;
  idioma?: string;
  editorial?: string;
  fechaPublicacion?: string;
  lugarPublicacion?: string;
  temas?: string;
  terminoMateria?: string;
  coleccionPersonal?: string;
  coleccionInstitucional?: string;
  notaGeneral?: string;
  notaContenido?: string;
  copias?: Copia[];
}

export function useLibros(
  turnoAdmin: TurnoAdmin,
  registrarAccion: (cat: 'Libros', accion: string, desc: string, turno: TurnoAdmin) => void
) {
  const [libros, setLibros] = useState<Libro[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.libros.list();
      if (actual === peticion.current) setLibros(datos);
    } catch (error) {
      console.error('[libros]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('libros', () => void refrescar());
  }, [refrescar]);

  /* ── Crear libro ── */
  const crearLibro = useCallback(
    async (data: NuevoLibroData): Promise<Libro | null> => {
      try {
        const nuevo = await api.libros.create({
          ...data,
          autor: data.autores?.[0]?.nombre.trim() || data.autor.trim(),
          autores: data.autores && data.autores.length > 0
            ? data.autores
            : [{ nombre: data.autor.trim(), rol: 'principal' }],
        });
        notifyDataChange('libros');
        registrarAccion(
          'Libros',
          'Libro Añadido al Catálogo',
          `Añadido "${nuevo.titulo}" de ${nuevo.autor} (ISBN: ${nuevo.isbn}).`,
          turnoAdmin
        );
        return nuevo;
      } catch (error) {
        console.error('[libros] crear:', describirError(error));
        return null;
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Editar libro ── */
  type LibroEditable = Omit<Libro, 'id' | 'copias' | 'fechaAgregado' | 'autores'>;
  const editarLibro = useCallback(
    async (id: string, cambios: Partial<LibroEditable>): Promise<void> => {
      try {
        const libro = await api.libros.update(id, cambios);
        notifyDataChange('libros');
        registrarAccion(
          'Libros',
          'Libro Modificado',
          `Actualizados datos de "${libro.titulo}" (ID: ${id}).`,
          turnoAdmin
        );
      } catch (error) {
        console.error('[libros] editar:', describirError(error));
      }
    },
    [turnoAdmin, registrarAccion]
  );

  /* ── Eliminar uno o varios libros ── */
  const eliminarLibros = useCallback(
    async (ids: string[]): Promise<void> => {
      const eliminados = libros.filter((l) => ids.includes(l.id));
      for (const id of ids) {
        try {
          await api.libros.remove(id);
        } catch (error) {
          console.error('[libros] eliminar:', describirError(error));
        }
      }
      notifyDataChange('libros');
      eliminados.forEach((l) => {
        registrarAccion(
          'Libros',
          'Libro Eliminado del Catálogo',
          `Eliminado "${l.titulo}" (ISBN: ${l.isbn}) y sus ${l.copias.length} copia(s).`,
          turnoAdmin
        );
      });
    },
    [libros, turnoAdmin, registrarAccion]
  );

  /* ── Agregar copia a un libro ── */
  const agregarCopia = useCallback(
    async (libroId: string): Promise<Copia | null> => {
      try {
        const nuevaCopia = await api.copias.create({
          libroId,
          estado: 'disponible',
        });
        const libro = libros.find((l) => l.id === libroId);
        notifyDataChange('libros');
        registrarAccion(
          'Libros',
          'Copia Añadida',
          `Nueva copia (${nuevaCopia.inventarioNum}) añadida a "${libro?.titulo ?? libroId}".`,
          turnoAdmin
        );
        return nuevaCopia;
      } catch (error) {
        console.error('[libros] agregar copia:', describirError(error));
        return null;
      }
    },
    [libros, turnoAdmin, registrarAccion]
  );

  /* ── Quitar la última copia disponible de un libro ── */
  const disminuirCopia = useCallback(
    async (libroId: string): Promise<void> => {
      const libro = libros.find((l) => l.id === libroId);
      if (!libro || libro.copias.length <= 1) return;

      const idxDisp = [...libro.copias]
        .reverse()
        .findIndex((c) => c.estado === 'disponible');
      const copia =
        idxDisp !== -1
          ? libro.copias[libro.copias.length - 1 - idxDisp]
          : libro.copias[libro.copias.length - 1];

      try {
        await api.copias.remove(copia.id);
        notifyDataChange('libros');
        registrarAccion(
          'Libros',
          'Copia Eliminada',
          `Copia (${copia.inventarioNum}) eliminada de "${libro.titulo}".`,
          turnoAdmin
        );
      } catch (error) {
        console.error('[libros] quitar copia:', describirError(error));
      }
    },
    [libros, turnoAdmin, registrarAccion]
  );

  /* ── Cambiar estado de una copia ── */
  const cambiarEstadoCopia = useCallback(
    async (libroId: string, copiaId: string, estado: EstadoCopia): Promise<void> => {
      const libro = libros.find((l) => l.id === libroId);
      const copia = libro?.copias.find((c) => c.id === copiaId);
      try {
        await api.copias.update(copiaId, { estado });
        notifyDataChange('libros');
        if (copia && copia.estado !== estado) {
          registrarAccion(
            'Libros',
            'Estado de Copia Modificado',
            `Copia ${copia.inventarioNum} de "${libro?.titulo}" pasó de "${copia.estado}" a "${estado}".`,
            turnoAdmin
          );
        }
      } catch (error) {
        console.error('[libros] cambiar estado:', describirError(error));
      }
    },
    [libros, turnoAdmin, registrarAccion]
  );

  return { libros, crearLibro, editarLibro, eliminarLibros, agregarCopia, disminuirCopia, cambiarEstadoCopia };
}
