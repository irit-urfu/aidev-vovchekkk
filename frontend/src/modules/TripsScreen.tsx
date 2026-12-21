import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  AlertBanner,
  Avatars,
  Badge,
  Button,
  ConfirmDialog,
  ErrorDialog,
  IconButton,
  Modal,
  StateCard,
  TextField,
  TripCardSkeleton,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import {
  IconAlertCircle,
  IconCalendar,
  IconChevronRight,
  IconMail,
  IconMapPin,
  IconMenu,
  IconPencil,
  IconPlus,
  IconRefresh,
  IconSearch,
  IconTrash,
  IconUsers,
} from '../shared/icons';
import { dayCount, daysLabel, formatRange, plural } from '../shared/format';
import type { CreateTripPayload, GeoCity, IncomingInviteItem, TripCard, TripListItem } from '../shared/types';
import { MembersPanel } from './MembersPanel';

export function TripsScreen(props: {
  invites: IncomingInviteItem[] | null;
  onOpenInvites: () => void;
  onOpenTrip: (tripId: string) => void;
}): ReactElement {
  const { invites, onOpenInvites, onOpenTrip } = props;
  const [trips, setTrips] = useState<TripListItem[] | null>(null);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState('');
  const [total, setTotal] = useState(0);
  const [loadError, setLoadError] = useState<UiError | null>(null);
  const [creating, setCreating] = useState(false);
  const [membersTrip, setMembersTrip] = useState<TripCard | null>(null);
  const latestRequest = useRef(0);

  const load = useCallback(async (targetPage = page, targetQuery = query.trim()): Promise<void> => {
    const requestId = ++latestRequest.current;
    setLoadError(null);
    try {
      const result = await api.listTrips(targetPage, targetQuery);
      if (requestId !== latestRequest.current) {
        return;
      }
      if (result.items.length === 0 && targetPage > 1 && result.total > 0) {
        setPage(targetPage - 1);
        return;
      }
      setTrips(result.items);
      setTotal(result.total);
    } catch (caught) {
      if (requestId !== latestRequest.current) {
        return;
      }
      setLoadError(toUiError(caught));
      setTrips([]);
    }
  }, [page, query]);

  useEffect(() => {
    latestRequest.current += 1;
    setTrips(null);
    const handle = window.setTimeout(() => void load(page, query.trim()), 300);
    return () => window.clearTimeout(handle);
  }, [load, page, query]);

  const invite = invites !== null && invites.length > 0 ? invites[0] : null;
  const inviteCount = invites?.length ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / 20));

  return (
    <div className="stack stack--lg">
      <div className="section-head">
        <div className="stack stack--sm">
          <h1 className="h1">{t('trips')}</h1>
          <p className="secondary" style={{ margin: 0 }}>
            {trips === null
              ? t('tripsLoadingSub')
              : loadError !== null
                ? t('tripsSub')
                : `${t('tripsSub')} · ${total}`}
          </p>
        </div>

        <span className="desktop-only">
          <Button onClick={() => setCreating(true)}>
            <IconPlus size={16} />
            <span>{t('newTripCta')}</span>
          </Button>
        </span>

        <span className="mobile-only">
          <IconButton
            size="md"
            variant="primary"
            ariaLabel={t('newTripCta')}
            onClick={() => setCreating(true)}
          >
            <IconPlus size={20} />
          </IconButton>
        </span>
      </div>

      <div className="trip-search">
        <TextField
          label={t('tripSearchLabel')}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          placeholder={t('tripSearchPlaceholder')}
          icon={<IconSearch size={16} />}
        />
      </div>

      {invite !== null && loadError === null ? (
        <div className="banner">
          <span className="banner__icon">
            <IconMail size={20} />
          </span>
          <div className="grow">
            <div style={{ fontWeight: 600 }}>
              {inviteCount === 1
                ? t('invitesBanner', { n: inviteCount })
                : t('invitesBannerMany', { n: inviteCount })}
            </div>
            <div className="secondary" style={{ fontSize: 12, lineHeight: '17px' }}>
              {t('invitesBannerFrom', { owner: invite.ownerLogin, title: invite.tripTitle })}
            </div>
          </div>
          <Button variant="outline" onClick={onOpenInvites}>
            <span>{t('open')}</span>
          </Button>
        </div>
      ) : null}

      {trips === null ? (
        <div className="grid-cards">
          {Array.from({ length: 6 }, (_, index) => (
            <TripCardSkeleton key={index} />
          ))}
        </div>
      ) : loadError !== null ? (
        <StateCard
          tone="clay"
          icon={<IconAlertCircle size={32} />}
          title={t('tripsErrorTitle')}
          body={t('tripsErrorBody')}
          action={
            <Button
              onClick={() => {
                setTrips(null);
                void load();
              }}
            >
              <IconRefresh size={16} />
              <span>{t('retry')}</span>
            </Button>
          }
        />
      ) : trips.length === 0 ? (
        query.trim() !== '' ? (
          <StateCard
            tone="pine"
            icon={<IconSearch size={32} />}
            title={t('emptyTripSearchTitle')}
            body={t('emptyTripSearchBody')}
            action={
              <Button
                onClick={() => {
                  setQuery('');
                  setPage(1);
                }}
              >
                <span>{t('clearTripSearch')}</span>
              </Button>
            }
          />
        ) : (
          <StateCard
            tone="pine"
            icon={<IconMapPin size={32} />}
            title={t('emptyTripsTitle')}
            body={t('emptyTripsBody')}
            action={
              <Button onClick={() => setCreating(true)}>
                <IconPlus size={16} />
                <span>{t('createFirstTrip')}</span>
              </Button>
            }
          />
        )
      ) : (
        <>
          <div className="grid-cards">
            {trips.map((trip) => (
              <TripCardView
                key={trip.id}
                trip={trip}
                onOpen={() => onOpenTrip(trip.id)}
                onOpenMembers={(card) => setMembersTrip(card)}
                onChanged={() => load(page)}
              />
            ))}
          </div>
          {totalPages > 1 ? (
            <div className="pagination">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
              >
                {t('prevPage')}
              </Button>
              <span className="secondary" style={{ fontSize: 13 }}>
                {t('pageOf', { page, pages: totalPages })}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
              >
                {t('nextPage')}
              </Button>
            </div>
          ) : null}
        </>
      )}

      {creating ? (
        <CreateTripDialog
          onClose={() => setCreating(false)}
          onCreated={(tripId) => {
            setCreating(false);
            notify('success', t('toastTripCreated'));
            onOpenTrip(tripId);
          }}
        />
      ) : null}

      {membersTrip !== null ? (
        <MembersPanel
          trip={membersTrip}
          onClose={() => setMembersTrip(null)}
          onChanged={load}
        />
      ) : null}
    </div>
  );
}

function TripCardView(props: {
  trip: TripListItem;
  onOpen: () => void;
  onOpenMembers: (trip: TripCard) => void;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { trip, onOpen, onOpenMembers, onChanged } = props;
  const [memberNames, setMemberNames] = useState<string[] | null>(() =>
    trip.memberLogins !== undefined && trip.memberLogins.length > 0 ? trip.memberLogins : null,
  );
  const [ownerName, setOwnerName] = useState<string | undefined>(() =>
    trip.ownerLogin ?? undefined,
  );
  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<UiError | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (trip.memberLogins !== undefined && trip.memberLogins.length > 0) {
      setMemberNames(trip.memberLogins);
      setOwnerName(trip.ownerLogin ?? undefined);
      return;
    }
    api
      .members(trip.id)
      .then((result) => {
        setMemberNames(result.members.map((member) => member.login));
        const owner = result.members.find((member) => member.role === 'owner');
        setOwnerName(owner?.login);
      })
      .catch(() => setMemberNames([]));
  }, [trip.id, trip.memberLogins, trip.ownerLogin]);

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

  const openMembers = async (): Promise<void> => {
    setMenuOpen(false);
    try {
      const card = await api.getTrip(trip.id);
      onOpenMembers(card);
    } catch (caught) {
      setError(toUiError(caught));
    }
  };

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
          <span className="skeleton skeleton--pulse" style={{ width: 96, height: 32, borderRadius: 16 }} />
        ) : (
          <>
            <Avatars names={memberNames.slice(0, 3)} ownerName={ownerName} />
            <span>
              {count} {plural(count, [t('memberOne'), t('memberFew'), t('memberMany')])}
            </span>
          </>
        )}
      </div>

      <div className="trip-card__divider" />

      <div className="trip-card__foot">
        <button type="button" className="link" onClick={onOpen}>
          <span>{t('openTrip')}</span>
          <IconChevronRight size={16} />
        </button>

        <div className="menu-wrap" ref={menuRef}>
          <IconButton ariaLabel={t('tripMenuLabel')} onClick={() => setMenuOpen((prev) => !prev)}>
            <IconMenu size={18} />
          </IconButton>
          {menuOpen ? (
            <div className="menu" role="menu">
              <button type="button" className="menu__item" onClick={onOpen} role="menuitem">
                <IconMapPin size={16} />
                <span>{t('openTrip')}</span>
              </button>
              <button
                type="button"
                className="menu__item"
                role="menuitem"
                onClick={() => void openMembers()}
              >
                <IconUsers size={16} />
                <span>{t('membersShort')}</span>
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
                    <IconPencil size={16} />
                    <span>{t('renameTrip')}</span>
                  </button>
                  <div className="menu__divider" role="separator" />
                  <button
                    type="button"
                    className="menu__item menu__item--danger"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      setDeleting(true);
                    }}
                  >
                    <IconTrash size={16} />
                    <span>{t('deleteTripMenu')}</span>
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
  const [titleError, setTitleError] = useState<string | undefined>(undefined);
  const [conflict, setConflict] = useState(false);
  const [pending, setPending] = useState(false);

  const submit = async (): Promise<void> => {
    const trimmed = title.trim();
    if (trimmed === '') {
      setTitleError(t('tripTitleRequired'));
      return;
    }
    setPending(true);
    setConflict(false);
    try {
      await api.renameTrip(trip.id, trimmed, trip.version);
      await onRenamed();
    } catch (caught) {
      const ui = toUiError(caught);
      if (ui.status === 409 || ui.code === 'TRIP_VERSION_CONFLICT') {
        setConflict(true);
      } else {
        onError(ui);
      }
      setPending(false);
    }
  };

  return (
    <Modal
      title={t('renameTripTitle')}
      onClose={onClose}
      footer={
        <div className="modal__actions modal__actions--end" style={{ width: '100%' }}>
          <Button variant="ghost" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button loading={pending} onClick={() => void submit()}>
            {t('save')}
          </Button>
        </div>
      }
    >
      {conflict ? <AlertBanner tone="warning">{t('tripVersionConflict')}</AlertBanner> : null}
      <TextField
        label={t('tripTitle')}
        value={title}
        onChange={(value) => {
          setTitle(value);
          setTitleError(undefined);
        }}
        error={titleError}
        required
      />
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
  const [searchingCity, setSearchingCity] = useState(false);
  const [city, setCity] = useState<GeoCity | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [pending, setPending] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [limitReached, setLimitReached] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const search = useCallback(async (q: string): Promise<void> => {
    if (q.trim().length < 2) {
      setCities([]);
      return;
    }
    setSearchingCity(true);
    try {
      const result = await api.geoCities(q.trim());
      setCities(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setSearchingCity(false);
    }
  }, []);

  useEffect(() => {
    if (city !== null || query.trim().length < 2) {
      setCities([]);
      return;
    }
    const handle = window.setTimeout(() => void search(query), 300);
    return () => window.clearTimeout(handle);
  }, [query, city, search]);

  const rawDays = startDate !== '' && endDate !== '' ? dayCount(startDate, endDate) : 0;
  const endBeforeStart = startDate !== '' && endDate !== '' && endDate < startDate;
  const durationInvalid =
    startDate !== '' && endDate !== '' && !endBeforeStart && (rawDays < 1 || rawDays > 60);

  const submit = async (): Promise<void> => {
    if (pending || limitReached) {
      return;
    }
    const local: Record<string, string> = {};
    if (title.trim().length === 0) {
      local.title = t('tripTitleRequired');
    }
    if (city === null) {
      local.city = t('citySearch');
    }
    if (startDate === '') {
      local.startDate = t('startDateRequired');
    }
    if (endDate === '') {
      local.endDate = t('endDateRequired');
    } else if (endBeforeStart) {
      local.endDate = t('endDateBeforeStart');
    }
    if (Object.keys(local).length > 0 || durationInvalid) {
      setFieldErrors(local);
      return;
    }
    if (city === null) {
      return;
    }
    setFieldErrors({});
    const payload: CreateTripPayload = {
      title: title.trim(),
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
      const ui = toUiError(caught);
      if (ui.code === 'TRIP_LIMIT_EXCEEDED' || ui.status === 409) {
        setLimitReached(true);
      } else if (ui.fields !== undefined && ui.fields.length > 0) {
        const mapped: Record<string, string> = {};
        for (const item of ui.fields) {
          mapped[item.field] = item.message;
        }
        setFieldErrors(mapped);
      } else {
        setError(ui);
      }
    } finally {
      setPending(false);
    }
  };

  const disabled = pending || limitReached;
  const subtitle = pending
    ? t('createTripSavingSub')
    : searchingCity
      ? t('createTripSearchSub')
      : t('createTripSub');

  return (
    <>
      <Modal
        title={t('createTripTitle')}
        subtitle={subtitle}
        onClose={onClose}
        mobileFullscreen
        maxWidth={520}
      >
        <form
          className="stack"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          {limitReached ? <AlertBanner tone="error">{t('tripLimitBanner')}</AlertBanner> : null}

          <TextField
            label={t('tripTitle')}
            value={title}
            onChange={(value) => {
              setTitle(value);
              setFieldErrors((prev) => ({ ...prev, title: undefined as unknown as string }));
            }}
            placeholder={t('tripTitlePlaceholder')}
            disabled={disabled}
            error={fieldErrors.title}
            required
          />

          <TextField
            label={t('city')}
            value={query}
            onChange={(value) => {
              setQuery(value);
              setCity(null);
              setFieldErrors((prev) => ({ ...prev, city: undefined as unknown as string }));
            }}
            placeholder={t('cityPlaceholder')}
            icon={<IconSearch size={16} />}
            action={searchingCity ? <IconRefresh size={16} /> : <IconMapPin size={16} />}
            disabled={disabled}
            error={fieldErrors.city}
          />

          {cities.length > 0 && city === null ? (
            <div className="city-dropdown" role="listbox" aria-label={t('city')}>
              {cities.slice(0, 5).map((item, idx) => (
                <button
                  type="button"
                  role="option"
                  aria-selected={idx === 0}
                  key={`${item.name}-${item.lat}-${item.lon}`}
                  className={idx === 0 ? 'city-dropdown__item city-dropdown__item--active' : 'city-dropdown__item'}
                  onClick={() => {
                    setCity(item);
                    setQuery(item.name);
                    setCities([]);
                    setFieldErrors((prev) => ({ ...prev, city: undefined as unknown as string }));
                  }}
                >
                  <span className="city-dropdown__pin">
                    <IconMapPin size={18} />
                  </span>
                  <span className="listrow__body">
                    <span className="listrow__name">{item.name}</span>
                  </span>
                </button>
              ))}
            </div>
          ) : null}

          <div className="grid-2">
            <TextField
              label={t('startDate')}
              value={startDate}
              onChange={(value) => {
                setStartDate(value);
                setFieldErrors((prev) => ({ ...prev, startDate: undefined as unknown as string }));
              }}
              type="date"
              disabled={disabled}
              error={fieldErrors.startDate}
              required
            />
            <TextField
              label={t('endDate')}
              value={endDate}
              onChange={(value) => {
                setEndDate(value);
                setFieldErrors((prev) => ({ ...prev, endDate: undefined as unknown as string }));
              }}
              type="date"
              disabled={disabled}
              error={fieldErrors.endDate ?? (endBeforeStart ? t('endDateBeforeStart') : undefined)}
              required
            />
          </div>

          {durationInvalid ? (
            <AlertBanner tone="warning">{t('tripDurationHint')}</AlertBanner>
          ) : !pending && !limitReached ? (
            <div className="row" style={{ gap: 8 }}>
              {rawDays > 0 && !endBeforeStart ? <Badge tone="pine">{daysLabel(rawDays)}</Badge> : null}
              <span className="field__hint">{t('tripDurationHint')}</span>
            </div>
          ) : null}

          <div className="modal__actions modal__actions--confirm-stack" style={{ marginTop: 4 }}>
            <Button variant="ghost" onClick={onClose}>
              {t('cancel')}
            </Button>
            <Button type="submit" loading={pending} disabled={limitReached}>
              <span>{pending ? t('creating') : t('create')}</span>
            </Button>
          </div>
        </form>
      </Modal>
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </>
  );
}
