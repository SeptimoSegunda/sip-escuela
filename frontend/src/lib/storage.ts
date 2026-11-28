/**
 * SIPnr — Sesión del administrador en localStorage.
 *
 * Los datos de dominio (libros, socios, préstamos, etc.) ya no viven en el
 * navegador: se consultan a la API. Aquí solo se conserva la sesión.
 */

import type { SesionAdmin, TurnoAdmin } from '@/types';

const KEYS = {
  AUTH_USER:     'SIP_AUTH_USER',
  CURRENT_ADMIN: 'SIP_CURRENT_ADMIN',
  AUTH_TIME:     'SIP_AUTH_TIME',
} as const;

/* ── Helpers ───────────────────────────────────────────────── */

function isBrowser(): boolean {
  return typeof window !== 'undefined';
}

function getItem<T>(key: string): T | null {
  if (!isBrowser()) return null;
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return null;
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

function setItem<T>(key: string, value: T): void {
  if (!isBrowser()) return;
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (err) {
    console.error('[SIPnr storage] Error al guardar:', key, err);
  }
}

function removeItem(key: string): void {
  if (!isBrowser()) return;
  localStorage.removeItem(key);
}

export const storage = {
  getSession(): SesionAdmin | null {
    const usuario = getItem<string>(KEYS.AUTH_USER);
    const turno   = getItem<TurnoAdmin>(KEYS.CURRENT_ADMIN);
    const hora    = getItem<string>(KEYS.AUTH_TIME);
    if (!usuario || !turno) return null;
    return { usuario, turno, horaIngreso: hora ?? '' };
  },

  setSession(usuario: string, turno: TurnoAdmin): void {
    setItem(KEYS.AUTH_USER,     usuario);
    setItem(KEYS.CURRENT_ADMIN, turno);
    setItem(KEYS.AUTH_TIME,     new Date().toISOString());
  },

  clearSession(): void {
    removeItem(KEYS.AUTH_USER);
    removeItem(KEYS.CURRENT_ADMIN);
    removeItem(KEYS.AUTH_TIME);
  },

  isAuthenticated(): boolean {
    return isBrowser() && !!localStorage.getItem(KEYS.AUTH_USER);
  },
};
