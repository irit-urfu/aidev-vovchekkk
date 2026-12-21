import { useEffect, useRef, useState } from 'react';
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
  IconX,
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

const HOURS = Array.from({ length: 24 }, (_, idx) => String(idx).padStart(2, '0'));
const MINUTES = Array.from({ length: 12 }, (_, idx) => String(idx * 5).padStart(2, '0'));

function TimePickerPopup(props: {
  initialValue: string | null;
  anchorRect: DOMRect;
  onApply: (value: string) => void;
  onClose: () => void;
}): ReactElement {
  const { initialValue, anchorRect, onApply, onClose } = props;
  const parts = initialValue !== null && /^\d{2}:\d{2}$/.test(initialValue) ? initialValue.split(':') : ['10', '00'];
  const [hour, setHour] = useState(parts[0]);
  const [minute, setMinute] = useState(parts[1]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  const width = 312;
  const estHeight = 408;
  const left = Math.max(8, Math.min(window.innerWidth - width - 8, anchorRect.right - width));
  const openAbove = anchorRect.bottom + 8 + estHeight > window.innerHeight && anchorRect.top > estHeight;
  const top = Math.max(
    8,
    openAbove
      ? anchorRect.top - estHeight - 8
      : Math.min(window.innerHeight - estHeight - 8, anchorRect.bottom + 8),
  );

  return (
    <div
      className="timepop-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        className="timepop"
        role="dialog"
        aria-modal="true"
        aria-label={t('selectTimeTitle')}
        style={{ left, top }}
      >
        <div className="timepop__head">
          <span className="timepop__title">{t('selectTimeTitle')}</span>
          <span className="timepop__preview">{`${hour}:${minute}`}</span>
          <IconButton ariaLabel={t('close')} onClick={onClose}>
            <IconX size={16} />
          </IconButton>
        </div>

        <div className="timepop__section" role="group" aria-label={t('hoursLabel')}>
          <span className="timepop__label">{t('hoursLabel')}</span>
          <div className="timepop__grid">
            {HOURS.map((h) => (
              <button
                key={h}
                type="button"
                className={hour === h ? 'timepop__cell timepop__cell--active' : 'timepop__cell'}
                aria-pressed={hour === h}
                onClick={() => setHour(h)}
              >
                {h}
              </button>
            ))}
          </div>
        </div>

        <div className="timepop__section" role="group" aria-label={t('minutesLabel')}>
          <span className="timepop__label">{t('minutesLabel')}</span>
          <div className="timepop__grid">
            {MINUTES.map((m) => (
              <button
                key={m}
                type="button"
                className={minute === m ? 'timepop__cell timepop__cell--active' : 'timepop__cell'}
                aria-pressed={minute === m}
                onClick={() => setMinute(m)}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="timepop__foot">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              onApply('');
              onClose();
            }}
          >
            {t('clearTime')}
          </Button>
          <Button
            size="sm"
            onClick={() => {
              onApply(`${hour}:${minute}`);
              onClose();
            }}
          >
            {t('applyTime')}
          </Button>
        </div>
      </div>
    </div>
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
  const [anchorRect, setAnchorRect] = useState<DOMRect | null>(null);
  const buttonRef = useRef<HTMLButtonElement | null>(null);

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
        <button
          ref={buttonRef}
          type="button"
          className={
            activity.visitTime === null
              ? 'activity__time activity__time-btn activity__time-btn--empty'
              : 'activity__time activity__time-btn'
          }
          aria-label={t('visitTime')}
          aria-haspopup="dialog"
          aria-expanded={anchorRect !== null}
          disabled={pending}
          onClick={() => {
            if (buttonRef.current !== null) {
              setAnchorRect(buttonRef.current.getBoundingClientRect());
            }
          }}
        >
          {activity.visitTime ?? '—'}
        </button>
        {anchorRect !== null ? (
          <TimePickerPopup
            initialValue={activity.visitTime}
            anchorRect={anchorRect}
            onClose={() => {
              setAnchorRect(null);
              buttonRef.current?.focus();
            }}
            onApply={(value) => {
              if (value !== (activity.visitTime ?? '')) {
                onTime(activity.id, value);
              }
            }}
          />
        ) : null}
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
