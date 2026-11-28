'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
  faUser,
  faLock,
  faCircleExclamation,
  faCheck,
  faArrowRight,
} from '@fortawesome/free-solid-svg-icons';
import InputField from './InputField';
import { guardarSesion } from '@/hooks/useAuth';
import { api, describirError } from '@/lib/api';
import styles from './LoginForm.module.css';

type Turno = 'Turno Mañana' | 'Turno Tarde';

export default function LoginForm() {
  const router = useRouter();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);
  const [assignedTurno, setAssignedTurno] = useState<Turno | null>(null);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);

    if (!username.trim()) {
      setError('Por favor, ingresa tu usuario.');
      return;
    }
    if (!password.trim()) {
      setError('Por favor, ingresa tu contraseña.');
      return;
    }

    setIsLoading(true);

    try {
      const sesion = await api.auth.login({
        usuario: username.trim(),
        contrasena: password,
      });

      const turno = sesion.turnoAdmin;

      try {
        guardarSesion(turno, sesion.usuario.username);
      } catch (err) {
        console.error('Error al guardar en localStorage', err);
      }

      setAssignedTurno(turno);
      setIsLoading(false);
      setIsSuccess(true);

      setTimeout(() => {
        router.push('/dashboard');
      }, 600);
    } catch (err) {
      setIsLoading(false);
      setError(describirError(err));
    }
  };

  return (
    <form onSubmit={handleSubmit} noValidate>
      {error && (
        <div className={styles.errorBanner} role="alert">
          <FontAwesomeIcon icon={faCircleExclamation} />
          <span>{error}</span>
        </div>
      )}

      <InputField
        id="inputUsername"
        label="Usuario"
        type="text"
        value={username}
        onChange={(e) => {
          setUsername(e.target.value);
          if (error) setError(null);
        }}
        autoComplete="username"
        icon={<FontAwesomeIcon icon={faUser} />}
      />

      <InputField
        id="inputPassword"
        label="Contraseña"
        type="password"
        value={password}
        onChange={(e) => {
          setPassword(e.target.value);
          if (error) setError(null);
        }}
        autoComplete="current-password"
        icon={<FontAwesomeIcon icon={faLock} />}
      />

      <button
        type="submit"
        id="btnSubmitLogin"
        className={styles.btnSubmitLogin}
        disabled={isLoading || isSuccess}
      >
        {isLoading ? (
          <>
            <span className={styles.spinner} aria-hidden="true" />
            <span>Verificando credenciales...</span>
          </>
        ) : isSuccess ? (
          <>
            <FontAwesomeIcon icon={faCheck} />
            <span>¡Ingreso correcto! Entrando al sistema...</span>
          </>
        ) : (
          <>
            <span>Iniciar Sesión</span>
            <FontAwesomeIcon icon={faArrowRight} />
          </>
        )}
      </button>

      {isSuccess && assignedTurno && (
        <div className={styles.successBanner} role="status">
          <span>
            Ingresando con <strong>{assignedTurno}</strong>
          </span>
        </div>
      )}
    </form>
  );
}
