import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  Avatar,
  Avatars,
  Badge,
  Button,
  ConfirmDialog,
  ErrorDialog,
  IconButton,
  Modal,
  Spinner,
  TextField,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import {
  IconCalendar,
  IconChevronRight,
  IconMail,
  IconMapPin,
  IconMenu,
  IconPlus,
  IconSearch,
  IconX,
} from '../shared/icons';
import { dayCount, daysLabel, formatRange, plural } from '../shared/format';
import type { CreateTripPayload, GeoCity, IncomingInviteItem, TripListItem } from '../shared/types';
import { TripDetail } from './TripDetail';

export function TripsScreen(props: {
  invites: IncomingInviteItem[] | null;
  onOpenInvites: () => void;
  onInvitesChanged: () => Promise<void>;
}): ReactElement {
  const { invites, onOpenInvites } = props;
  const [trips, setTrips] = useState<TripListItem[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async (): Promise<void> => {
    try {
      const result = await api.listTrips(1);
      setTrips(result.items);
    } catch (caught) {
      setError(toUiError(caught));
      setTrips([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (selected !== null) {
    return (
      <TripDetail
        tripId={selected}
        onBack={() => {
          setSelected(null);
          void load();
        }}
      />
    );
  }

  const invite = invites !== null && invites.length > 0 ? invites[0] : null;

  return (
    <div className="stack stack--lg">
      <div className="section-head">
        <div className="stack stack--sm">
          <h1 className="h1">{t('trips')}</h1>
          <p className="secondary">
            {t('tripsSub')}
            {trips !== null ? ` · ${trips.length}` : ''}
          </p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <IconPlus size={16} />
          {t('newTripCta')}
        </Button>
      </div>

      {invite !== null ? (
        <div className="banner">
          <span className="banner__icon">
            <IconMail />
          </span>
          <div className="grow">
            <div style={{ fontWeight: 600 }}>{t('invitesBanner', { n: invites?.length ?? 1 })}</div>
            <div className="secondary" style={{ fontSize: 12, lineHeight: '17px' }}>
              {t('invitesBannerFrom', { owner: invite.ownerLogin, title: invite.tripTitle })}
            </div>
          </div>
          <Button variant="outline" onClick={onOpenInvites}>
            {t('open')}
          </Button>
        </div>
      ) : null}

      {trips === null ? (
        <div className="center">
          <Spinner />
        </div>
      ) : trips.length === 0 ? (
        <p className="muted">{t('emptyTrips')}</p>
      ) : (
        <div className="grid-cards">
          {trips.map((trip) => (
            <TripCardView
              key={trip.id}
              trip={trip}
              onOpen={() => setSelected(trip.id)}
              onChanged={load}
            />
          ))}
        </div>
      )}

      {creating ? (
        <CreateTripDialog
          onClose={() => setCreating(false)}
          onCreated={(tripId) => {
            setCreating(false);
            notify('success', t('toastTripCreated'));
            setSelected(tripId);
          }}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}

function TripCardView(props: {
  trip: TripListItem;
  onOpen: () => void;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { trip, onOpen, onChanged } = props;
  const [memberNames, setMemberNames] = useState<string[] | null>(null);
  const [ownerName, setOwnerName] = useState<string | undefined>(undefined);
  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<UiError | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    api
      .members(trip.id)
      .then((result) => {
        setMemberNames(result.members.map((member) => member.login));
        const owner = result.members.find((member) => member.role === 'owner');
        setOwnerName(owner?.login);
      })
      .catch(() => setMemberNames([]));
  }, [trip.id]);

  useEffect(() => {
    if (!menuOpen) {
      return;
    }
    const onClickOutside = (event: MouseEvent): void => {
      if (menuRef.current !== null && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, [menuOpen]);

  const count = memberNames?.length ?? 0;

  return (
    <article className="trip-card">
      <div className="trip-card__top">
        <span className="trip-card__city">{trip.cityName}</span>
        <Badge tone={trip.role === 'owner' ? 'pine' : 'sand'}>
          {trip.role === 'owner' ? t('owner') : t('editor')}
        </Badge>
      </div>

      <h2 className="trip-card__title">{trip.title}</h2>

      <div className="trip-card__meta">
        <IconCalendar size={16} style={{ color: 'var(--muted)' }} />
        <span>
          {formatRange(trip.startDate, trip.endDate)} · {daysLabel(dayCount(trip.startDate, trip.endDate))}
        </span>
      </div>

      <div className="trip-card__members">
        {memberNames === null ? (
          <span className="skeleton" style={{ width: 96, height: 32, borderRadius: 16 }} />
        ) : (
          <>
            <Avatars names={memberNames.slice(0, 3)} ownerName={ownerName} />
            <span>
              {count} {plural(count, ['участник', 'участника', 'участников'])}
            </span>
          </>
        )}
      </div>

      <div className="trip-card__divider" />

      <div className="trip-card__foot">
        <button type="button" className="link" onClick={onOpen}>
          {t('openTrip')}
          <IconChevronRight size={16} />
        </button>

        <div className="menu-wrap" ref={menuRef}>
          <IconButton ariaLabel="Меню поездки" onClick={() => setMenuOpen((prev) => !prev)}>
            <IconMenu size={18} />
          </IconButton>
          {menuOpen ? (
            <div className="menu" role="menu">
              <button type="button" className="menu__item" onClick={onOpen} role="menuitem">
                {t('openTrip')}
              </button>
              {trip.role === 'owner' ? (
                <>
                  <button
                    type="button"
                    className="menu__item"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      setRenaming(true);
                    }}
                  >
                    Переименовать
                  </button>
                  <button
                    type="button"
                    className="menu__item menu__item--danger"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      setDeleting(true);
                    }}
                  >
                    Удалить поездку
                  </button>
                </>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>

      {renaming ? (
        <RenameDialog
          trip={trip}
          onClose={() => setRenaming(false)}
          onRenamed={async () => {
            setRenaming(false);
            notify('success', t('toastSaved'));
            await onChanged();
          }}
          onError={setError}
        />
      ) : null}

      {deleting ? (
        <ConfirmDialog
          title={t('deleteTripTitle', { title: trip.title })}
          message={t('deleteTripMessage')}
          confirmLabel={t('deleteConfirm')}
          onClose={() => setDeleting(false)}
          onConfirm={() => {
            setDeleting(false);
            api
              .deleteTrip(trip.id)
              .then(async () => {
                notify('success', t('toastTripDeleted'));
                await onChanged();
              })
              .catch((caught) => setError(toUiError(caught)));
          }}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </article>
  );
}

function RenameDialog(props: {
  trip: TripListItem;
  onClose: () => void;
  onRenamed: () => Promise<void>;
  onError: (error: UiError) => void;
}): ReactElement {
  const { trip, onClose, onRenamed, onError } = props;
  const [title, setTitle] = useState(trip.title);
  const [pending, setPending] = useState(false);

  const submit = async (): Promise<void> => {
    setPending(true);
    try {
      await api.renameTrip(trip.id, title, trip.version);
      await onRenamed();
    } catch (caught) {
      onError(toUiError(caught));
      setPending(false);
    }
  };

  return (
    <Modal
      title="Переименовать поездку"
      onClose={onClose}
      footer={
        <div className="modal__actions modal__actions--end">
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button loading={pending} onClick={() => void submit()}>
            Сохранить
          </Button>
        </div>
      }
    >
      <TextField label={t('tripTitle')} value={title} onChange={setTitle} required />
    </Modal>
  );
}

function CreateTripDialog(props: {
  onClose: () => void;
  onCreated: (tripId: string) => void;
}): ReactElement {
  const { onClose, onCreated } = props;
  const [title, setTitle] = useState('');
  const [query, setQuery] = useState('');
  const [cities, setCities] = useState<GeoCity[]>([]);
  const [city, setCity] = useState<GeoCity | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const search = async (): Promise<void> => {
    if (query.trim().length === 0) {
      setCities([]);
      return;
    }
    try {
      const result = await api.geoCities(query);
      setCities(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    }
  };

  useEffect(() => {
    if (query.trim().length < 2) {
      setCities([]);
      return;
    }
    const handle = window.setTimeout(() => void search(), 300);
    return () => window.clearTimeout(handle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  const days = startDate !== '' && endDate !== '' ? dayCount(startDate, endDate) : 0;

  const submit = async (): Promise<void> => {
    if (city === null) {
      setError({ message: t('citySearch') });
      return;
    }
    const payload: CreateTripPayload = {
      title,
      cityName: city.name,
      cityLat: city.lat,
      cityLon: city.lon,
      startDate,
      endDate,
    };
    setPending(true);
    try {
      const trip = await api.createTrip(payload);
      onCreated(trip.id);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <form
        className="modal"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <div className="modal__head">
          <h2 className="h2">{t('createTripTitle')}</h2>
          <IconButton ariaLabel={t('close')} onClick={onClose}>
            <IconX size={18} />
          </IconButton>
        </div>
        <p className="modal__sub">{t('createTripSub')}</p>

        <TextField label={t('tripTitle')} value={title} onChange={setTitle} required />

        <TextField
          label={t('city')}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setCity(null);
          }}
          placeholder={t('cityPlaceholder')}
          icon={<IconSearch size={16} />}
          action={<IconMapPin size={16} />}
        />
        {cities.length > 0 && city === null ? (
          <div className="stack stack--sm">
            {cities.slice(0, 5).map((item) => (
              <button
                type="button"
                key={`${item.name}-${item.lat}-${item.lon}`}
                className="listrow"
                style={{ cursor: 'pointer', textAlign: 'left' }}
                onClick={() => {
                  setCity(item);
                  setQuery(item.name);
                  setCities([]);
                }}
              >
                <span className="listrow__icon">
                  <IconMapPin size={16} />
                </span>
                <span className="listrow__name">{item.name}</span>
              </button>
            ))}
          </div>
        ) : null}

        <div className="grid-2">
          <TextField label={t('startDate')} value={startDate} onChange={setStartDate} type="date" required />
          <TextField label={t('endDate')} value={endDate} onChange={setEndDate} type="date" required />
        </div>

        <div className="row">
          {days > 0 ? <Badge tone="pine">{daysLabel(days)}</Badge> : null}
          <span className="field__hint">{t('tripDurationHint')}</span>
        </div>

        <div className="modal__actions modal__actions--end">
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" loading={pending}>
            {t('create')}
          </Button>
        </div>
      </form>
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
