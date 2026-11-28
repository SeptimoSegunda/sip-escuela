/**
 * SIPnr — Cliente HTTP de la API.
 *
 * Reemplaza el acceso directo a localStorage. Todos los hooks de dominio
 * pasan por aquí. El turno activo viaja en `X-Active-Shift` (en ASCII para
 * que el header sea válido: "manana" / "tarde").
 */
import type {
  AuditLog,
  Autor,
  CategoriaAudit,
  Dano,
  Editorial,
  EstadoCopia,
  EstadoPosterior,
  EstadoSocio,
  Libro,
  Prestamo,
  SeveridadDano,
  Socio,
  TipoSocio,
  TurnoAdmin,
} from '@/types';

const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'
).replace(/\/+$/, '');

/* ── Bus de refresco entre hooks ─────────────────────────── */

export type Topic =
  | 'libros'
  | 'socios'
  | 'prestamos'
  | 'danos'
  | 'auditoria'
  | 'autores'
  | 'editoriales';

const listeners = new Map<Topic, Set<() => void>>();

export function onDataChange(topic: Topic, cb: () => void): () => void {
  if (!listeners.has(topic)) listeners.set(topic, new Set());
  listeners.get(topic)!.add(cb);
  return () => {
    listeners.get(topic)?.delete(cb);
  };
}

export function notifyDataChange(...topics: Topic[]): void {
  for (const topic of topics) {
    listeners.get(topic)?.forEach((cb) => cb());
  }
}

/* ── Turno activo ────────────────────────────────────────── */

function turnoActivo(): 'manana' | 'tarde' {
  if (typeof window === 'undefined') return 'manana';
  try {
    const raw = localStorage.getItem('SIP_CURRENT_ADMIN');
    if (!raw) return 'manana';
    const turno = String(JSON.parse(raw));
    return turno.toLowerCase().includes('tarde') ? 'tarde' : 'manana';
  } catch {
    return 'manana';
  }
}

/* ── Fetch base ──────────────────────────────────────────── */

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function mensajeDeError(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          item && typeof item === 'object' && 'msg' in item
            ? String((item as { msg: unknown }).msg)
            : String(item)
        )
        .join(' · ');
    }
  }
  return `Error ${status}`;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  headers.set('X-Active-Shift', turnoActivo());

  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    cache: 'no-store',
  });

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      /* respuesta sin JSON */
    }
    throw new ApiError(res.status, mensajeDeError(body, res.status));
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const enc = encodeURIComponent;

/* ── Payloads ────────────────────────────────────────────── */

export interface SocioPayload {
  apellido: string;
  nombre: string;
  tipo: TipoSocio;
  dni: string;
  email?: string;
  estado?: EstadoSocio;
}

export interface LibroPayload {
  isbn?: string;
  titulo: string;
  subtitulo?: string;
  autor?: string;
  autores?: { nombre: string; rol: string }[];
  categoria?: string;
  ubicacion?: string;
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
  copias?: { id?: string; inventarioNum?: string; estado?: EstadoCopia }[];
}

export interface CopiaPayload {
  libroId: string;
  inventarioNum?: string;
  estado?: EstadoCopia;
}

export interface PrestamoPayload {
  socioId: string;
  copiaId: string;
}

export interface DanoPayload {
  socioId: string;
  copiaId: string;
  severidad: SeveridadDano;
  descripcion: string;
  estadoPosterior?: EstadoPosterior;
}

export interface AuditoriaPayload {
  categoria: CategoriaAudit;
  accion: string;
  descripcion: string;
  admin?: TurnoAdmin;
}

export interface AutorPayload {
  nombre: string;
  apellido: string;
}

export interface EditorialPayload {
  nombre: string;
}

export interface LoginPayload {
  usuario: string;
  contrasena: string;
}

export interface LoginResponse {
  usuario: {
    id: number;
    nombre: string;
    username: string;
    turno: string;
    activo: boolean;
    turnoAdmin: TurnoAdmin;
  };
  turno: string;
  turnoAdmin: TurnoAdmin;
}

/* ── Endpoints ───────────────────────────────────────────── */

export const api = {
  auth: {
    login: (data: LoginPayload) =>
      apiFetch<LoginResponse>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
  },

  libros: {
    list: () => apiFetch<Libro[]>('/api/libros/'),
    get: (id: string) => apiFetch<Libro>(`/api/libros/${enc(id)}`),
    create: (data: LibroPayload) =>
      apiFetch<Libro>('/api/libros/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: Partial<LibroPayload>) =>
      apiFetch<Libro>(`/api/libros/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/libros/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  copias: {
    create: (data: CopiaPayload) =>
      apiFetch<Libro['copias'][number]>('/api/copias/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: { estado?: EstadoCopia }) =>
      apiFetch<Libro['copias'][number]>(`/api/copias/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/copias/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  socios: {
    list: () => apiFetch<Socio[]>('/api/socios/'),
    create: (data: SocioPayload) =>
      apiFetch<Socio>('/api/socios/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: Partial<SocioPayload>) =>
      apiFetch<Socio>(`/api/socios/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/socios/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  prestamos: {
    list: () => apiFetch<Prestamo[]>('/api/prestamos/'),
    create: (data: PrestamoPayload) =>
      apiFetch<Prestamo>('/api/prestamos/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (
      id: string,
      data: { estado?: Prestamo['estado']; fechaDevolucion?: string }
    ) =>
      apiFetch<Prestamo>(`/api/prestamos/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/prestamos/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  danos: {
    list: () => apiFetch<Dano[]>('/api/danos/'),
    create: (data: DanoPayload) =>
      apiFetch<Dano>('/api/danos/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/danos/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  auditoria: {
    list: () => apiFetch<AuditLog[]>('/api/auditoria/'),
    create: (data: AuditoriaPayload) =>
      apiFetch<AuditLog>('/api/auditoria/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
  },

  autores: {
    list: () => apiFetch<Autor[]>('/api/autores/'),
    create: (data: AutorPayload) =>
      apiFetch<Autor>('/api/autores/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: Partial<AutorPayload>) =>
      apiFetch<Autor>(`/api/autores/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/autores/${enc(id)}`, {
        method: 'DELETE',
      }),
  },

  editoriales: {
    list: () => apiFetch<Editorial[]>('/api/editoriales/'),
    create: (data: EditorialPayload) =>
      apiFetch<Editorial>('/api/editoriales/', {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: Partial<EditorialPayload>) =>
      apiFetch<Editorial>(`/api/editoriales/${enc(id)}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
    remove: (id: string) =>
      apiFetch<{ detail: string }>(`/api/editoriales/${enc(id)}`, {
        method: 'DELETE',
      }),
  },
};

/** Error legible para mostrar en consola/alertas. */
export function describirError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Error de conexión con el servidor';
}
