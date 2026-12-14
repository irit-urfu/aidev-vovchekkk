import { useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Badge, Button, ErrorDialog, IconButton, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconChevronDown, IconChevronUp, IconGrip, IconPlus, IconTrash } from '../shared/icons';
import { dayNumber, formatDayShort } from '../shared/format';
import type { ActivityItem, DayResponse, TripCard } from '../shared/types';
import { MapPanel } from './MapPanel';

function originBadge(activity: ActivityItem): ReactElement {
  return activity.origin === 'poi' ? (
    <Badge tone="pine">{t('poi')}</Badge>
  ) : (
    <Badge tone="moss">{t('customPlace')}</Badge>
  );
}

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

  return (
    <div className="activity">
      <span className="activity__grip">
        <IconGrip size={16} />
      </span>
      <span className="activity__num">{activity.sortOrder}</span>

      <div className="activity__body">
        <span className="activity__name">{activity.placeName}</span>
        {activity.address !== null && activity.address !== '' ? (
          <span className="activity__addr">{activity.address}</span>
        ) : null}
        <span className="activity__badges">
          {originBadge(activity)}
          {activity.isOutsideCity ? <Badge tone="amber">{t('outsideCity')}</Badge> : null}
        </span>
      </div>

      <div className="activity__side">
        <input
          className="activity__time"
          aria-label={t('visitTime')}
          value={time}
          placeholder="--:--"
          size={5}
          style={{
            border: 'none',
            background: 'none',
            width: 44,
            textAlign: 'right',
            outline: 'none',
            color: 'var(--ink)',
          }}
          onChange={(event) => setTime(event.target.value)}
          onBlur={() => {
            if (time !== (activity.visitTime ?? '')) {
              onTime(activity.id, time);
            }
          }}
        />
        <div className="activity__actions">
          <IconButton
            small
            ariaLabel={t('moveUp')}
            disabled={index === 0 || pending}
            onClick={() => onMove(index, -1)}
          >
            <IconChevronUp size={14} />
          </IconButton>
          <IconButton
            small
            ariaLabel={t('moveDown')}
            disabled={index === total - 1 || pending}
            onClick={() => onMove(index, 1)}
          >
            <IconChevronDown size={14} />
          </IconButton>
          <IconButton small ariaLabel={t('remove')} disabled={pending} onClick={() => onRemove(activity.id)}>
            <IconTrash size={14} />
          </IconButton>
        </div>
      </div>
    </div>
  );
}

export function SchedulePanel(props: {
  trip: TripCard;
  day: DayResponse;
  onChanged: () => Promise<void>;
  onOpenCatalog: () => void;
}): ReactElement {
  const { trip, day, onChanged, onOpenCatalog } = props;
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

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
    void run(() => api.reorder(trip.id, day.dayDate, ids, day.dayVersion));
  };

  return (
    <div className="schedule">
      <div className="schedule__panel">
        <div className="section-head">
          <span style={{ fontSize: 16, fontWeight: 600 }}>
            {t('day')} {dayNumber(trip.days, day.dayDate)} · {formatDayShort(day.dayDate)}
          </span>
          <span className="muted" style={{ fontSize: 12 }}>
            {day.activities.length} / 100 {t('activities')}
          </span>
        </div>

        {day.activities.length === 0 ? (
          <p className="muted">{t('noActivities')}</p>
        ) : (
          <div className="stack stack--sm">
            {day.activities.map((activity, index) => (
              <ActivityRow
                key={activity.id}
                activity={activity}
                index={index}
                total={day.activities.length}
                pending={pending}
                onMove={move}
                onTime={(id, value) =>
                  void run(() =>
                    api.updateVisitTime(trip.id, day.dayDate, id, value === '' ? null : value, day.dayVersion),
                  )
                }
                onRemove={(id) => void run(() => api.deleteActivity(trip.id, day.dayDate, id, day.dayVersion))}
              />
            ))}
          </div>
        )}

        <div className="grow" />
        <Button variant="outline" block onClick={onOpenCatalog}>
          <IconPlus size={16} />
          {t('addActivity')}
        </Button>
      </div>

      <MapPanel trip={trip} day={day} onChanged={onChanged} embedded />

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
