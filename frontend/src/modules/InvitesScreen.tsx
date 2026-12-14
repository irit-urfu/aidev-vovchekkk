import type { ReactElement } from 'react';
import { useState } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Avatar, Badge, Button, ErrorDialog, Spinner, notify, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconCalendar, IconCheck, IconClock, IconMapPin, IconX } from '../shared/icons';
import { dayCount, daysLabel, formatRangeDotted } from '../shared/format';
import type { IncomingInviteItem } from '../shared/types';

export function InvitesScreen(props: {
  invites: IncomingInviteItem[] | null;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { invites, onChanged } = props;
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const act = async (
    action: (inviteId: string) => Promise<unknown>,
    inviteId: string,
    toast: string,
  ): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action(inviteId);
      notify('success', toast);
      await onChanged();
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const count = invites?.length ?? 0;

  return (
    <div className="stack stack--lg">
      <div className="section-head">
        <div className="stack stack--sm">
          <h1 className="h1">{t('invitesTitle')}</h1>
          <p className="secondary">
            {t('invitesSub')}
            {invites !== null ? ` · ${count}` : ''}
          </p>
        </div>
        {count > 0 ? (
          <Badge tone="clay">
            {count} {t('newBadge')}
          </Badge>
        ) : null}
      </div>

      {invites === null ? (
        <div className="center">
          <Spinner />
        </div>
      ) : invites.length === 0 ? (
        <p className="muted">{t('emptyInvites')}</p>
      ) : (
        <div className="stack">
          {invites.map((invite) => (
            <article className="card stack" key={invite.inviteId} style={{ padding: 24, maxWidth: 760 }}>
              <div className="row" style={{ gap: 12, alignItems: 'center' }}>
                <Avatar name={invite.ownerLogin} owner />
                <div className="grow">
                  <div className="secondary">{invite.ownerLogin} {t('inviteFrom')}</div>
                  <div style={{ fontFamily: 'var(--font-ui)', fontSize: 18, fontWeight: 600 }}>
                    «{invite.tripTitle}»
                  </div>
                </div>
                <Badge tone="amber">{t('awaitingDecision')}</Badge>
              </div>

              <div className="row" style={{ gap: 16 }}>
                <span className="row" style={{ gap: 8 }}>
                  <IconMapPin size={16} style={{ color: 'var(--muted)' }} />
                  <span className="secondary" style={{ fontSize: 13 }}>
                    {invite.city}
                  </span>
                </span>
                <span className="row" style={{ gap: 8 }}>
                  <IconCalendar size={16} style={{ color: 'var(--muted)' }} />
                  <span className="secondary" style={{ fontSize: 13 }}>
                    {formatRangeDotted(invite.startDate, invite.endDate)} ·{' '}
                    {daysLabel(dayCount(invite.startDate, invite.endDate))}
                  </span>
                </span>
              </div>

              <div className="row" style={{ gap: 8 }}>
                <IconClock size={16} style={{ color: 'var(--amber-ink)' }} />
                <span>{t('inviteRemain', { n: 30 })}</span>
              </div>

              <div className="row" style={{ gap: 12 }}>
                <Button
                  disabled={pending}
                  onClick={() => void act(api.acceptInvite, invite.inviteId, t('toastAccepted'))}
                >
                  <IconCheck size={16} />
                  {t('accept')}
                </Button>
                <Button
                  variant="outline"
                  disabled={pending}
                  onClick={() => void act(api.rejectInvite, invite.inviteId, t('toastRejected'))}
                >
                  <IconX size={16} />
                  {t('reject')}
                </Button>
                <span className="muted" style={{ fontSize: 14 }}>
                  {t('inviteMore')}
                </span>
              </div>
            </article>
          ))}
        </div>
      )}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
