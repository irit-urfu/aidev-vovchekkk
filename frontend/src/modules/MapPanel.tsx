import { useEffect, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import maplibregl from 'maplibre-gl';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Badge, Button, ErrorDialog, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconMapPin, IconSearch } from '../shared/icons';
import { dayNumber, formatDayShort } from '../shared/format';
import type { DayResponse, PoiItem, TripCard } from '../shared/types';

const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';
const MIN_POI_ZOOM = 13;
const ROUTE_COLOR = '#1f6f5c';

export function MapPanel(props: {
  trip: TripCard;
  day: DayResponse;
  onChanged: () => Promise<void>;
  embedded?: boolean;
  onOpenSchedule?: () => void;
}): ReactElement {
  const { trip, day, onChanged, embedded = false, onOpenSchedule } = props;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [degraded, setDegraded] = useState(false);
  const [zoom, setZoom] = useState(MIN_POI_ZOOM);
  const [pois, setPois] = useState<PoiItem[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (container === null || mapRef.current !== null) {
      return;
    }
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container,
        style: STYLE_URL,
        center: [trip.cityLon, trip.cityLat],
        zoom: MIN_POI_ZOOM,
      });
    } catch {
      setDegraded(true);
      return;
    }
    map.on('error', () => setDegraded(true));
    map.on('zoom', () => setZoom(map.getZoom()));
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [trip.cityLat, trip.cityLon]);

  useEffect(() => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    const apply = (): void => {
      markersRef.current.forEach((marker) => marker.remove());
      markersRef.current = day.activities.map((activity, index) => {
        const element = document.createElement('div');
        element.className = 'marker';
        element.textContent = String(index + 1);
        return new maplibregl.Marker({ element })
          .setLngLat([activity.lon, activity.lat])
          .setPopup(new maplibregl.Popup().setText(activity.placeName))
          .addTo(map);
      });
      const coordinates = day.activities.map(
        (activity) => [activity.lon, activity.lat] as [number, number],
      );
      const feature: GeoJSON.Feature = {
        type: 'Feature',
        properties: {},
        geometry: { type: 'LineString', coordinates },
      };
      const source = map.getSource('route') as maplibregl.GeoJSONSource | undefined;
      if (source !== undefined) {
        source.setData(feature);
      } else {
        map.addSource('route', { type: 'geojson', data: feature });
        map.addLayer({
          id: 'route-line',
          type: 'line',
          source: 'route',
          paint: { 'line-color': ROUTE_COLOR, 'line-width': 4, 'line-opacity': 0.9 },
          layout: { 'line-cap': 'round', 'line-join': 'round' },
        });
      }
      if (coordinates.length > 0) {
        const bounds = coordinates.reduce(
          (acc, point) => acc.extend(point),
          new maplibregl.LngLatBounds(coordinates[0], coordinates[0]),
        );
        map.fitBounds(bounds, { padding: 60, maxZoom: 14 });
      } else {
        map.flyTo({ center: [trip.cityLon, trip.cityLat], zoom: MIN_POI_ZOOM });
      }
    };
    if (map.loaded()) {
      apply();
    } else {
      map.once('load', apply);
    }
  }, [day, trip.cityLat, trip.cityLon]);

  const searchPois = async (): Promise<void> => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    if (map.getZoom() < MIN_POI_ZOOM) {
      setError({ message: t('zoomIn') });
      return;
    }
    const bounds = map.getBounds();
    const bbox = `${bounds.getWest()},${bounds.getSouth()},${bounds.getEast()},${bounds.getNorth()}`;
    setPending(true);
    setError(null);
    try {
      const result = await api.pois(trip.id, bbox);
      setPois(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const addPoi = (poi: PoiItem): void => {
    const key = globalThis.crypto?.randomUUID?.() ?? String(Date.now());
    setPending(true);
    setError(null);
    api
      .addActivity(
        trip.id,
        day.dayDate,
        { poiToken: poi.poiToken, expectedDayVersion: day.dayVersion },
        key,
      )
      .then(() => onChanged())
      .catch((caught) => setError(toUiError(caught)))
      .finally(() => setPending(false));
  };

  const fitBounds = (): void => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    const coordinates = day.activities.map((a) => [a.lon, a.lat] as [number, number]);
    if (coordinates.length === 0) {
      map.flyTo({ center: [trip.cityLon, trip.cityLat], zoom: MIN_POI_ZOOM });
      return;
    }
    const bounds = coordinates.reduce(
      (acc, point) => acc.extend(point),
      new maplibregl.LngLatBounds(coordinates[0], coordinates[0]),
    );
    map.fitBounds(bounds, { padding: 60, maxZoom: 14 });
  };

  if (degraded) {
    return (
      <div className="card stack" style={{ padding: 20 }}>
        <p className="muted">{t('mapUnavailable')}</p>
        {day.activities.length === 0 ? (
          <p className="muted">{t('noActivities')}</p>
        ) : (
          <div className="stack stack--sm">
            {day.activities.map((activity) => (
              <div className="listrow" key={activity.id}>
                <span className="listrow__icon">{activity.sortOrder}</span>
                <span className="listrow__name">{activity.placeName}</span>
                <span className="mono muted">{activity.visitTime ?? '—'}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="map-wrap">
      <div ref={containerRef} className="map-canvas" />

      <div className="map-controls">
        <button type="button" className="map-ctrl" aria-label="Приблизить" onClick={() => mapRef.current?.zoomIn()}>
          +
        </button>
        <button type="button" className="map-ctrl" aria-label="Отдалить" onClick={() => mapRef.current?.zoomOut()}>
          −
        </button>
        <button type="button" className="map-fit" onClick={fitBounds}>
          {t('fitBounds')}
        </button>
      </div>

      {!embedded ? (
        <div className="map-overlay">
          <div className="section-head">
            <span style={{ fontSize: 16, fontWeight: 600 }}>
              {t('day')} {dayNumber(trip.days, day.dayDate)} · {formatDayShort(day.dayDate)}
            </span>
            <span className="muted" style={{ fontSize: 12 }}>
              {day.activities.length} / 100
            </span>
          </div>

          {day.activities.length === 0 ? (
            <p className="muted">{t('noActivities')}</p>
          ) : (
            <div className="stack stack--sm">
              {day.activities.map((activity, index) => (
                <div className="map-overlay__row" key={activity.id}>
                  <span className="activity__num" style={{ width: 22, height: 22 }}>
                    {index + 1}
                  </span>
                  <span className="listrow__name">{activity.placeName}</span>
                  <span className="mono muted" style={{ fontSize: 12 }}>
                    {activity.visitTime ?? '—'}
                  </span>
                </div>
              ))}
            </div>
          )}

          <Button variant="outline" block onClick={searchPois} disabled={pending}>
            <IconSearch size={16} />
            {t('searchPois')}
          </Button>

          {zoom < MIN_POI_ZOOM ? <p className="field__hint">{t('zoomIn')}</p> : null}

          {pois.length > 0 ? (
            <div className="stack stack--sm">
              {pois.slice(0, 6).map((poi) => (
                <div className="listrow" key={poi.osmId}>
                  <span className="listrow__icon">
                    <IconMapPin size={16} />
                  </span>
                  <span className="listrow__name">{poi.name}</span>
                  {poi.isOutsideCity ? <Badge tone="amber">{t('outsideCity')}</Badge> : null}
                  <Button variant="ghost" onClick={() => addPoi(poi)} disabled={pending}>
                    {t('addToDay')}
                  </Button>
                </div>
              ))}
            </div>
          ) : null}

          {onOpenSchedule !== undefined ? (
            <Button variant="outline" block onClick={onOpenSchedule}>
              {t('openSchedule')}
            </Button>
          ) : null}
        </div>
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
