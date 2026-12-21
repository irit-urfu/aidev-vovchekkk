import { useCallback, useEffect, useState } from 'react';
import type { FormEvent, ReactElement } from 'react';
import { ApiError, api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  AlertBanner,
  Avatar,
  Badge,
  Button,
  ConfirmDialog,
  ErrorDialog,
  Modal,
  Spinner,
  TextField,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconMail, IconPlus, IconUsers } from '../shared/icons';
import type { MemberItem, PendingInviteItem, TripCard } from '../shared/types';

export function MembersPanel(props: {
  trip: TripCard;
  onClose: () => void;
  onChanged: () => Promise<void>;
  onLeft?: () => void;
}): ReactElement {
  const { trip, onClose, onChanged, onLeft } = props;
  const [members, setMembers] = useState<MemberItem[]>([]);
  const [pending, setPending] = useState<PendingInviteItem[]>([]);
  const [role, setRole] = useState<'owner' | 'editor'>(trip.role);
  const [login, setLogin] = useState('');
  const [sending, setSending] = useState(false);
  const [fieldError, setFieldError] = useState<string | undefined>(undefined);
  const [inviteWarning, setInviteWarning] = useState(false);
  const [limitError, setLimitError] = useState(false);
  const [confirmUser, setConfirmUser] = useState<MemberItem | null>(null);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async (): Promise<void> => {
    try {
      const response = await api.members(trip.id);
      setMembers(response.members);
      setPending(response.invites ?? []);
      setRole(trip.role);
    } catch (caught) {
      setError(toUiError(caught));
    }
  }, [trip.id, trip.role]);

  useEffect(() => {
    void load();
  }, [load]);

  const totalCount = members.length + pending.length;
  const limitReached = limitError || totalCount >= 20;

  async function submitInvite(event: FormEvent): Promise<void> {
    event.preventDefault();
    const target = login.trim();
    if (!target || limitReached) {
      return;
    }
    setSending(true);
    setFieldError(undefined);
    setInviteWarning(false);
    try {
      await api.createInvite(trip.id, target);
      setLogin('');
      await load();
      await onChanged();
      notify('success', t('toastInviteSent'));
    } catch (caught) {
      if (caught instanceof ApiError) {
        if (caught.code === 'USER_NOT_FOUND') {
          setFieldError(t('userNotFoundError', { login: target }));
          return;
        }
        if (caught.code === 'ALREADY_MEMBER_OR_PENDING') {
          setInviteWarning(true);
          return;
        }
        if (caught.code === 'MEMBER_LIMIT_EXCEEDED') {
          setLimitError(true);
          return;
        }
      }
      setError(toUiError(caught));
    } finally {
      setSending(false);
    }
  }

  async function runAction(action: () => Promise<unknown>, toast: string, kind: 'success' | 'info' = 'success'): Promise<void> {
    try {
      await action();
      await load();
      await onChanged();
      notify(kind, toast);
    } catch (caught) {
      setError(toUiError(caught));
    }
  }

  async function handleLeave(): Promise<void> {
    try {
      await api.leaveTrip(trip.id);
      notify('info', t('toastLeft'));
      onClose();
      if (onLeft !== undefined) {
        onLeft();
      } else {
        await onChanged();
      }
    } catch (caught) {
      setError(toUiError(caught));
    }
  }

  return (
    <Modal
      title={t('membersTitle')}
      mobileTitle={t('membersShort')}
      mobileFullscreen
      maxWidth={560}
      badge={<Badge tone="sand">{t('membersCountRange', { n: totalCount })}</Badge>}
      onClose={onClose}
    >
      <div className="row row--between mobile-only">
        <span style={{ fontSize: 14, color: 'var(--ink)' }}>{t('tripRoster')}</span>
        <Badge tone="sand">{t('membersCountRange', { n: totalCount })}</Badge>
      </div>

      {limitReached ? <AlertBanner tone="error">{t('memberLimitBanner')}</AlertBanner> : null}

      {role === 'owner' ? (
        <form className="members-invite-row" onSubmit={submitInvite}>
          <div className="grow">
            <TextField
              label={t('inviteByLogin')}
              value={login}
              onChange={(value) => {
                setLogin(value);
                if (fieldError !== undefined) {
                  setFieldError(undefined);
                }
                if (inviteWarning) {
                  setInviteWarning(false);
                }
              }}
              placeholder="alex_99"
              disabled={sending || limitReached}
              error={fieldError}
              warning={inviteWarning}
              icon={<IconUsers size={16} />}
            />
          </div>
          <div className="members-invite-btn">
            <Button type="submit" disabled={sending || limitReached || !login.trim()}>
              {sending ? (
                <>
                  <Spinner />
                  <span>{t('sendingInvite')}</span>
                </>
              ) : (
                <>
                  <IconPlus size={16} />
                  <span>{t('invite')}</span>
                </>
              )}
            </Button>
          </div>
        </form>
      ) : null}

      {sending ? (
        <p style={{ margin: 0, fontSize: 13, lineHeight: '19px', color: 'var(--ink)' }}>
          {t('sendingInviteHint')}
        </p>
      ) : null}

      {inviteWarning ? <AlertBanner tone="warning">{t('alreadyMemberBanner')}</AlertBanner> : null}

      <div className="modal-divider desktop-only" />

      <div className="stack">
        <span style={{ fontSize: 14, lineHeight: '20px', color: 'var(--ink)' }}>
          {limitReached ? t('membersAndInvitesSection') : t('membersSection')}
        </span>

        {members.map((member, index) => {
          const isOwnerMember = member.role === 'owner';
          return (
            <div key={member.userId} className="stack" style={{ gap: 12 }}>
              <div className="listrow listrow--flat">
                <Avatar name={member.login} />
                <div className="listrow__body">
                  <span className="listrow__name">{member.login}</span>
                  <span className="listrow__sub">
                    {isOwnerMember ? t('tripOwnerRole') : t('editor')}
                  </span>
                </div>
                {isOwnerMember ? (
                  <Badge tone="pine">{t('owner')}</Badge>
                ) : role === 'owner' ? (
                  <Button size="sm" variant="ghost" onClick={() => setConfirmUser(member)}>
                    {t('exclude')}
                  </Button>
                ) : null}
              </div>
              {index === 0 && isOwnerMember && role === 'owner' ? (
                <p style={{ margin: 0, fontSize: 13, lineHeight: '19px', color: 'var(--ink)' }}>
                  {t('ownerNote')}
                </p>
              ) : null}
            </div>
          );
        })}

        {pending.length > 0 ? (
          <div className="stack" style={{ gap: 10 }}>
            <span style={{ fontSize: 14, lineHeight: '20px', color: 'var(--ink)' }}>
              {t('sentInvites')}
            </span>
            {pending.map((invite) => (
              <div key={invite.id} className="listrow">
                <span className="listrow__icon listrow__icon--circle">
                  <IconMail size={16} />
                </span>
                <div className="listrow__body">
                  <span className="listrow__name">{invite.inviteeLogin}</span>
                </div>
                <span className="desktop-only">
                  <Badge tone="amber">{t('pendingAnswer')}</Badge>
                </span>
                <span className="mobile-only">
                  <Badge tone="amber">{t('pendingShort')}</Badge>
                </span>
                {role === 'owner' ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => void runAction(() => api.revokeInvite(invite.id), t('toastRevoked'), 'info')}
                  >
                    {t('revoke')}
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}

        {role === 'editor' ? (
          <div style={{ paddingTop: 4 }}>
            <Button variant="outline" block onClick={() => void handleLeave()}>
              {t('leave')}
            </Button>
          </div>
        ) : null}
      </div>

      {confirmUser !== null ? (
        <ConfirmDialog
          title={t('excludeConfirmTitle')}
          subjectCard={
            <div className="listrow listrow--flat">
              <Avatar name={confirmUser.login} />
              <span style={{ fontSize: 14, lineHeight: '20px', fontWeight: 600, color: 'var(--ink)' }}>
                {confirmUser.login}
              </span>
              <span className="grow" />
              <Badge tone="sand">{t('editor')}</Badge>
            </div>
          }
          message={t('excludeConfirmBody', { login: confirmUser.login })}
          confirmLabel={t('exclude')}
          confirmIcon={<IconUsers size={16} />}
          onClose={() => setConfirmUser(null)}
          onConfirm={() => {
            const id = confirmUser.userId;
            setConfirmUser(null);
            void runAction(() => api.removeMember(trip.id, id), t('toastRemoved'), 'info');
          }}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </Modal>
  );
}
