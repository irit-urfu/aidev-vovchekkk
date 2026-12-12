import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, Spinner, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { DayResponse, TripCard } from '../shared/types';
import { SchedulePanel } from './SchedulePanel';
import { MapPanel } from './MapPanel';
import { PlacesPanel } from './PlacesPanel';
import { MembersPanel } from './MembersPanel';

type Tab = 'schedule' | 'map' | 'places' | 'members';

export function TripDetail(props: { tripId: string; onBack: () => void }): ReactElement {
  const { tripId, onBack } = props;
  const [trip, setTrip] = useState<TripCard | null>(null);
  const [day, setDay] = useState<DayResponse | null>(null);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('schedule');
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

  const tabs: Tab[] = ['schedule', 'map', 'places', 'members'];

  return (
    <div className="grid">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <div>
          <Button variant="ghost" onClick={onBack}>
            {t('back')}
          </Button>
          <h1>{trip.title}</h1>
          <p className="muted">
            {trip.cityName} · {trip.startDate} — {trip.endDate}
          </p>
        </div>
        <span className="badge">{trip.role === 'owner' ? t('owner') : t('editor')}</span>
      </div>

      <div className="tabs">
        {tabs.map((item) => (
          <button
            key={item}
            className={tab === item ? 'nav-item active' : 'nav-item'}
            onClick={() => setTab(item)}
          >
            {t(item)}
          </button>
        ))}
      </div>

      {tab !== 'members' ? (
        <div className="day-tabs">
          {trip.days.map((date) => (
            <button
              key={date}
              className={selectedDay === date ? 'nav-item active' : 'nav-item'}
              onClick={() => setSelectedDay(date)}
            >
              {date}
            </button>
          ))}
        </div>
      ) : null}

      {tab === 'schedule' && day !== null ? (
        <SchedulePanel tripId={tripId} day={day} onChanged={loadDay} />
      ) : null}
      {tab === 'map' && day !== null ? (
        <MapPanel trip={trip} day={day} onChanged={loadDay} />
      ) : null}
      {tab === 'places' ? <PlacesPanel tripId={tripId} onChanged={loadDay} /> : null}
      {tab === 'members' ? <MembersPanel trip={trip} /> : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
