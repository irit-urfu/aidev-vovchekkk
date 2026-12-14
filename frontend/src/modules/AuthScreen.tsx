import { useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, TextField, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconEye, IconEyeOff, IconLock, IconUsers, LogoMark } from '../shared/icons';
import type { User } from '../shared/types';

type Mode = 'login' | 'register';

export function AuthScreen(props: { onAuthenticated: (user: User) => void }): ReactElement {
  const { onAuthenticated } = props;
  const [mode, setMode] = useState<Mode>('login');
  const [login, setLogin] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const submit = async (): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      if (mode === 'login') {
        const result = await api.login(login, password);
        onAuthenticated(result.user);
      } else {
        await api.register(email, login, password);
        const result = await api.login(login, password);
        onAuthenticated(result.user);
      }
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="auth">
      <header className="topbar" style={{ height: 72 }}>
        <div className="logo" role="img" aria-label={t('appName')}>
          <LogoMark />
          <span className="logo__word">tripflow</span>
        </div>
        <span className="muted">{t('help')}</span>
      </header>

      <div className="auth__body">
        <form
          className="auth__card"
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

          <h1 className="auth__title">{t('authTitle')}</h1>
          <p className="auth__sub">{t('authSub')}</p>

          <div className="tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              className={mode === 'login' ? 'tab tab--active' : 'tab'}
              onClick={() => setMode('login')}
            >
              {t('tabLogin')}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              className={mode === 'register' ? 'tab tab--active' : 'tab'}
              onClick={() => setMode('register')}
            >
              {t('tabRegister')}
            </button>
          </div>

          <TextField
            label={t('login')}
            value={login}
            onChange={setLogin}
            icon={<IconUsers size={16} />}
            autoComplete="username"
            required
          />

          {mode === 'register' ? (
            <TextField
              label={t('email')}
              value={email}
              onChange={setEmail}
              type="email"
              inputMode="email"
              autoComplete="email"
              required
            />
          ) : null}

          <TextField
            label={t('password')}
            value={password}
            onChange={setPassword}
            type={showPassword ? 'text' : 'password'}
            icon={<IconLock size={16} />}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            required
            action={
              <button
                type="button"
                className="input__action"
                aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
                onClick={() => setShowPassword((prev) => !prev)}
              >
                {showPassword ? <IconEyeOff size={16} /> : <IconEye size={16} />}
              </button>
            }
          />

          {mode === 'register' ? (
            <p className="field__hint" style={{ marginTop: -8 }}>
              {t('passwordHint')}
            </p>
          ) : null}

          <p className="field__hint" style={{ marginTop: -8 }}>
            {t('passwordRecovery')}
          </p>

          <Button type="submit" block loading={pending}>
            {mode === 'login' ? t('signIn') : t('signUp')}
          </Button>

          <div className="row" style={{ justifyContent: 'center', gap: 4 }}>
            <span className="secondary" style={{ fontSize: 13 }}>
              {mode === 'login' ? t('noAccount') : t('haveAccount')}
            </span>
            <button
              type="button"
              className="link"
              onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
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
