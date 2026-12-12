import { useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { ActivityItem, DayResponse, PlaceItem } from '../shared/types';

function ActivityRow(props: {
  activity: ActivityItem;
  index: number;
  total: number;
  pending: boolean;
  onMove: (index: number, delta: number) => void;
  onTime: (activityId: string, value: string) => void;
  onRemove: (activityId: string) => void;
}): ReactElement {
  const { activity, index, total, pending, onMove, onTime, onRemove } = props;
  const [time, setTime] = useState(activity.visitTime ?? '');

  useEffect(() => {
    setTime(activity.visitTime ?? '');
  }, [activity.visitTime]);

  return (
    <div className="activity">
      <span className="activity-order">{activity.sortOrder}</span>
      <div className="grow">
        <strong>{activity.placeName}</strong>{' '}
        <span className="badge">{activity.origin === 'poi' ? t('places') : t('customPlace')}</span>
        {activity.isOutsideCity ? <span className="badge">{t('map')}</span> : null}
      </div>
      <input
        aria-label={t('visitTime')}
        value={time}
        placeholder="HH:mm"
        style={{ maxWidth: 96 }}
        onChange={(event) => setTime(event.target.value)}
        onBlur={() => onTime(activity.id, time)}
      />
      <Button
        variant="ghost"
        disabled={index === 0 || pending}
        ariaLabel={t('moveUp')}
        onClick={() => onMove(index, -1)}
      >
        ↑
      </Button>
      <Button
        variant="ghost"
        disabled={index === total - 1 || pending}
        ariaLabel={t('moveDown')}
        onClick={() => onMove(index, 1)}
      >
        ↓
      </Button>
      <Button variant="danger" disabled={pending} onClick={() => onRemove(activity.id)}>
        {t('remove')}
      </Button>
    </div>
  );
}

export function SchedulePanel(props: {
  tripId: string;
  day: DayResponse;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { tripId, day, onChanged } = props;
  const [places, setPlaces] = useState<PlaceItem[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
    api
      .places(tripId)
      .then((result) => setPlaces(result.items))
      .catch(() => setPlaces([]));
  }, [tripId, day.dayVersion]);

  const run = async (action: () => Promise<unknown>): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action();
      await onChanged();
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const move = (index: number, delta: number): void => {
    const ids = day.activities.map((item) => item.id);
    const target = index + delta;
    if (target < 0 || target >= ids.length) {
      return;
    }
    const swap = ids[index];
    ids[index] = ids[target];
    ids[target] = swap;
    void run(() => api.reorder(tripId, day.dayDate, ids, day.dayVersion));
  };

  return (
    <div className="grid">
      <div className="card">
        <h2>
          {t('schedule')} · {day.dayDate}
        </h2>
        {day.activities.length === 0 ? (
          <p className="muted">{t('noActivities')}</p>
        ) : (
          day.activities.map((activity, index) => (
            <ActivityRow
              key={activity.id}
              activity={activity}
              index={index}
              total={day.activities.length}
              pending={pending}
              onMove={move}
              onTime={(id, value) =>
                void run(() =>
                  api.updateVisitTime(tripId, day.dayDate, id, value === '' ? null : value, day.dayVersion),
                )
              }
              onRemove={(id) => void run(() => api.deleteActivity(tripId, day.dayDate, id, day.dayVersion))}
            />
          ))
        )}
      </div>

      <div className="card">
        <h3>{t('addPlace')}</h3>
        {places.length === 0 ? (
          <p className="muted">{t('noPlaces')}</p>
        ) : (
          <div className="trip-list">
            {places.map((place) => (
              <div className="row" key={place.id} style={{ justifyContent: 'space-between' }}>
                <span>
                  {place.name}{' '}
                  <span className="badge">{place.origin === 'poi' ? t('places') : t('customPlace')}</span>
                </span>
                <Button
                  disabled={pending}
                  onClick={() =>
                    void run(() =>
                      api.addActivity(tripId, day.dayDate, {
                        placeId: place.id,
                        expectedDayVersion: day.dayVersion,
                      }),
                    )
                  }
                >
                  {t('addActivity')}
                </Button>
              </div>
            ))}
          </div>
        )}
      </div>

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
