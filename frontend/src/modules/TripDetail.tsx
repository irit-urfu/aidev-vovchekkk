import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Avatars, Badge, Button, ErrorDialog, Spinner, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconArrowLeft, IconPlus } from '../shared/icons';
import { dayNumber, formatDayShort, formatRange } from '../shared/format';
import type { DayResponse, MemberItem, TripCard } from '../shared/types';
import { SchedulePanel } from './SchedulePanel';
import { MapPanel } from './MapPanel';
import { PlacesPanel } from './PlacesPanel';
import { MembersPanel } from './MembersPanel';

type Tab = 'schedule' | 'map' | 'catalog';

export function TripDetail(props: { tripId: string; onBack: () => void }): ReactElement {
  const { tripId, onBack } = props;
  const [trip, setTrip] = useState<TripCard | null>(null);
  const [day, setDay] = useState<DayResponse | null>(null);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('schedule');
  const [members, setMembers] = useState<MemberItem[]>([]);
  const [membersOpen, setMembersOpen] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const loadTrip = useCallback(async (): Promise<void> => {
    try {
      const card = await api.getTrip(tripId);
      setTrip(card);
      setSelectedDay((prev) => prev ?? card.days[0] ?? null);
    } catch (caught) {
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
    try {
      const data = await api.getDay(tripId, selectedDay);
      setDay(data);
    } catch (caught) {
      setError(toUiError(caught));
    }
  }, [tripId, selectedDay]);

  useEffect(() => {
    void loadDay();
  }, [loadDay]);

  if (trip === null) {
    return (
      <div className="center">
        <Spinner />
      </div>
    );
  }

  const owner = members.find((member) => member.role === 'owner');

  return (
    <div className="stack stack--lg">
      <header className="topbar topbar--trip trip-head">
        <div className="row" style={{ gap: 16 }}>
          <button type="button" className="navlink" onClick={onBack}>
            <IconArrowLeft size={18} />
            {t('back')}
          </button>
          <span style={{ fontFamily: 'var(--font-head)', fontSize: 18, fontWeight: 600 }}>{trip.title}</span>
          <span className="muted" style={{ fontSize: 13 }}>
            {trip.cityName} · {formatRange(trip.startDate, trip.endDate)}
          </span>
        </div>

        <div className="row" style={{ gap: 8 }}>
          <Avatars names={members.map((m) => m.login).slice(0, 3)} ownerName={owner?.login} />
          <Button variant="outline" onClick={() => setMembersOpen(true)}>
            <IconPlus size={16} />
            {t('invite')}
          </Button>
        </div>
      </header>

      <div className="section-head">
        <div className="seg" role="tablist">
          {(['schedule', 'map', 'catalog'] as Tab[]).map((item) => (
            <button
              key={item}
              type="button"
              role="tab"
              aria-selected={tab === item}
              className={tab === item ? 'seg__item seg__item--active' : 'seg__item'}
              onClick={() => setTab(item)}
            >
              {t(item)}
            </button>
          ))}
        </div>
        {day !== null && tab !== 'catalog' ? (
          <span className="muted" style={{ fontSize: 14 }}>
            {t('day')} {dayNumber(trip.days, day.dayDate)} · {formatDayShort(day.dayDate)} · {day.activities.length}{' '}
            {t('places')}
          </span>
        ) : null}
      </div>

      {tab !== 'catalog' && selectedDay !== null ? (
        <div className="daystrip">
          {trip.days.map((date) => {
            const active = selectedDay === date;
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
          <span className="grow" />
          {day !== null ? <span className="muted" style={{ fontSize: 12 }}>{t('versionSaved', { n: day.dayVersion })}</span> : null}
        </div>
      ) : null}

      {tab === 'schedule' && day !== null ? (
        <SchedulePanel trip={trip} day={day} onChanged={loadDay} onOpenCatalog={() => setTab('catalog')} />
      ) : null}
      {tab === 'map' && day !== null ? (
        <MapPanel trip={trip} day={day} onChanged={loadDay} onOpenSchedule={() => setTab('schedule')} />
      ) : null}
      {tab === 'catalog' ? (
        <PlacesPanel tripId={tripId} trip={trip} day={day} onChanged={loadDay} />
      ) : null}

      {membersOpen ? (
        <MembersPanel
          trip={trip}
          onClose={() => setMembersOpen(false)}
          onChanged={async () => {
            await loadMembers();
            await loadTrip();
          }}
        />
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
