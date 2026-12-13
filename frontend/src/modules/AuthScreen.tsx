import { useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, Field, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { ErrorDialog } from '../shared/ui';
import type { User } from '../shared/types';

export function AuthScreen(props: { onAuthenticated: (user: User) => void }): ReactElement {
  const { onAuthenticated } = props;
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [login, setLogin] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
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
    <div className="center">
      <form
        className="card grid"
        style={{ maxWidth: 420, width: '100%' }}
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <h1>{t('authTitle')}</h1>
        <Field label={t('login')} value={login} onChange={setLogin} required />
        {mode === 'register' ? (
          <Field label={t('email')} value={email} onChange={setEmail} type="email" required />
        ) : null}
        <Field label={t('password')} value={password} onChange={setPassword} type="password" required />
        {mode === 'register' ? <p className="field-hint">{t('passwordHint')}</p> : null}
        <Button type="submit" loading={pending}>
          {mode === 'login' ? t('signIn') : t('signUp')}
        </Button>
        <Button
          variant="ghost"
          onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
        >
          {mode === 'login' ? t('registerHint') : t('loginHint')}
        </Button>
      </form>
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
