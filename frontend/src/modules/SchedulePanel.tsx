import { useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  ActivityRowSkeleton,
  AlertBanner,
  Badge,
  Button,
  ErrorDialog,
  IconButton,
  PanelEmptyState,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import {
  IconCalendar,
  IconChevronDown,
  IconChevronUp,
  IconGrip,
  IconPlus,
  IconTrash,
} from '../shared/icons';
import { dayNumber, formatDayShort } from '../shared/format';
import type { ActivityItem, DayResponse, TripCard } from '../shared/types';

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
  selected: boolean;
  pending: boolean;
  onSelect: () => void;
  onMove: (index: number, delta: number) => void;
  onTime: (activityId: string, value: string) => void;
  onRemove: (activityId: string) => void;
}): ReactElement {
  const { activity, index, total, selected, pending, onSelect, onMove, onTime, onRemove } = props;
  const [time, setTime] = useState(activity.visitTime ?? '');

  useEffect(() => {
    setTime(activity.visitTime ?? '');
  }, [activity.visitTime]);

  return (
    <div
      className={selected ? 'activity activity--selected' : 'activity'}
      onClick={onSelect}
    >
      <span className="activity__grip" aria-hidden="true">
        <IconGrip size={16} />
      </span>
      <span className={activity.origin === 'custom' ? 'activity__num activity__num--moss' : 'activity__num'}>
        {activity.sortOrder}
      </span>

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

      <div className="activity__side" onClick={(event) => event.stopPropagation()}>
        <input
          className="activity__time"
          aria-label={t('visitTime')}
          value={time}
          placeholder="—"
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
            const normalized = time.trim();
            if (normalized !== (activity.visitTime ?? '')) {
              onTime(activity.id, normalized);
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
          <IconButton
            small
            ariaLabel={t('remove')}
            disabled={pending}
            onClick={() => onRemove(activity.id)}
          >
            <IconTrash size={14} />
          </IconButton>
        </div>
      </div>
    </div>
  );
}

export function SchedulePanel(props: {
  trip: TripCard;
  day: DayResponse | null;
  loading: boolean;
  selectedActivityId: string | null;
  onSelectActivity: (activityId: string | null) => void;
  onChanged: () => Promise<void>;
  onOpenCatalog: () => void;
  selectedDate: string;
}): ReactElement {
  const {
    trip,
    day,
    loading,
    selectedActivityId,
    onSelectActivity,
    onChanged,
    onOpenCatalog,
    selectedDate,
  } = props;
  const [pending, setPending] = useState(false);
  const [occConflict, setOccConflict] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
    setOccConflict(false);
  }, [selectedDate]);

  const run = async (action: () => Promise<unknown>, toast?: string): Promise<void> => {
    setPending(true);
    setError(null);
    setOccConflict(false);
    try {
      await action();
      await onChanged();
      if (toast !== undefined) {
        notify('success', toast);
      }
    } catch (caught) {
      const ui = toUiError(caught);
      if (ui.status === 409 && ui.code === 'DAY_VERSION_CONFLICT') {
        setOccConflict(true);
        await onChanged();
      } else {
        setError(ui);
      }
    } finally {
      setPending(false);
    }
  };

  const move = (index: number, delta: number): void => {
    if (day === null) {
      return;
    }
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

  const count = day?.activities.length ?? 0;
  const limitReached = count >= 100;

  return (
    <div className="schedule__panel">
      <div className="section-head">
        <span style={{ fontSize: 16, lineHeight: '23px', fontWeight: 600 }}>
          {t('day')} {dayNumber(trip.days, selectedDate)} · {formatDayShort(selectedDate)}
        </span>
        <span className="muted" style={{ fontSize: 12, lineHeight: '17px' }}>
          {count} / 100 {t('activities')}
        </span>
      </div>

      {occConflict ? (
        <AlertBanner
          tone="warning"
          actionLabel={t('refreshSchedule')}
          onAction={() => {
            setOccConflict(false);
            void onChanged();
          }}
        >
          {t('occConflict')}
        </AlertBanner>
      ) : null}

      {limitReached ? <AlertBanner tone="error">{t('dayLimitReached')}</AlertBanner> : null}

      {loading || day === null ? (
        <div className="stack stack--sm">
          {Array.from({ length: 4 }, (_, index) => (
            <ActivityRowSkeleton key={index} />
          ))}
        </div>
      ) : day.activities.length === 0 ? (
        <PanelEmptyState
          icon={<IconCalendar size={24} />}
          title={t('noActivitiesTitle')}
          body={t('noActivitiesBody')}
          action={
            <Button onClick={onOpenCatalog}>
              <IconPlus size={16} />
              <span>{t('addActivity')}</span>
            </Button>
          }
        />
      ) : (
        <div className="stack" style={{ gap: 12 }}>
          {day.activities.map((activity, index) => (
            <ActivityRow
              key={activity.id}
              activity={activity}
              index={index}
              total={day.activities.length}
              selected={selectedActivityId === activity.id}
              pending={pending}
              onSelect={() =>
                onSelectActivity(selectedActivityId === activity.id ? null : activity.id)
              }
              onMove={move}
              onTime={(id, value) =>
                void run(() =>
                  api.updateVisitTime(
                    trip.id,
                    day.dayDate,
                    id,
                    value === '' ? null : value,
                    day.dayVersion,
                  ),
                )
              }
              onRemove={(id) =>
                void run(
                  () => api.deleteActivity(trip.id, day.dayDate, id, day.dayVersion),
                  t('toastActivityDeleted'),
                )
              }
            />
          ))}
        </div>
      )}

      <div className="grow" />
      <Button variant="outline" block disabled={limitReached} onClick={onOpenCatalog}>
        <IconPlus size={16} />
        <span>{t('addActivity')}</span>
      </Button>

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
