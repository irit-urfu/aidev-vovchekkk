import { useState } from 'react';
import type { ReactElement } from 'react';
import { ApiError, api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  AlertBanner,
  Avatar,
  Badge,
  Button,
  ErrorDialog,
  Spinner,
  StateCard,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconCalendar, IconCheck, IconClock, IconMail, IconMapPin, IconX } from '../shared/icons';
import { dayCount, daysLabel, formatRangeDotted, plural } from '../shared/format';
import type { IncomingInviteItem } from '../shared/types';

function computeRemainingDays(expiresAt?: string): number {
  if (expiresAt === undefined) {
    return 30;
  }
  const diffMs = Date.parse(expiresAt) - Date.now();
  if (Number.isNaN(diffMs)) {
    return 30;
  }
  return Math.max(1, Math.min(30, Math.ceil(diffMs / 86_400_000)));
}

export function InvitesScreen(props: {
  invites: IncomingInviteItem[] | null;
  onChanged: () => Promise<void>;
  onOpenTrips: () => void;
}): ReactElement {
  const { invites, onChanged, onOpenTrips } = props;
  const [busyId, setBusyId] = useState<string | null>(null);
  const [revokedIds, setRevokedIds] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<UiError | null>(null);

  async function respond(inviteId: string, accept: boolean): Promise<void> {
    setBusyId(inviteId);
    try {
      if (accept) {
        await api.acceptInvite(inviteId);
        notify('success', t('toastAccepted'));
      } else {
        await api.rejectInvite(inviteId);
        notify('info', t('toastRejected'));
      }
      await onChanged();
    } catch (caught) {
      if (caught instanceof ApiError && (caught.status === 404 || caught.status === 409 || caught.status === 410)) {
        setRevokedIds((prev) => ({ ...prev, [inviteId]: true }));
        return;
      }
      setError(toUiError(caught));
    } finally {
      setBusyId(null);
    }
  }

  if (invites === null) {
    return (
      <div className="center">
        <Spinner />
      </div>
    );
  }

  const activeInvites = invites.filter((item) => !revokedIds[item.inviteId]);
  const activeCount = activeInvites.length;
  const newWord = plural(activeCount, [t('invitesNewOne'), t('invitesNewMany'), t('invitesNewMany')]);

  return (
    <div className="stack stack--lg">
      <div className="section-head">
        <div className="stack stack--sm">
          <h1 className="h1">{t('invitesTitle')}</h1>
          <span className="secondary desktop-only" style={{ fontSize: 14 }}>
            {activeCount === 0 && invites.length > 0
              ? `${t('invitesSub')} · ${t('activeInvitesZero')}`
              : `${t('invitesSub')} · ${activeCount}`}
          </span>
          <span className="secondary mobile-only" style={{ fontSize: 13 }}>
            {activeCount} {newWord} {plural(activeCount, [t('invitesOne'), t('invitesFew'), t('invitesMany')])}
          </span>
        </div>
        {activeCount > 0 ? (
          <span className="desktop-only">
            <Badge tone="clay">{`${activeCount} ${newWord}`}</Badge>
          </span>
        ) : null}
      </div>

      {invites.length === 0 ? (
        <StateCard
          icon={<IconMail size={32} />}
          tone="pine"
          maxWidth={640}
          title={t('emptyInvitesTitle')}
          body={t('emptyInvitesBody')}
          action={
            <Button onClick={onOpenTrips}>
              <IconMapPin size={16} />
              <span>{t('toMyTrips')}</span>
            </Button>
          }
        />
      ) : (
        <div className="stack">
          {invites.map((invite) => {
            const isRevoked = Boolean(revokedIds[invite.inviteId]);
            const isBusy = busyId === invite.inviteId;
            const days = dayCount(invite.startDate, invite.endDate);
            const remain = computeRemainingDays(invite.expiresAt);

            return (
              <article key={invite.inviteId} className="card invite-card">
                <div className="row" style={{ gap: 12 }}>
                  <Avatar name={invite.ownerLogin} owner={!isRevoked} muted={isRevoked} />
                  <div className="stack" style={{ gap: 2, minWidth: 0, flex: 1 }}>
                    <span className="secondary desktop-only" style={{ fontSize: 14, lineHeight: '20px' }}>
                      {invite.ownerLogin} {t('inviteFrom')}
                    </span>
                    <span className="secondary mobile-only" style={{ fontSize: 12, lineHeight: '17px' }}>
                      {invite.ownerLogin} {t('inviteFromShort')}
                    </span>
                    <strong
                      style={{
                        fontSize: 18,
                        lineHeight: '26px',
                        fontWeight: 600,
                        color: isRevoked ? 'var(--muted)' : 'var(--ink)',
                      }}
                    >
                      «{invite.tripTitle}»
                    </strong>
                  </div>
                  <span className="desktop-only">
                    <Badge tone={isRevoked ? 'sand' : 'amber'}>
                      {isRevoked ? t('revokedBadge') : t('awaitingDecision')}
                    </Badge>
                  </span>
                </div>

                <div className="invite-details">
                  <span className="row secondary" style={{ gap: 8, fontSize: 13 }}>
                    <IconMapPin size={16} />
                    <span>{invite.city}</span>
                  </span>
                  <span className="row secondary" style={{ gap: 8, fontSize: 13 }}>
                    <IconCalendar size={16} />
                    <span>
                      {formatRangeDotted(invite.startDate, invite.endDate)} · {daysLabel(days)}
                    </span>
                  </span>
                </div>

                {isRevoked ? (
                  <AlertBanner tone="error">{t('revokedBanner')}</AlertBanner>
                ) : (
                  <div className="row" style={{ gap: 8, fontSize: 14, color: 'var(--ink)' }}>
                    <span style={{ color: 'var(--amber-ink)', display: 'inline-flex' }}>
                      <IconClock size={16} />
                    </span>
                    <span className="desktop-only">{t('inviteRemain', { n: remain })}</span>
                    <span className="mobile-only">{t('inviteRemainShort', { n: remain })}</span>
                  </div>
                )}

                <div className="invite-actions">
                  <Button
                    disabled={isBusy || isRevoked}
                    onClick={() => void respond(invite.inviteId, true)}
                  >
                    {!isRevoked ? <IconCheck size={16} /> : null}
                    <span>{t('accept')}</span>
                  </Button>
                  <Button
                    variant="outline"
                    disabled={isBusy || isRevoked}
                    onClick={() => void respond(invite.inviteId, false)}
                  >
                    {!isRevoked ? <IconX size={16} /> : null}
                    <span>{t('reject')}</span>
                  </Button>
                  <span className="grow desktop-only" />
                  <span className="desktop-only" style={{ fontSize: 14, color: 'var(--ink)' }}>
                    {t('inviteMore')}
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
