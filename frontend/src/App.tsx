import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from './shared/api';
import { t } from './shared/i18n';
import { Avatar, Button, Modal, OfflineBanner, Spinner, Toasts } from './shared/ui';
import { IconLogout, IconMail, IconMapPin, IconUsers, LogoMark } from './shared/icons';
import type { IncomingInviteItem, User } from './shared/types';
import { AuthScreen } from './modules/AuthScreen';
import { TripsScreen } from './modules/TripsScreen';
import { InvitesScreen } from './modules/InvitesScreen';
import { TripDetail } from './modules/TripDetail';

type View = 'trips' | 'invites';

export function App(): ReactElement {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<View>('trips');
  const [selectedTripId, setSelectedTripId] = useState<string | null>(null);
  const [invites, setInvites] = useState<IncomingInviteItem[] | null>(null);
  const [online, setOnline] = useState<boolean>(navigator.onLine);
  const [profileOpen, setProfileOpen] = useState(false);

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
      setUser(null);
    }
    setUser(null);
    setInvites(null);
    setSelectedTripId(null);
    setProfileOpen(false);
    setView('trips');
  }, []);

  const retryConnection = useCallback((): void => {
    setOnline(navigator.onLine);
    if (user !== null) {
      void reloadInvites();
    }
  }, [user, reloadInvites]);

  const openView = useCallback(
    (next: View): void => {
      setView(next);
      if (user !== null) {
        void reloadInvites();
      }
    },
    [user, reloadInvites],
  );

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

  if (selectedTripId !== null) {
    return (
      <div className="app">
        {!online ? <OfflineBanner onRetry={retryConnection} /> : null}
        <TripDetail
          tripId={selectedTripId}
          currentUserLogin={user.login}
          onBack={() => {
            setSelectedTripId(null);
            void reloadInvites();
          }}
        />
        <Toasts />
      </div>
    );
  }

  return (
    <div className="app">
      {!online ? <OfflineBanner onRetry={retryConnection} /> : null}

      <header className="topbar">
        <button
          type="button"
          className="logo"
          aria-label={t('appName')}
          onClick={() => openView('trips')}
        >
          <LogoMark />
          <span className="logo__word">tripflow</span>
        </button>

        <nav className="topnav" aria-label={t('mainNavLabel')}>
          <button
            type="button"
            className={view === 'trips' ? 'navlink navlink--active' : 'navlink'}
            onClick={() => openView('trips')}
          >
            {t('trips')}
          </button>
          <button
            type="button"
            className={view === 'invites' ? 'navlink navlink--active' : 'navlink'}
            onClick={() => openView('invites')}
          >
            <span>{t('invites')}</span>
            {inviteCount > 0 ? <span className="navlink__badge">{inviteCount}</span> : null}
          </button>
        </nav>

        <div className="profile">
          <Avatar name={user.login} owner />
          <span className="profile__name">{user.login}</span>
          <Button variant="ghost" onClick={() => void handleLogout()}>
            <span>{t('signOut')}</span>
          </Button>
        </div>

        <div className="mobile-actions">
          <button
            type="button"
            className="mobile-mail-btn"
            aria-label={t('invites')}
            onClick={() => openView('invites')}
          >
            <IconMail size={18} />
            {inviteCount > 0 ? <span className="mobile-mail-btn__dot">{inviteCount}</span> : null}
          </button>
          <button
            type="button"
            className="logo"
            aria-label={t('profileTab')}
            onClick={() => setProfileOpen(true)}
          >
            <Avatar name={user.login} owner />
          </button>
        </div>
      </header>

      <main className="content">
        {view === 'trips' ? (
          <TripsScreen
            invites={invites}
            onOpenInvites={() => openView('invites')}
            onOpenTrip={(tripId) => setSelectedTripId(tripId)}
          />
        ) : (
          <InvitesScreen
            invites={invites}
            onChanged={reloadInvites}
            onOpenTrips={() => openView('trips')}
          />
        )}
      </main>

      <nav className="mobile-bottom-nav" aria-label={t('bottomNavLabel')}>
        <button
          type="button"
          className={
            view === 'trips' ? 'mobile-bottom-nav__item mobile-bottom-nav__item--active' : 'mobile-bottom-nav__item'
          }
          onClick={() => openView('trips')}
        >
          <IconMapPin size={20} />
          <span>{t('tripsShort')}</span>
        </button>
        <button
          type="button"
          className={
            view === 'invites'
              ? 'mobile-bottom-nav__item mobile-bottom-nav__item--active'
              : 'mobile-bottom-nav__item'
          }
          onClick={() => openView('invites')}
        >
          <IconMail size={20} />
          <span>{t('invites')}</span>
        </button>
        <button
          type="button"
          className="mobile-bottom-nav__item"
          onClick={() => setProfileOpen(true)}
        >
          <IconUsers size={20} />
          <span>{t('profileTab')}</span>
        </button>
      </nav>

      {profileOpen ? (
        <Modal
          title={t('profileTab')}
          onClose={() => setProfileOpen(false)}
          maxWidth={400}
          footer={
            <div className="modal__actions modal__actions--end" style={{ width: '100%' }}>
              <Button variant="outline" onClick={() => setProfileOpen(false)}>
                {t('cancel')}
              </Button>
              <Button variant="danger" onClick={() => void handleLogout()}>
                <IconLogout size={16} />
                <span>{t('signOut')}</span>
              </Button>
            </div>
          }
        >
          <div className="listrow listrow--flat">
            <Avatar name={user.login} owner />
            <div className="listrow__body">
              <span className="listrow__name">{user.login}</span>
              <span className="listrow__sub">{user.email}</span>
            </div>
          </div>
        </Modal>
      ) : null}

      <Toasts />
    </div>
  );
}
