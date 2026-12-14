import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  Avatar,
  Badge,
  Button,
  ConfirmDialog,
  ErrorDialog,
  Modal,
  TextField,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconMail, IconPlus, IconUsers } from '../shared/icons';
import type { MembersResponse, TripCard } from '../shared/types';

export function MembersPanel(props: {
  trip: TripCard;
  onClose: () => void;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { trip, onClose, onChanged } = props;
  const [data, setData] = useState<MembersResponse | null>(null);
  const [login, setLogin] = useState('');
  const [pending, setPending] = useState(false);
  const [confirmUser, setConfirmUser] = useState<{ id: string; login: string } | null>(null);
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

  const run = async (action: () => Promise<unknown>, toast?: string): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action();
      await load();
      await onChanged();
      if (toast !== undefined) {
        notify('success', toast);
      }
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const isOwner = trip.role === 'owner';
  const members = data?.members ?? [];
  const invites = data?.invites ?? [];

  return (
    <Modal
      title={t('membersTitle')}
      onClose={onClose}
      titleIsHeading={false}
      footer={
        isOwner ? undefined : (
          <div className="modal__actions modal__actions--end">
            <Button
              variant="danger"
              disabled={pending}
              onClick={() => void run(() => api.leaveTrip(trip.id), t('toastLeft'))}
            >
              {t('leave')}
            </Button>
          </div>
        )
      }
    >
      <div className="row" style={{ gap: 10, alignItems: 'flex-end' }}>
        <div className="grow">
          <TextField
            label={t('inviteByLogin')}
            value={login}
            onChange={setLogin}
            icon={<IconUsers size={16} />}
          />
        </div>
        <Button
          disabled={pending || login.trim() === ''}
          onClick={() => {
            const value = login;
            setLogin('');
            void run(() => api.createInvite(trip.id, value), t('toastInviteSent'));
          }}
        >
          <IconPlus size={16} />
          {t('invite')}
        </Button>
      </div>

      <div style={{ height: 1, background: 'var(--line)' }} />

      <div className="stack stack--sm">
        <span style={{ fontWeight: 500 }}>{t('membersSection')}</span>
        {members.map((member) => (
          <div
            key={member.userId}
            className="listrow listrow--flat"
            style={{ justifyContent: 'space-between' }}
          >
            <div className="row" style={{ gap: 12 }}>
              <Avatar name={member.login} owner={member.role === 'owner'} />
              <span className="listrow__body">
                <span className="listrow__name">{member.login}</span>
                <span className="listrow__sub">
                  {member.role === 'owner' ? t('owner') : t('editor')}
                </span>
              </span>
            </div>
            {member.role === 'owner' ? (
              <Badge tone="pine">{t('owner')}</Badge>
            ) : isOwner ? (
              <Button
                variant="ghost"
                disabled={pending}
                onClick={() => setConfirmUser({ id: member.userId, login: member.login })}
              >
                {t('exclude')}
              </Button>
            ) : null}
          </div>
        ))}

        {isOwner ? <p className="muted" style={{ fontSize: 14 }}>{t('ownerNote')}</p> : null}
      </div>

      {isOwner && invites.length > 0 ? (
        <div className="stack stack--sm">
          <span style={{ fontWeight: 500 }}>{t('sentInvites')}</span>
          {invites.map((invite) => (
            <div className="listrow" key={invite.id} style={{ justifyContent: 'space-between' }}>
              <div className="row" style={{ gap: 12 }}>
                <span className="listrow__icon">
                  <IconMail size={16} />
                </span>
                <span className="listrow__name">{invite.inviteeLogin}</span>
              </div>
              <div className="row" style={{ gap: 8 }}>
                <Badge tone="amber">{t('pendingAnswer')}</Badge>
                <Button
                  variant="ghost"
                  disabled={pending}
                  onClick={() => void run(() => api.revokeInvite(invite.id), t('toastRevoked'))}
                >
                  {t('revoke')}
                </Button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {confirmUser !== null ? (
        <ConfirmDialog
          title={`Исключить ${confirmUser.login}?`}
          message="Участник потеряет доступ к поездке и её расписанию."
          confirmLabel={t('exclude')}
          onClose={() => setConfirmUser(null)}
          onConfirm={() => {
            const id = confirmUser.id;
            setConfirmUser(null);
            void run(() => api.removeMember(trip.id, id), t('toastRemoved'));
          }}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </Modal>
  );
}
