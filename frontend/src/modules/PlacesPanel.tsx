import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, Field, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { PlaceItem } from '../shared/types';

export function PlacesPanel(props: {
  tripId: string;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { tripId, onChanged } = props;
  const [places, setPlaces] = useState<PlaceItem[]>([]);
  const [name, setName] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  const load = useCallback(async (): Promise<void> => {
    try {
      const result = await api.places(tripId);
      setPlaces(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    }
  }, [tripId]);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<unknown>): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action();
      await load();
      await onChanged();
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const create = (): void => {
    const latitude = Number(lat);
    const longitude = Number(lon);
    void run(() => api.createPlace(tripId, name, latitude, longitude));
    setName('');
    setLat('');
    setLon('');
  };

  return (
    <div className="grid">
      <div className="card">
        <h2>{t('places')}</h2>
        {places.length === 0 ? (
          <p className="muted">{t('noPlaces')}</p>
        ) : (
          <div className="trip-list">
            {places.map((place) => (
              <div className="row" key={place.id} style={{ justifyContent: 'space-between' }}>
                <span>
                  {place.name}{' '}
                  <span className="badge">
                    {place.origin === 'poi' ? t('places') : t('customPlace')}
                  </span>
                  {place.isUsed ? <span className="badge">в расписании</span> : null}
                </span>
                <Button
                  variant="danger"
                  disabled={pending || place.isUsed}
                  onClick={() => void run(() => api.deletePlace(tripId, place.id))}
                >
                  {t('remove')}
                </Button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card grid">
        <h3>{t('customPlace')}</h3>
        <Field label={t('placeName')} value={name} onChange={setName} />
        <div className="row">
          <Field label={t('latitude')} value={lat} onChange={setLat} />
          <Field label={t('longitude')} value={lon} onChange={setLon} />
        </div>
        <Button disabled={pending || name === '' || lat === '' || lon === ''} onClick={create}>
          {t('addActivity')}
        </Button>
      </div>

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
