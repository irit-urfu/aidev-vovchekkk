import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, Spinner, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { IncomingInviteItem } from '../shared/types';

export function InvitesScreen(): ReactElement {
  const [invites, setInvites] = useState<IncomingInviteItem[] | null>(null);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await api.invites();
      setInvites(result.items);
    } catch (caught) {
      setError(toUiError(caught));
      setInvites([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const act = async (action: (inviteId: string) => Promise<unknown>, inviteId: string): Promise<void> => {
    try {
      await action(inviteId);
      await load();
    } catch (caught) {
      setError(toUiError(caught));
    }
  };

  return (
    <div className="grid">
      <h1>{t('invites')}</h1>
      {invites === null ? (
        <div className="center">
          <Spinner />
        </div>
      ) : invites.length === 0 ? (
        <p className="muted">—</p>
      ) : (
        <div className="trip-list">
          {invites.map((invite) => (
            <div className="card trip-card" key={invite.inviteId}>
              <div>
                <h3>{invite.tripTitle}</h3>
                <p className="muted">
                  {invite.city} · {invite.startDate} — {invite.endDate}
                </p>
                <span className="badge">{invite.ownerLogin}</span>
              </div>
              <div className="row">
                <Button onClick={() => void act(api.acceptInvite, invite.inviteId)}>
                  {t('accept')}
                </Button>
                <Button variant="ghost" onClick={() => void act(api.rejectInvite, invite.inviteId)}>
                  {t('reject')}
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
