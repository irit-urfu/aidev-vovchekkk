import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from './shared/api';
import { t } from './shared/i18n';
import { Avatar, Button, Spinner, Toasts } from './shared/ui';
import { LogoMark } from './shared/icons';
import type { IncomingInviteItem, User } from './shared/types';
import { AuthScreen } from './modules/AuthScreen';
import { TripsScreen } from './modules/TripsScreen';
import { InvitesScreen } from './modules/InvitesScreen';

type View = 'trips' | 'invites';

export function App(): ReactElement {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<View>('trips');
  const [invites, setInvites] = useState<IncomingInviteItem[] | null>(null);
  const [online, setOnline] = useState<boolean>(navigator.onLine);

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const reloadInvites = useCallback(async (): Promise<void> => {
    try {
      const result = await api.invites();
      setInvites(result.items);
    } catch {
      setInvites([]);
    }
  }, []);

  useEffect(() => {
    if (user !== null) {
      void reloadInvites();
    }
  }, [user, reloadInvites]);

  useEffect(() => {
    const goOnline = (): void => setOnline(true);
    const goOffline = (): void => setOnline(false);
    window.addEventListener('online', goOnline);
    window.addEventListener('offline', goOffline);
    return () => {
      window.removeEventListener('online', goOnline);
      window.removeEventListener('offline', goOffline);
    };
  }, []);

  const handleLogout = useCallback(async (): Promise<void> => {
    try {
      await api.logout();
    } catch {
      /* сессия могла истечь — выходим локально */
    }
    setUser(null);
    setInvites(null);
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
    return (
      <>
        <AuthScreen onAuthenticated={setUser} />
        <Toasts />
      </>
    );
  }

  const inviteCount = invites?.length ?? 0;

  return (
    <div className="app">
      {!online ? (
        <div className="banner" style={{ borderRadius: 0, justifyContent: 'center' }}>
          {t('offlineBanner')}
        </div>
      ) : null}

      <header className="topbar">
        <div className="logo" role="img" aria-label={t('appName')}>
          <LogoMark />
          <span className="logo__word">tripflow</span>
        </div>

        <nav className="topnav">
          <button
            type="button"
            className={view === 'trips' ? 'navlink navlink--active' : 'navlink'}
            onClick={() => setView('trips')}
          >
            {t('trips')}
          </button>
          <button
            type="button"
            className={view === 'invites' ? 'navlink navlink--active' : 'navlink'}
            onClick={() => setView('invites')}
          >
            {t('invites')}
            {inviteCount > 0 ? <span className="navlink__badge">{inviteCount}</span> : null}
          </button>
        </nav>

        <div className="profile">
          <Avatar name={user.login} owner />
          <span className="profile__name">{user.login}</span>
          <Button variant="ghost" onClick={() => void handleLogout()}>
            {t('signOut')}
          </Button>
        </div>
      </header>

      <main className="content">
        {view === 'trips' ? (
          <TripsScreen
            invites={invites}
            onOpenInvites={() => setView('invites')}
            onInvitesChanged={reloadInvites}
          />
        ) : (
          <InvitesScreen invites={invites} onChanged={reloadInvites} />
        )}
      </main>

      <Toasts />
    </div>
  );
}
