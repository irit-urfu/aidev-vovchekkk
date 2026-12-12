import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, Field, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { MembersResponse, TripCard } from '../shared/types';

export function MembersPanel(props: { trip: TripCard }): ReactElement {
  const { trip } = props;
  const [data, setData] = useState<MembersResponse | null>(null);
  const [login, setLogin] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async (): Promise<void> => {
    try {
      setData(await api.members(trip.id));
    } catch (caught) {
      setError(toUiError(caught));
    }
  }, [trip.id]);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<unknown>): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action();
      await load();
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const isOwner = trip.role === 'owner';

  return (
    <div className="grid">
      <div className="card">
        <h2>{t('members')}</h2>
        {data === null ? (
          <p className="muted">{t('loading')}</p>
        ) : (
          <div className="trip-list">
            {data.members.map((member) => (
              <div className="row" key={member.userId} style={{ justifyContent: 'space-between' }}>
                <span>
                  {member.login}{' '}
                  <span className="badge">
                    {member.role === 'owner' ? t('owner') : t('editor')}
                  </span>
                </span>
                {isOwner && member.role !== 'owner' ? (
                  <Button
                    variant="danger"
                    disabled={pending}
                    onClick={() => void run(() => api.removeMember(trip.id, member.userId))}
                  >
                    {t('exclude')}
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </div>

      {isOwner ? (
        <div className="card grid">
          <h3>{t('invite')}</h3>
          <div className="row">
            <Field label={t('inviteByLogin')} value={login} onChange={setLogin} />
            <Button
              disabled={pending || login === ''}
              onClick={() => void run(() => api.createInvite(trip.id, login))}
            >
              {t('invite')}
            </Button>
          </div>
          {data !== null && data.invites !== null && data.invites.length > 0 ? (
            <div className="trip-list">
              <span className="muted">{t('pendingInvites')}</span>
              {data.invites.map((invite) => (
                <div className="row" key={invite.id} style={{ justifyContent: 'space-between' }}>
                  <span>{invite.inviteeLogin}</span>
                  <Button
                    variant="ghost"
                    disabled={pending}
                    onClick={() => void run(() => api.revokeInvite(invite.id))}
                  >
                    {t('revoke')}
                  </Button>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : (
        <div className="card">
          <Button variant="danger" disabled={pending} onClick={() => void run(() => api.leaveTrip(trip.id))}>
            {t('leave')}
          </Button>
        </div>
      )}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
