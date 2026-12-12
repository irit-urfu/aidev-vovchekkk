import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from './shared/api';
import { t } from './shared/i18n';
import { Button, Spinner } from './shared/ui';
import type { User } from './shared/types';
import { AuthScreen } from './modules/AuthScreen';
import { TripsScreen } from './modules/TripsScreen';
import { InvitesScreen } from './modules/InvitesScreen';

export function App(): ReactElement {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<'trips' | 'invites'>('trips');

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const handleLogout = useCallback(async (): Promise<void> => {
    try {
      await api.logout();
    } catch {
      /* сессия могла истечь — выходим локально */
    }
    setUser(null);
    setView('trips');
  }, []);

  if (loading) {
    return (
      <div className="center">
        <Spinner />
      </div>
    );
  }

  if (user === null) {
    return <AuthScreen onAuthenticated={setUser} />;
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">{t('appName')}</div>
        <nav className="nav">
          <button
            className={view === 'trips' ? 'nav-item active' : 'nav-item'}
            onClick={() => setView('trips')}
          >
            {t('trips')}
          </button>
          <button
            className={view === 'invites' ? 'nav-item active' : 'nav-item'}
            onClick={() => setView('invites')}
          >
            {t('invites')}
          </button>
        </nav>
        <div className="user-box">
          <span>{user.login}</span>
          <Button variant="ghost" onClick={() => void handleLogout()}>
            {t('signOut')}
          </Button>
        </div>
      </header>
      <main className="content">
        {view === 'trips' ? <TripsScreen /> : <InvitesScreen />}
      </main>
    </div>
  );
}
