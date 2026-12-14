import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent, ReactElement } from 'react';
import { ApiError, api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  Avatars,
  Avatar,
  Badge,
  Button,
  ErrorDialog,
  IconButton,
  Spinner,
  StateCard,
  TextField,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconArrowLeft, IconCalendar, IconLock, IconMapPin, IconPencil, IconPlus, IconSearch, LogoMark } from '../shared/icons';
import { dayNumber, formatDayShort, formatRange } from '../shared/format';
import type { DayResponse, MemberItem, TripCard } from '../shared/types';
import { SchedulePanel } from './SchedulePanel';
import { MapPanel } from './MapPanel';
import type { MapViewport } from './MapPanel';
import { PlacesPanel } from './PlacesPanel';
import { MembersPanel } from './MembersPanel';

type DesktopTab = 'schedule' | 'map';
type MobileTab = 'schedule' | 'map' | 'catalog';

function useIsMobile(): boolean {
  const [mobile, setMobile] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.matchMedia('(max-width: 720px)').matches : false,
  );

  useEffect(() => {
    const mq = window.matchMedia('(max-width: 720px)');
    const onChange = (): void => setMobile(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  return mobile;
}

function formatLocationRange(trip: TripCard): string {
  return `${trip.cityName} · ${formatRange(trip.startDate, trip.endDate)}`;
}

export function TripDetail(props: { tripId: string; currentUserLogin: string; onBack: () => void }): ReactElement {
  const { tripId, currentUserLogin, onBack } = props;
  const isMobile = useIsMobile();

  const [trip, setTrip] = useState<TripCard | null>(null);
  const [accessDenied, setAccessDenied] = useState(false);
  const [day, setDay] = useState<DayResponse | null>(null);
  const [dayLoading, setDayLoading] = useState(true);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [selectedActivityId, setSelectedActivityId] = useState<string | null>(null);

  const [desktopTab, setDesktopTab] = useState<DesktopTab>('schedule');
  const [mobileTab, setMobileTab] = useState<MobileTab>('schedule');
  const [catalogOpen, setCatalogOpen] = useState(false);

  const [members, setMembers] = useState<MemberItem[]>([]);
  const [membersOpen, setMembersOpen] = useState(false);
  const mapViewRef = useRef<MapViewport | null>(null);
  const [poiZoomOk, setPoiZoomOk] = useState(true);

  const handleViewportChange = useCallback((viewport: MapViewport): void => {
    mapViewRef.current = viewport;
    const ok = viewport.zoom >= 13;
    setPoiZoomOk((prev) => (prev === ok ? prev : ok));
  }, []);

  const getMapBbox = useCallback((): string | null => mapViewRef.current?.bbox ?? null, []);

  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [renameBusy, setRenameBusy] = useState(false);

  const [error, setError] = useState<UiError | null>(null);

  const loadTrip = useCallback(async (): Promise<void> => {
    try {
      const card = await api.getTrip(tripId);
      setTrip(card);
      setAccessDenied(false);
      setSelectedDay((prev) => (prev !== null && card.days.includes(prev) ? prev : card.days[0] ?? null));
    } catch (caught) {
      if (caught instanceof ApiError && (caught.status === 403 || caught.status === 404)) {
        setAccessDenied(true);
        return;
      }
      setError(toUiError(caught));
    }
  }, [tripId]);

  useEffect(() => {
    void loadTrip();
  }, [loadTrip]);

  const loadMembers = useCallback(async (): Promise<void> => {
    try {
      const result = await api.members(tripId);
      setMembers(result.members);
    } catch {
      setMembers([]);
    }
  }, [tripId]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const loadDay = useCallback(async (): Promise<void> => {
    if (selectedDay === null) {
      return;
    }
    setDayLoading(true);
    try {
      const data = await api.getDay(tripId, selectedDay);
      setDay(data);
    } catch (caught) {
      if (caught instanceof ApiError && (caught.status === 403 || caught.status === 404)) {
        setAccessDenied(true);
        return;
      }
      setError(toUiError(caught));
    } finally {
      setDayLoading(false);
    }
  }, [tripId, selectedDay]);

  useEffect(() => {
    setSelectedActivityId(null);
    void loadDay();
  }, [loadDay]);

  async function submitRename(event: FormEvent): Promise<void> {
    event.preventDefault();
    if (trip === null) {
      return;
    }
    const clean = titleDraft.trim();
    if (!clean) {
      return;
    }
    setRenameBusy(true);
    try {
      const updated = await api.renameTrip(trip.id, clean, trip.version);
      setTrip(updated);
      setRenaming(false);
      notify('success', t('toastSaved'));
    } catch (caught) {
      if (caught instanceof ApiError && caught.code === 'TRIP_VERSION_CONFLICT') {
        await loadTrip();
        setRenaming(false);
      } else {
        setError(toUiError(caught));
      }
    } finally {
      setRenameBusy(false);
    }
  }

  function handleSelectActivity(activityId: string | null): void {
    setSelectedActivityId(activityId);
  }

  function handleOpenCatalog(): void {
    if (isMobile) {
      setMobileTab('catalog');
    } else {
      setCatalogOpen(true);
    }
  }

  if (accessDenied) {
    return (
      <div className="app">
        <header className="topbar">
          <div className="logo">
            <LogoMark size={26} />
            <span className="logo__word">tripflow</span>
          </div>
          <span className="muted desktop-only" style={{ fontSize: 13 }}>
            {t('help')}
          </span>
        </header>
        <main className="content" style={{ display: 'flex', flex: 1 }}>
          <StateCard
            tone="clay"
            maxWidth={600}
            icon={<IconLock size={34} />}
            title={t('tripForbiddenTitle')}
            body={t('tripForbiddenBody')}
            action={
              <Button onClick={onBack}>
                <IconArrowLeft size={16} />
                <span>{t('toTripsList')}</span>
              </Button>
            }
          />
        </main>
      </div>
    );
  }

  if (trip === null) {
    return (
      <div className="app">
        <header className="topbar topbar--trip">
          <button type="button" className="link" style={{ color: 'var(--secondary)', fontWeight: 500 }} onClick={onBack}>
            <IconArrowLeft size={18} />
            <span>{t('back')}</span>
          </button>
        </header>
        <main className="content">
          <div className="center">
            <Spinner />
          </div>
        </main>
      </div>
    );
  }

  const owner = members.find((member) => member.role === 'owner');
  const activeDate = day?.dayDate ?? selectedDay ?? trip.days[0] ?? trip.startDate;
  const currentDayNum = dayNumber(trip.days, activeDate);
  const shortDate = formatDayShort(activeDate);

  if (isMobile) {
    return (
      <div className="stack" style={{ gap: 0, flex: 1 }}>
        <header className="topbar--trip-mobile">
          <IconButton ariaLabel={t('back')} onClick={onBack}>
            <IconArrowLeft size={20} />
          </IconButton>

          <div className="mobile-trip-meta">
            <span
              style={{
                fontSize: 15,
                lineHeight: '22px',
                fontWeight: 600,
                color: 'var(--ink)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                maxWidth: 210,
              }}
            >
              {trip.title}
            </span>
            <span className="muted" style={{ fontSize: 11, lineHeight: '16px' }}>
              {mobileTab === 'map'
                ? `${t('day')} ${currentDayNum} · ${shortDate}`
                : `${trip.cityName} · ${formatRange(trip.startDate, trip.endDate)}`}
            </span>
          </div>

          <button
            type="button"
            aria-label={t('membersShort')}
            onClick={() => setMembersOpen(true)}
            style={{ border: 'none', background: 'none', padding: 0, cursor: 'pointer' }}
          >
            <Avatar name={currentUserLogin} owner={trip.role === 'owner'} />
          </button>
        </header>

        {mobileTab === 'schedule' ? (
          <>
            <div className="trip-subbar">
              <div className="daystrip" role="tablist" aria-label={t('day')}>
                {trip.days.map((date) => {
                  const active = activeDate === date;
                  return (
                    <button
                      key={date}
                      type="button"
                      className={active ? 'daychip daychip--active' : 'daychip'}
                      onClick={() => setSelectedDay(date)}
                    >
                      <span className="daychip__d">{formatDayShort(date)}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <SchedulePanel
              trip={trip}
              day={day}
              loading={dayLoading}
              selectedActivityId={selectedActivityId}
              onSelectActivity={handleSelectActivity}
              onChanged={async () => {
                await loadDay();
                await loadTrip();
              }}
              onOpenCatalog={handleOpenCatalog}
              selectedDate={activeDate}
            />
          </>
        ) : null}

        {mobileTab === 'map' ? (
          <MapPanel
            trip={trip}
            day={day}
            selectedActivityId={selectedActivityId}
            onSelectActivity={handleSelectActivity}
            onChanged={loadDay}
            embedded={false}
            onOpenSchedule={() => setMobileTab('schedule')}
            onViewportChange={handleViewportChange}
          />
        ) : null}

        {mobileTab === 'catalog' ? (
          <div className="trip-mobile-catalog">
            <PlacesPanel
              tripId={trip.id}
              trip={trip}
              day={day}
              poiZoomOk={poiZoomOk}
              getMapBbox={getMapBbox}
              asDrawer={false}
              onClose={() => setMobileTab('schedule')}
              onChanged={async () => {
                await loadDay();
                await loadTrip();
              }}
            />
          </div>
        ) : null}

        <nav className="mobile-bottom-nav" aria-label={t('appName')}>
          <button
            type="button"
            className={mobileTab === 'schedule' ? 'mobile-bottom-nav__item mobile-bottom-nav__item--active' : 'mobile-bottom-nav__item'}
            onClick={() => setMobileTab('schedule')}
          >
            <IconCalendar size={20} />
            <span>{t('schedule')}</span>
          </button>
          <button
            type="button"
            className={mobileTab === 'map' ? 'mobile-bottom-nav__item mobile-bottom-nav__item--active' : 'mobile-bottom-nav__item'}
            onClick={() => setMobileTab('map')}
          >
            <IconMapPin size={20} />
            <span>{t('map')}</span>
          </button>
          <button
            type="button"
            className={mobileTab === 'catalog' ? 'mobile-bottom-nav__item mobile-bottom-nav__item--active' : 'mobile-bottom-nav__item'}
            onClick={() => setMobileTab('catalog')}
          >
            <IconSearch size={20} />
            <span>{t('catalog')}</span>
          </button>
        </nav>

        {membersOpen ? (
          <MembersPanel
            trip={trip}
            onClose={() => setMembersOpen(false)}
            onChanged={async () => {
              await loadMembers();
              await loadTrip();
            }}
            onLeft={onBack}
          />
        ) : null}

        <ErrorDialog error={error} onClose={() => setError(null)} />
      </div>
    );
  }

  return (
    <div className="stack" style={{ gap: 0, flex: 1 }}>
      <header className="topbar topbar--trip">
        <div className="row" style={{ gap: 16, minWidth: 0 }}>
          <button
            type="button"
            className="link"
            style={{ color: 'var(--secondary)', fontWeight: 500 }}
            onClick={onBack}
          >
            <IconArrowLeft size={18} />
            <span>{t('back')}</span>
          </button>

          {renaming ? (
            <form className="row" style={{ gap: 8 }} onSubmit={submitRename}>
              <TextField
                value={titleDraft}
                onChange={setTitleDraft}
                placeholder={t('tripTitlePlaceholder')}
                disabled={renameBusy}
              />
              <Button size="sm" type="submit" disabled={renameBusy || !titleDraft.trim()}>
                {t('toastSaved')}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setRenaming(false)}>
                {t('cancel')}
              </Button>
            </form>
          ) : (
            <div className="row" style={{ gap: 8, minWidth: 0 }}>
              {trip.role === 'owner' ? (
                <button
                  type="button"
                  className="trip-title-btn"
                  title={t('renameTrip')}
                  onClick={() => {
                    setTitleDraft(trip.title);
                    setRenaming(true);
                  }}
                >
                  <span>{trip.title}</span>
                  <IconPencil size={14} />
                </button>
              ) : (
                <span style={{ fontSize: 18, lineHeight: '26px', fontWeight: 600, color: 'var(--ink)' }}>
                  {trip.title}
                </span>
              )}
              <span className="muted" style={{ fontSize: 13, lineHeight: '19px', whiteSpace: 'nowrap' }}>
                {formatLocationRange(trip)}
              </span>
            </div>
          )}
        </div>

        <div className="row" style={{ gap: 8 }}>
          <Avatars names={members.map((m) => m.login).slice(0, 3)} ownerName={owner?.login} />
          <Button variant="outline" onClick={() => setMembersOpen(true)}>
            <IconPlus size={16} />
            <span>{t('invite')}</span>
          </Button>
        </div>
      </header>

      {desktopTab === 'map' ? (
        <div className="trip-subbar trip-subbar--tabs">
          <div className="seg" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={false}
              className="seg__item"
              onClick={() => setDesktopTab('schedule')}
            >
              {t('schedule')}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected
              className="seg__item seg__item--active"
              onClick={() => setDesktopTab('map')}
            >
              {t('map')}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={catalogOpen}
              className={catalogOpen ? 'seg__item seg__item--active' : 'seg__item'}
              onClick={() => setCatalogOpen(true)}
            >
              {t('catalog')}
            </button>
          </div>
          <span style={{ fontSize: 14, color: 'var(--ink)' }}>
            {t('day')} {currentDayNum} · {shortDate} · {day?.activities.length ?? 0} {t('places')}
          </span>
        </div>
      ) : (
        <div className="trip-subbar">
          <div className="daystrip" role="tablist" aria-label={t('day')}>
            {trip.days.map((date) => {
              const active = activeDate === date;
              return (
                <button
                  key={date}
                  type="button"
                  className={active ? 'daychip daychip--active' : 'daychip'}
                  onClick={() => setSelectedDay(date)}
                >
                  <span className="daychip__n">
                    {t('day')} {dayNumber(trip.days, date)}
                  </span>
                  <span className="daychip__d">{formatDayShort(date)}</span>
                  {active && day !== null ? <Badge tone="pine">{day.activities.length}</Badge> : null}
                </button>
              );
            })}
          </div>

          <div className="row" style={{ gap: 12, flexShrink: 0 }}>
            {day !== null ? (
              <span className="muted" style={{ fontSize: 12, lineHeight: '17px' }}>
                {t('versionSaved', { n: day.dayVersion })}
              </span>
            ) : null}
            <Button size="sm" variant="outline" onClick={() => setDesktopTab('map')}>
              <IconMapPin size={14} />
              <span>{t('map')}</span>
            </Button>
            <Button size="sm" variant="outline" onClick={() => setCatalogOpen(true)}>
              <IconSearch size={14} />
              <span>{t('catalog')}</span>
            </Button>
          </div>
        </div>
      )}

      {desktopTab === 'schedule' ? (
        <div className="schedule">
          <SchedulePanel
            trip={trip}
            day={day}
            loading={dayLoading}
            selectedActivityId={selectedActivityId}
            onSelectActivity={handleSelectActivity}
            onChanged={async () => {
              await loadDay();
              await loadTrip();
            }}
            onOpenCatalog={handleOpenCatalog}
            selectedDate={activeDate}
          />
          <MapPanel
            trip={trip}
            day={day}
            selectedActivityId={selectedActivityId}
            onSelectActivity={handleSelectActivity}
            onChanged={loadDay}
            embedded
            onOpenSchedule={() => setDesktopTab('schedule')}
            onViewportChange={handleViewportChange}
          />
        </div>
      ) : (
        <MapPanel
          trip={trip}
          day={day}
          selectedActivityId={selectedActivityId}
          onSelectActivity={handleSelectActivity}
          onChanged={loadDay}
          embedded={false}
          onOpenSchedule={() => setDesktopTab('schedule')}
          onViewportChange={handleViewportChange}
        />
      )}

      {catalogOpen ? (
        <PlacesPanel
          tripId={trip.id}
          trip={trip}
          day={day}
          poiZoomOk={poiZoomOk}
          getMapBbox={getMapBbox}
          asDrawer
          onClose={() => setCatalogOpen(false)}
          onChanged={async () => {
            await loadDay();
            await loadTrip();
          }}
        />
      ) : null}

      {membersOpen ? (
        <MembersPanel
          trip={trip}
          onClose={() => setMembersOpen(false)}
          onChanged={async () => {
            await loadMembers();
            await loadTrip();
          }}
          onLeft={onBack}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
