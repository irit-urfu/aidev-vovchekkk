import { useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { AlertBanner, Button, ErrorDialog, TextField, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconEye, IconEyeOff, IconLock, IconMail, IconUsers, LogoMark } from '../shared/icons';
import type { User } from '../shared/types';

type Mode = 'login' | 'register';

const LOGIN_RE = /^[A-Za-z0-9_]{3,30}$/;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function formatCountdown(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function AuthScreen(props: { onAuthenticated: (user: User) => void }): ReactElement {
  const { onAuthenticated } = props;
  const [mode, setMode] = useState<Mode>('login');
  const [login, setLogin] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [authError, setAuthError] = useState<string | null>(null);
  const [lockSeconds, setLockSeconds] = useState(0);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
    if (lockSeconds <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      setLockSeconds((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [lockSeconds]);

  const switchMode = (next: Mode): void => {
    setMode(next);
    setFieldErrors({});
    setAuthError(null);
  };

  const validateClient = (): Record<string, string> => {
    const next: Record<string, string> = {};
    if (!LOGIN_RE.test(login.trim())) {
      next.login = t('loginFormatError');
    }
    if (mode === 'register' && !EMAIL_RE.test(email.trim())) {
      next.email = t('emailFormatError');
    }
    if (password.length < 12 || password.length > 128) {
      next.password = t('passwordLengthError');
    }
    return next;
  };

  const submit = async (): Promise<void> => {
    if (lockSeconds > 0 || pending) {
      return;
    }
    setAuthError(null);
    const localErrors = validateClient();
    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors);
      return;
    }
    setFieldErrors({});
    setPending(true);
    try {
      if (mode === 'login') {
        const result = await api.login(login.trim(), password);
        onAuthenticated(result.user);
      } else {
        await api.register(email.trim(), login.trim(), password);
        const result = await api.login(login.trim(), password);
        onAuthenticated(result.user);
      }
    } catch (caught) {
      const ui = toUiError(caught);
      if (ui.status === 429 || ui.code === 'RATE_LIMITED') {
        setLockSeconds(ui.retryAfterSeconds ?? 15 * 60);
      } else if (ui.status === 401 || ui.code === 'AUTH_INVALID_CREDENTIALS') {
        setAuthError(t('invalidCredentials'));
      } else if (ui.fields !== undefined && ui.fields.length > 0) {
        const mapped: Record<string, string> = {};
        for (const item of ui.fields) {
          mapped[item.field] = item.message;
        }
        setFieldErrors(mapped);
      } else {
        setError(ui);
      }
    } finally {
      setPending(false);
    }
  };

  const locked = lockSeconds > 0;
  const disabled = pending || locked;

  return (
    <div className="auth">
      <header className="topbar topbar--auth">
        <div className="logo" role="img" aria-label={t('appName')}>
          <LogoMark />
          <span className="logo__word">tripflow</span>
        </div>
        <span className="muted" style={{ fontSize: 13, lineHeight: '19px' }}>
          {t('help')}
        </span>
      </header>

      <div className="auth__body">
        <form
          className="auth__card"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <div className="auth__logo">
            <div className="logo" role="img" aria-label={t('appName')}>
              <LogoMark />
              <span className="logo__word">tripflow</span>
            </div>
          </div>

          <h1 className="auth__title">{mode === 'login' ? t('authTitle') : t('registerTitle')}</h1>
          <p className="auth__sub">{t('authSub')}</p>

          <div className="tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              className={mode === 'login' ? 'tab tab--active' : 'tab'}
              onClick={() => switchMode('login')}
            >
              {t('tabLogin')}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              className={mode === 'register' ? 'tab tab--active' : 'tab'}
              onClick={() => switchMode('register')}
            >
              {t('tabRegister')}
            </button>
          </div>

          {locked ? (
            <AlertBanner tone="warning">
              {t('rateLimitAuth', { time: formatCountdown(lockSeconds) })}
            </AlertBanner>
          ) : null}

          {authError !== null && !locked ? (
            <AlertBanner tone="error">{authError}</AlertBanner>
          ) : null}

          <TextField
            label={t('login')}
            value={login}
            onChange={(value) => {
              setLogin(value);
              setFieldErrors((prev) => ({ ...prev, login: undefined as unknown as string }));
            }}
            placeholder={t('loginPlaceholder')}
            icon={<IconUsers size={16} />}
            autoComplete="username"
            disabled={disabled}
            error={fieldErrors.login}
            required
          />

          {mode === 'register' ? (
            <TextField
              label={t('email')}
              value={email}
              onChange={(value) => {
                setEmail(value);
                setFieldErrors((prev) => ({ ...prev, email: undefined as unknown as string }));
              }}
              placeholder={t('emailPlaceholder')}
              type="email"
              inputMode="email"
              icon={<IconMail size={16} />}
              autoComplete="email"
              disabled={disabled}
              error={fieldErrors.email}
              required
            />
          ) : null}

          <TextField
            label={t('password')}
            value={password}
            onChange={(value) => {
              setPassword(value);
              setFieldErrors((prev) => ({ ...prev, password: undefined as unknown as string }));
            }}
            placeholder="••••••••••••"
            type={showPassword ? 'text' : 'password'}
            icon={<IconLock size={16} />}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            disabled={disabled}
            error={fieldErrors.password}
            required
            action={
              <button
                type="button"
                className="input__action"
                aria-label={showPassword ? t('hidePassword') : t('showPassword')}
                onClick={() => setShowPassword((prev) => !prev)}
                disabled={disabled}
              >
                {showPassword ? <IconEyeOff size={16} /> : <IconEye size={16} />}
              </button>
            }
          />

          <p className="field__hint" style={{ marginTop: -4 }}>
            {mode === 'register' ? t('passwordHint') : t('passwordRecovery')}
          </p>

          <Button type="submit" block loading={pending} disabled={locked}>
            <span>
              {pending
                ? mode === 'login'
                  ? t('signingIn')
                  : t('signingUp')
                : mode === 'login'
                  ? t('signIn')
                  : t('signUp')}
            </span>
          </Button>

          <div className="row" style={{ justifyContent: 'center', gap: 4 }}>
            <span className="secondary" style={{ fontSize: 13, lineHeight: '19px' }}>
              {mode === 'login' ? t('noAccount') : t('haveAccount')}
            </span>
            <button
              type="button"
              className="link"
              onClick={() => switchMode(mode === 'login' ? 'register' : 'login')}
            >
              {mode === 'login' ? t('signUp') : t('signIn')}
            </button>
          </div>
        </form>

        <p className="auth__legal">{t('legal')}</p>
      </div>

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
