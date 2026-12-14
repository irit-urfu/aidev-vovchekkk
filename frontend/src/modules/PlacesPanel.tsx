import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Badge, Button, ErrorDialog, IconButton, TextField, notify, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconMapPin, IconPlus, IconSearch, IconTrash } from '../shared/icons';
import type { DayResponse, PlaceItem, PoiItem, TripCard } from '../shared/types';

type Tab = 'saved' | 'search';

export function PlacesPanel(props: {
  tripId: string;
  trip: TripCard;
  day: DayResponse | null;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { tripId, trip, day, onChanged } = props;
  const [tab, setTab] = useState<Tab>('saved');
  const [places, setPlaces] = useState<PlaceItem[]>([]);
  const [pois, setPois] = useState<PoiItem[]>([]);
  const [customOpen, setCustomOpen] = useState(false);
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

  const run = async (action: () => Promise<unknown>, toast?: string): Promise<void> => {
    setPending(true);
    setError(null);
    try {
      await action();
      await load();
      await onChanged();
      if (toast !== undefined) {
        notify('success', toast);
      }
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const addToDay = (placeId: string): void => {
    if (day === null) {
      return;
    }
    void run(
      () =>
        api.addActivity(tripId, day.dayDate, { placeId, expectedDayVersion: day.dayVersion }),
      t('toastActivityAdded'),
    );
  };

  const searchPois = async (): Promise<void> => {
    setPending(true);
    setError(null);
    const delta = 0.06;
    const bbox = `${trip.cityLon - delta},${trip.cityLat - delta},${trip.cityLon + delta},${trip.cityLat + delta}`;
    try {
      const result = await api.pois(tripId, bbox);
      setPois(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const addPoiToDay = (poi: PoiItem): void => {
    if (day === null) {
      return;
    }
    const key = globalThis.crypto?.randomUUID?.() ?? String(Date.now());
    setPending(true);
    setError(null);
    api
      .addActivity(tripId, day.dayDate, { poiToken: poi.poiToken, expectedDayVersion: day.dayVersion }, key)
      .then(async () => {
        notify('success', t('toastActivityAdded'));
        await load();
        await onChanged();
      })
      .catch((caught) => setError(toUiError(caught)))
      .finally(() => setPending(false));
  };

  const createCustom = (): void => {
    const latitude = Number(lat);
    const longitude = Number(lon);
    void run(() => api.createPlace(tripId, name, latitude, longitude), t('toastPlaceSaved'));
    setName('');
    setLat('');
    setLon('');
    setCustomOpen(false);
  };

  return (
    <div className="card stack" style={{ padding: 20, maxWidth: 720 }}>
      <div className="section-head">
        <h2 className="h2">{t('catalogTitle')}</h2>
      </div>
      <p className="muted" style={{ fontSize: 12 }}>
        {t('catalogSub')}
      </p>

      <div className="seg" role="tablist" style={{ alignSelf: 'flex-start' }}>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'saved'}
          className={tab === 'saved' ? 'seg__item seg__item--active' : 'seg__item'}
          onClick={() => setTab('saved')}
        >
          {t('saved')}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'search'}
          className={tab === 'search' ? 'seg__item seg__item--active' : 'seg__item'}
          onClick={() => setTab('search')}
        >
          {t('searchByMap')}
        </button>
      </div>

      {tab === 'saved' ? (
        <>
          <span style={{ fontWeight: 500 }}>
            {t('savedPlaces')} · {places.length}
          </span>
          {places.length === 0 ? (
            <p className="muted">{t('noPlaces')}</p>
          ) : (
            <div className="stack stack--sm">
              {places.map((place) => (
                <div className="listrow" key={place.id}>
                  <span className={place.origin === 'poi' ? 'listrow__icon' : 'listrow__icon listrow__icon--moss'}>
                    <IconMapPin size={16} />
                  </span>
                  <span className="listrow__body">
                    <span className="listrow__name">{place.name}</span>
                    {place.address !== null && place.address !== '' ? (
                      <span className="listrow__sub">{place.address}</span>
                    ) : null}
                  </span>
                  {place.isUsed ? <Badge tone="sand">{t('inSchedule')}</Badge> : null}
                  <Button
                    variant="outline"
                    onClick={() => addToDay(place.id)}
                    disabled={pending || day === null}
                  >
                    {t('addToDay')}
                  </Button>
                  <IconButton
                    ariaLabel={t('remove')}
                    disabled={pending || place.isUsed}
                    onClick={() => void run(() => api.deletePlace(tripId, place.id), t('toastPlaceDeleted'))}
                  >
                    <IconTrash size={16} />
                  </IconButton>
                </div>
              ))}
            </div>
          )}

          {customOpen ? (
            <div className="card stack" style={{ padding: 16, background: 'var(--sand)', border: 'none' }}>
              <TextField label={t('placeName')} value={name} onChange={setName} />
              <div className="grid-2">
                <TextField label={t('latitude')} value={lat} onChange={setLat} inputMode="decimal" />
                <TextField label={t('longitude')} value={lon} onChange={setLon} inputMode="decimal" />
              </div>
              <div className="row row--between">
                <Button variant="ghost" onClick={() => setCustomOpen(false)}>
                  {t('cancel')}
                </Button>
                <Button
                  disabled={pending || name === '' || lat === '' || lon === ''}
                  onClick={createCustom}
                >
                  {t('saveCustomPlace')}
                </Button>
              </div>
            </div>
          ) : (
            <Button variant="outline" block onClick={() => setCustomOpen(true)}>
              <IconPlus size={16} />
              {t('saveCustomPlace')}
            </Button>
          )}
        </>
      ) : (
        <>
          <Button variant="outline" onClick={searchPois} disabled={pending}>
            <IconSearch size={16} />
            {t('searchPois')}
          </Button>
          {pois.length === 0 ? (
            <p className="muted">{t('zoomIn')}</p>
          ) : (
            <div className="stack stack--sm">
              {pois.map((poi) => (
                <div className="listrow" key={poi.osmId}>
                  <span className="listrow__icon">
                    <IconMapPin size={16} />
                  </span>
                  <span className="listrow__body">
                    <span className="listrow__name">{poi.name}</span>
                    {poi.address !== null && poi.address !== '' ? (
                      <span className="listrow__sub">{poi.address}</span>
                    ) : null}
                  </span>
                  {poi.isOutsideCity ? <Badge tone="amber">{t('outsideCity')}</Badge> : null}
                  <Button
                    variant="outline"
                    onClick={() => addPoiToDay(poi)}
                    disabled={pending || day === null}
                  >
                    {t('addToDay')}
                  </Button>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
