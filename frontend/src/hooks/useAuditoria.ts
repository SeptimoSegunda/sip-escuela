'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { AuditLog, CategoriaAudit, TurnoAdmin } from '@/types';
import { api, describirError, onDataChange } from '@/lib/api';

/* ────────────────────────────────────────
   useAuditoria
   Hook base de auditoría — se llama desde
   los demás hooks para registrar acciones.
──────────────────────────────────────── */

export function useAuditoria() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const peticion = useRef(0);

  const refrescar = useCallback(async () => {
    const actual = ++peticion.current;
    try {
      const datos = await api.auditoria.list();
      if (actual === peticion.current) setLogs(datos);
    } catch (error) {
      console.error('[auditoria]', describirError(error));
    }
  }, []);

  useEffect(() => {
    void refrescar();
    return onDataChange('auditoria', () => void refrescar());
  }, [refrescar]);

  const registrarAccion = useCallback(
    (
      categoria: CategoriaAudit,
      accion: string,
      descripcion: string,
      turno: TurnoAdmin
    ) => {
      void (async () => {
        try {
          const entrada = await api.auditoria.create({
            categoria,
            accion,
            descripcion,
            admin: turno,
          });
          setLogs((prev) => [entrada, ...prev]);
        } catch (error) {
          console.error('[auditoria] no se pudo registrar:', describirError(error));
        }
      })();
    },
    []
  );

  const exportarJson = useCallback(() => {
    const data = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(logs, null, 2));
    const a = document.createElement('a');
    a.href = data;
    a.download = `auditoria_sip_${Date.now()}.json`;
    a.click();
  }, [logs]);

  return { logs, registrarAccion, exportarJson };
}
