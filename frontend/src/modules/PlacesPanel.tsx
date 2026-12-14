import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import {
  AlertBanner,
  Button,
  ErrorDialog,
  IconButton,
  PanelEmptyState,
  TextField,
  notify,
  toUiError,
} from '../shared/ui';
import type { UiError } from '../shared/ui';
import {
  IconArrowLeft,
  IconClock,
  IconInfo,
  IconMapPin,
  IconPlus,
  IconSearch,
  IconTrash,
  IconX,
} from '../shared/icons';
import type { DayResponse, PlaceItem, PoiItem, TripCard } from '../shared/types';
import type { MapViewport } from './MapPanel';

type Tab = 'saved' | 'search';

function formatTimer(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function PlacesPanel(props: {
  tripId: string;
  trip: TripCard;
  day: DayResponse | null;
  mapView?: MapViewport | null;
  onChanged: () => Promise<void>;
  onClose?: () => void;
  asDrawer?: boolean;
}): ReactElement {
  const { tripId, trip, day, mapView, onChanged, onClose, asDrawer = true } = props;
  const [tab, setTab] = useState<Tab>('saved');
  const [places, setPlaces] = useState<PlaceItem[]>([]);
  const [pois, setPois] = useState<PoiItem[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [customOpen, setCustomOpen] = useState(false);
  const [name, setName] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');
  const [pending, setPending] = useState(false);
  const [poiRateSeconds, setPoiRateSeconds] = useState(0);
  const [poiRemaining, setPoiRemaining] = useState(2);
  const [osmUnavailable, setOsmUnavailable] = useState(false);
  const [placeInUseError, setPlaceInUseError] = useState(false);
  const [placeLimitReached, setPlaceLimitReached] = useState(false);
  const [occWarning, setOccWarning] = useState(false);
  const [coordError, setCoordError] = useState<string | null>(null);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
    if (poiRateSeconds <= 0) {
      return;
    }
    const timer = window.setTimeout(() => {
      const next = poiRateSeconds - 1;
      setPoiRateSeconds(next);
      if (next <= 0) {
        setPoiRemaining(2);
      }
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [poiRateSeconds]);

  const load = useCallback(async (): Promise<void> => {
    try {
      const result = await api.places(tripId);
      setPlaces(result.items);
      const customTotal = result.items.filter((item) => item.origin === 'custom').length;
      setPlaceLimitReached(customTotal >= 300);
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
    setPlaceInUseError(false);
    setOccWarning(false);
    try {
      await action();
      await load();
      await onChanged();
      if (toast !== undefined) {
        notify('success', toast);
      }
    } catch (caught) {
      const ui = toUiError(caught);
      if (ui.code === 'PLACE_IN_USE') {
        setPlaceInUseError(true);
      } else if (ui.code === 'CUSTOM_PLACE_LIMIT_EXCEEDED') {
        setPlaceLimitReached(true);
      } else if (ui.status === 409 || ui.code === 'DAY_VERSION_CONFLICT') {
        setOccWarning(true);
        await onChanged();
      } else {
        setError(ui);
      }
    } finally {
      setPending(false);
    }
  };

  const addToDay = (placeId: string): void => {
    if (day === null) {
      return;
    }
    void run(
      () => api.addActivity(tripId, day.dayDate, { placeId, expectedDayVersion: day.dayVersion }),
      t('toastActivityAdded'),
    );
  };

  const poiZoomOk = mapView === undefined || mapView === null || mapView.zoom >= 13;

  const searchPois = async (): Promise<void> => {
    if (poiRateSeconds > 0 || pending || !poiZoomOk) {
      return;
    }
    setPending(true);
    setError(null);
    setOsmUnavailable(false);
    setOccWarning(false);
    const delta = 0.06;
    const bbox =
      mapView?.bbox ??
      `${trip.cityLon - delta},${trip.cityLat - delta},${trip.cityLon + delta},${trip.cityLat + delta}`;
    try {
      const result = await api.pois(tripId, bbox);
      setPois(result.items);
      setPoiRemaining((prev) => Math.max(0, prev - 1));
    } catch (caught) {
      const ui = toUiError(caught);
      if (ui.status === 429 || ui.code === 'RATE_LIMITED') {
        setPoiRateSeconds(ui.retryAfterSeconds ?? 60);
        setPoiRemaining(0);
      } else if (ui.status === 502 || ui.code === 'OVERPASS_UNAVAILABLE') {
        setOsmUnavailable(true);
      } else {
        setError(ui);
      }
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
    setOccWarning(false);
    api
      .addActivity(tripId, day.dayDate, { poiToken: poi.poiToken, expectedDayVersion: day.dayVersion }, key)
      .then(async () => {
        notify('success', t('toastActivityAdded'));
        await load();
        await onChanged();
      })
      .catch(async (caught) => {
        const ui = toUiError(caught);
        if (ui.status === 409 || ui.code === 'DAY_VERSION_CONFLICT') {
          setOccWarning(true);
          await onChanged();
        } else {
          setError(ui);
        }
      })
      .finally(() => setPending(false));
  };

  const createCustom = async (): Promise<void> => {
    const latitude = Number(lat);
    const longitude = Number(lon);
    if (
      !Number.isFinite(latitude) ||
      latitude < -90 ||
      latitude > 90 ||
      !Number.isFinite(longitude) ||
      longitude < -180 ||
      longitude > 180
    ) {
      setCoordError(t('coordsInvalid'));
      return;
    }
    setCoordError(null);
    await run(async () => {
      await api.createPlace(tripId, name.trim(), latitude, longitude);
      setName('');
      setLat('');
      setLon('');
      setCustomOpen(false);
      setOsmUnavailable(false);
      setTab('saved');
    }, t('toastPlaceSaved'));
  };

  const filteredPois = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (q === '') {
      return pois;
    }
    return pois.filter(
      (poi) =>
        poi.name.toLowerCase().includes(q) ||
        (poi.address !== null && poi.address.toLowerCase().includes(q)),
    );
  }, [pois, searchQuery]);

  const customCount = useMemo(
    () => places.filter((item) => item.origin === 'custom').length,
    [places],
  );
  const limitActive = placeLimitReached || customCount >= 300;

  const content = (
    <div className={asDrawer ? 'drawer' : 'stack'} role={asDrawer ? 'dialog' : undefined} aria-label={t('catalogTitle')}>
      {asDrawer ? (
        <>
          <div className="mobile-modal-bar">
            <button type="button" className="mobile-modal-bar__back" onClick={onClose} aria-label={t('close')}>
              <IconArrowLeft size={20} />
              <span>{t('catalogTitle')}</span>
            </button>
            <IconButton ariaLabel={t('close')} onClick={onClose}>
              <IconX size={20} />
            </IconButton>
          </div>
          <div className="modal__head modal__head--desktop-only">
            <h2 className="h2">{t('catalogTitle')}</h2>
            {onClose !== undefined ? (
              <IconButton ariaLabel={t('close')} onClick={onClose}>
                <IconX size={18} />
              </IconButton>
            ) : null}
          </div>
        </>
      ) : (
        <div className="modal__head">
          <h2 className="h2">{t('catalogTitle')}</h2>
        </div>
      )}

      <p className="muted" style={{ margin: 0, fontSize: 12, lineHeight: '17px' }}>
        {t('catalogSub')}
      </p>

      <div className="seg seg--full" role="tablist">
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
          {occWarning ? <AlertBanner tone="warning">{t('occConflict')}</AlertBanner> : null}
          {placeInUseError ? <AlertBanner tone="error">{t('placeInUseBanner')}</AlertBanner> : null}
          {limitActive ? <AlertBanner tone="warning">{t('placeLimitBanner')}</AlertBanner> : null}

          {places.length === 0 ? (
            <PanelEmptyState
              compact
              icon={<IconMapPin size={28} />}
              title={t('emptyPlacesTitle')}
              body={t('emptyPlacesBody')}
              action={
                <Button onClick={() => setTab('search')}>
                  <IconSearch size={16} />
                  <span>{t('findOnMap')}</span>
                </Button>
              }
            />
          ) : (
            <>
              <span style={{ fontSize: 14, lineHeight: '20px', fontWeight: 500 }}>
                {t('savedPlaces')} · {places.length}
              </span>

              <div className="stack" style={{ gap: 12 }}>
                {places.map((place) => (
                  <div className="listrow" key={place.id}>
                    <span
                      className={
                        place.origin === 'poi' ? 'listrow__icon' : 'listrow__icon listrow__icon--moss'
                      }
                    >
                      <IconMapPin size={16} />
                    </span>
                    <span className="listrow__body">
                      <span className="listrow__name">{place.name}</span>
                      {place.address !== null && place.address !== '' ? (
                        <span className="listrow__sub">{place.address}</span>
                      ) : null}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => addToDay(place.id)}
                      disabled={pending || day === null}
                    >
                      {t('addToDay')}
                    </Button>
                    <IconButton
                      ariaLabel={t('remove')}
                      disabled={pending}
                      onClick={() => {
                        if (place.isUsed) {
                          setPlaceInUseError(true);
                          return;
                        }
                        void run(() => api.deletePlace(tripId, place.id), t('toastPlaceDeleted'));
                      }}
                    >
                      <IconTrash size={16} />
                    </IconButton>
                  </div>
                ))}
              </div>
            </>
          )}

          <div className="grow" />

          {limitActive ? (
            <div className="row row--between" style={{ fontSize: 14, lineHeight: '20px' }}>
              <span>{t('savedPlacesCountLabel')}</span>
              <span>{t('savedPlacesRange', { n: customCount })}</span>
            </div>
          ) : null}

          {customOpen ? (
            <div className="card stack" style={{ padding: 16, background: 'var(--sand)', border: 'none' }}>
              <TextField
                label={t('placeName')}
                value={name}
                onChange={setName}
                placeholder={t('customPlacePlaceholder')}
              />
              <div className="grid-2">
                <TextField
                  label={t('latitude')}
                  value={lat}
                  onChange={(value) => {
                    setLat(value);
                    setCoordError(null);
                  }}
                  placeholder="41.9028"
                  inputMode="decimal"
                />
                <TextField
                  label={t('longitude')}
                  value={lon}
                  onChange={(value) => {
                    setLon(value);
                    setCoordError(null);
                  }}
                  placeholder="12.4964"
                  inputMode="decimal"
                />
              </div>
              {coordError !== null ? <AlertBanner tone="error">{coordError}</AlertBanner> : null}
              <p className="field__hint">{t('coordsRangeHint')}</p>
              <div className="row row--between">
                <Button variant="ghost" onClick={() => setCustomOpen(false)}>
                  {t('cancel')}
                </Button>
                <Button
                  disabled={pending || name.trim() === '' || lat === '' || lon === ''}
                  onClick={() => void createCustom()}
                >
                  <IconPlus size={16} />
                  <span>{t('savePlace')}</span>
                </Button>
              </div>
            </div>
          ) : (
            <Button
              variant="outline"
              block
              disabled={limitActive}
              onClick={() => setCustomOpen(true)}
            >
              <IconPlus size={16} />
              <span>{t('saveCustomPlace')}</span>
            </Button>
          )}
        </>
      ) : (
        <>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (pois.length === 0) {
                void searchPois();
              }
            }}
          >
            <TextField
              label={t('searchPlacesLabel')}
              value={searchQuery}
              onChange={setSearchQuery}
              placeholder={t('searchPlacesPlaceholder')}
              icon={<IconSearch size={16} />}
              disabled={poiRateSeconds > 0}
              hint={pois.length > 0 ? `${t('searchVisibleHint')}: ${pois.length}` : t('searchHintPrompt')}
              action={
                searchQuery !== '' ? (
                  <button
                    type="button"
                    className="input__action"
                    aria-label={t('close')}
                    onClick={() => setSearchQuery('')}
                  >
                    <IconX size={16} />
                  </button>
                ) : undefined
              }
            />
          </form>

          {poiRateSeconds > 0 ? (
            <>
              <AlertBanner tone="warning">
                {t('poiRateLimitBanner', { s: poiRateSeconds })}
              </AlertBanner>
              <div className="timer-box">
                <IconClock size={20} style={{ color: 'var(--secondary)' }} />
                <span>{t('poiNextRequestTimer', { time: formatTimer(poiRateSeconds) })}</span>
              </div>
              <p className="field__hint">{t('poiLimitRuleHint')}</p>
            </>
          ) : osmUnavailable ? (
            <>
              {occWarning ? <AlertBanner tone="warning">{t('occConflict')}</AlertBanner> : null}
              <AlertBanner tone="error">{t('osmUnavailableBanner')}</AlertBanner>
              <span style={{ fontSize: 14, fontWeight: 500 }}>{t('customPlace')}</span>
              <TextField
                label={t('placeName')}
                value={name}
                onChange={setName}
                placeholder={t('customPlacePlaceholder')}
              />
              <div className="grid-2">
                <TextField
                  label={t('latitude')}
                  value={lat}
                  onChange={(value) => {
                    setLat(value);
                    setCoordError(null);
                  }}
                  placeholder="41.9028"
                  inputMode="decimal"
                />
                <TextField
                  label={t('longitude')}
                  value={lon}
                  onChange={(value) => {
                    setLon(value);
                    setCoordError(null);
                  }}
                  placeholder="12.4964"
                  inputMode="decimal"
                />
              </div>
              {coordError !== null ? <AlertBanner tone="error">{coordError}</AlertBanner> : null}
              <p className="field__hint">{t('coordsRangeHint')}</p>
              <div className="grow" />
              <Button
                block
                disabled={pending || name.trim() === '' || lat === '' || lon === ''}
                onClick={() => void createCustom()}
              >
                <IconPlus size={16} />
                <span>{t('savePlace')}</span>
              </Button>
              <Button
                variant="outline"
                block
                onClick={() => void searchPois()}
                disabled={pending || poiRateSeconds > 0 || !poiZoomOk}
              >
                <IconSearch size={16} />
                <span>{t('searchRetryBtn')}</span>
              </Button>
            </>
          ) : (
            <>
              {occWarning ? <AlertBanner tone="warning">{t('occConflict')}</AlertBanner> : null}
              {!poiZoomOk ? <AlertBanner tone="warning">{t('zoomIn')}</AlertBanner> : null}
              <div className="row" style={{ gap: 6 }}>
                <IconInfo size={14} style={{ color: 'var(--muted)' }} />
                <span style={{ fontSize: 13, color: 'var(--secondary)' }}>
                  {t('poiQuotaHint', { n: poiRemaining })}
                </span>
              </div>

              {filteredPois.length > 0 ? (
                <div className="stack" style={{ gap: 12 }}>
                  {filteredPois.map((poi) => (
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
                      <Button
                        size="sm"
                        onClick={() => addPoiToDay(poi)}
                        disabled={pending || day === null}
                      >
                        {t('addToDay')}
                      </Button>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="muted" style={{ margin: 0 }}>
                  {t('zoomIn')}
                </p>
              )}
            </>
          )}

          {!osmUnavailable ? (
            <>
              <div className="grow" />
              <Button
                variant={poiRateSeconds > 0 ? 'ghost' : 'outline'}
                block
                onClick={() => void searchPois()}
                disabled={pending || poiRateSeconds > 0 || !poiZoomOk}
              >
                <IconSearch size={16} />
                <span>{t('searchOnMapBtn')}</span>
              </Button>
            </>
          ) : null}
        </>
      )}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );

  if (!asDrawer) {
    return content;
  }

  return (
    <div
      className="drawer-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget && onClose !== undefined) {
          onClose();
        }
      }}
    >
      {content}
    </div>
  );
}
