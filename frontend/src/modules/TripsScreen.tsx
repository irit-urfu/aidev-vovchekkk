import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, Field, Spinner, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { CreateTripPayload, GeoCity, TripListItem } from '../shared/types';
import { TripDetail } from './TripDetail';

export function TripsScreen(): ReactElement {
  const [trips, setTrips] = useState<TripListItem[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async () => {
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

  return (
    <div className="grid">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h1>{t('trips')}</h1>
        <Button onClick={() => setCreating(true)}>{t('newTrip')}</Button>
      </div>
      {trips === null ? (
        <div className="center">
          <Spinner />
        </div>
      ) : trips.length === 0 ? (
        <p className="muted">{t('emptyTrips')}</p>
      ) : (
        <div className="trip-list">
          {trips.map((trip) => (
            <div className="card trip-card" key={trip.id}>
              <div>
                <h3>{trip.title}</h3>
                <p className="muted">
                  {trip.cityName} · {trip.startDate} — {trip.endDate}
                </p>
                <span className="badge">{trip.role === 'owner' ? t('owner') : t('editor')}</span>
              </div>
              <Button variant="ghost" onClick={() => setSelected(trip.id)}>
                {t('schedule')}
              </Button>
            </div>
          ))}
        </div>
      )}
      {creating ? (
        <CreateTripDialog
          onClose={() => setCreating(false)}
          onCreated={(tripId) => {
            setCreating(false);
            setSelected(tripId);
          }}
        />
      ) : null}
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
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
    try {
      const result = await api.geoCities(query);
      setCities(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    }
  };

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
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <form
        className="modal grid"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <h3>{t('newTrip')}</h3>
        <Field label={t('tripTitle')} value={title} onChange={setTitle} required />
        <div className="row">
          <Field label={t('city')} value={query} onChange={setQuery} />
          <Button variant="ghost" onClick={() => void search()}>
            {t('citySearch')}
          </Button>
        </div>
        {cities.length > 0 ? (
          <div className="grid">
            {cities.map((item) => (
              <button
                type="button"
                key={`${item.name}-${item.lat}-${item.lon}`}
                className={city?.name === item.name ? 'btn btn-primary' : 'btn'}
                onClick={() => setCity(item)}
              >
                {item.name}
              </button>
            ))}
          </div>
        ) : null}
        <div className="row">
          <Field label={t('startDate')} value={startDate} onChange={setStartDate} type="date" required />
          <Field label={t('endDate')} value={endDate} onChange={setEndDate} type="date" required />
        </div>
        <div className="modal-actions">
          <Button variant="ghost" onClick={onClose}>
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
